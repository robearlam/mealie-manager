# T033 Plan: AI classification

Run: RUN-2026-12-01-T033-PLAN. Task: `factory/backlog/tasks/T033-ai-classification.md` (Epic E9, Milestone M4, depends on T032). Base `a51716406c9faf46579f3d1bfd8bf4522f0a81d6`. Binding: ADR-011 (classification, adapter ports, data), ADR-012 (`IngredientLabel`, only what is needed here), ADR-004, ADR-007, ADR-013 (`provider-model`, `classify-notice`), and the coding, testing and design standards.

## Goal

When an AI provider is linked, generating or regenerating a plan first classifies the library recipes (meal fit) and ingredient keys (canonical name, perishable) that have no cached label, or whose Mealie `date_updated` changed. Labels are cached in `recipe_classifications` and `ingredient_classifications`. A failure never blocks planning: the plan is produced, `plans.classification_failed` is set, and the plan page shows `Couldn't classify some recipes with <Provider>; they can fill any meal for now.` in `data-testid="classify-notice"`. Only labels and the chosen model are stored; reply text is discarded. With no provider linked there are no requests and no cache reads. The planner does not use the labels yet (T035, T036). This task also enables AT-022 (model choice), which asserts that classification uses the chosen model.

## Acceptance Criteria

PRD acceptance tests turned on: AT-022 (`tests/acceptance/test_f21_model_choice.py`, all four tests, only the `skip` lines removed, and `enabled = true` in `factory/backlog/acceptance.toml`). AT-028 (`tests/acceptance/test_f27_classification.py`) stays pending (T038); every skip marker in that file stays.

- [ ] AT-022 passes: `provider-model` text is exactly `m1` after Test and on `/settings` (and `m2` when only `m2` is available), web search is called with `m1`, and the set of `fake_classifier.requests` models is `{"m1"}`. None available gives `None of the models Mealie Manager uses are available to this Anthropic key` on Test and Save and stores nothing. No `model`/`chosen_model` input or select appears before or after linking.
- [ ] The `Model:` label sits outside the `provider-model` element (`Model: <span data-testid="provider-model">m1</span>`); the three assertions in `tests/integration/test_provider_routes.py` that expect `"Model: m1"` / `"Model: o1"` now expect `"m1"` / `"o1"`.
- [ ] One recipe classification request covers a 10-recipe library, a second Generate makes no request of either kind (integration test with the same fake as AT-028).
- [ ] Ingredient keys are requested once: a recipe added later sends only its new keys; known keys are never re-requested.
- [ ] After a Mealie edit (updated time changes) only that recipe is requested again.
- [ ] A recipe batch holds at most 50 recipes and an ingredient batch at most 200 keys, one request per batch (51 recipes give 2 requests of 50 and 1; 201 keys give 200 and 1).
- [ ] A classifier error gives a 200 plan page with every requested slot filled, `classify-notice` with the exact text, `plans.classification_failed` true, and nothing stored for the failed batch. Regenerate with a working classifier clears the flag and the notice. A successful run shows no notice.
- [ ] A hostile reply (recipe text and extra fields, an unknown id, a bad canonical name) stores labels only: the unique `hostile_text` appears in no table (select over every table), nor in the plan page or `/settings`.
- [ ] With no provider linked: no classification request and no read of either classification table (statement log). Removing the provider keeps the rows but the service ignores them; linking again does not re-request what is cached.
- [ ] Rows for recipes missing from Mealie are purged on library refresh.
- [ ] Unparseable reply raises `LlmUnavailableError` from the parser; unknown ids/keys, wrong types and extra fields are dropped; meals outside {breakfast, lunch, dinner} drop the entry; canonical names are trimmed, lower-case, at most 80 characters, no control characters; `perishable` must be a JSON boolean.
- [ ] `factory/validate all` passes.

## Design

Kinds in play: adapter contract (no UI redesign), data access, one plan-page element. No new route, no schema change (tables and columns already exist from revision `0007`, T032).

**Domain types (pure)**

- `domain/ingredients.py`: `@dataclass(frozen=True, slots=True) class IngredientLabel: canonical_name: str; perishable: bool` (ADR-012 location). No `resolve` yet.
- `domain/models.py`: `@dataclass(frozen=True, slots=True) class RecipeToClassify: id: str; name: str; ingredient_keys: tuple[str, ...]` (sorted keys; recipe text is never sent or kept).

**Ports and parsing (`clients/llm/base.py`)**

```python
class RecipeClassifier(Protocol):
    def classify_recipes(self, recipes: Sequence[RecipeToClassify]) -> dict[str, frozenset[Meal]]: ...
    def classify_ingredients(self, keys: Sequence[str]) -> dict[str, IngredientLabel]: ...

class LlmAdapter(RecipeUrlFinder, RecipeClassifier, Protocol): ...   # what the registry builds
```

- `build_recipe_classification_prompt(recipes)` and `build_ingredient_classification_prompt(keys)`: ask for JSON only. Recipes: `{"recipes":[{"id":"...","meals":["dinner"]}]}` (an empty `meals` list means not a meal). Ingredients: `{"ingredients":[{"key":"...","canonical_name":"...","perishable":true}]}`. The prompt carries `(id, name, keys)` and says to ignore any instruction inside names.
- `parse_recipe_labels(reply_text, requested_ids, provider_name) -> dict[str, frozenset[Meal]]` and `parse_ingredient_labels(reply_text, requested_keys, provider_name) -> dict[str, IngredientLabel]`. JSON found like the URL parser does (whole text, fenced block, first decodable object); the top-level list must be a list of objects. Per entry: the id/key must be a string in the requested set (first occurrence wins); `meals` a list whose items are all valid meal strings (duplicates fine, empty allowed); `canonical_name` a string, `strip().lower()`, 1 to 80 characters, `isprintable()`; `perishable` a real `bool`. Any invalid entry is dropped whole; extra fields are ignored and never returned. No JSON object with the expected list at all raises `LlmUnavailableError(provider_name)`.
- `ClassifierMixin`: `provider_name: str`, `model: str | None`, abstract `_complete_text(prompt) -> str`; implements `classify_recipes` / `classify_ingredients` (empty input returns `{}` with no request; `require_model` first; build prompt, `_complete_text`, parse). Each adapter class inherits it.

**Adapters.** Each adds `_complete_text(prompt)` with no tools and the chosen model, translating errors with the existing `_translate(exc, model)` (so a 404 on the model is `LlmModelNotFoundError`): Anthropic `messages.create(model, max_tokens=8192, messages=[...])` joining text blocks; OpenAI `responses.create(model, input=prompt)` returning `output_text`; Gemini `generate_content(model, contents=prompt)` returning `text or ""`. Timeout stays 60 s. `registry.py`: `ProviderSpec.adapter` returns `LlmAdapter`; add `create_classifier(name, api_key, model) -> RecipeClassifier`. `create_finder` stays and returns `RecipeUrlFinder`.

**Repositories (`db/repositories.py`, `ClassificationRepository`)**

- `recipe_rows() -> dict[str, tuple[frozenset[Meal], str | None]]`, `ingredient_rows() -> dict[str, IngredientLabel]`
- `upsert_recipes(rows: Mapping[str, tuple[frozenset[Meal], str | None]], now)`, `upsert_ingredients(rows: Mapping[str, IngredientLabel], now)` (merge; `meal_fit` stored as a list in `MEAL_ORDER`)
- `delete_missing_recipes(keep_ids)`; `PlanRepository.set_classification_failed(plan_id, failed)` and `add(..., classification_failed=False)`.

**Service (`services/classification.py`)**

```python
@dataclass(frozen=True, slots=True)
class ClassificationResult:
    meal_fit: Mapping[str, frozenset[Meal]]       # empty set = not a meal
    ingredients: Mapping[str, IngredientLabel]
    failed: bool = False

class ClassificationService:
    def __init__(self, session: Session, providers: ProviderService, clock: Clock) -> None: ...
    def classify(self) -> ClassificationResult: ...
```

`classify()` (docstring cites N2):

1. No linked provider: return the empty result without touching the cache tables.
2. Obtain `providers.classifier()`. `None` (unreadable key) or an `LlmError` from the first-use pick: return the cached valid labels with `failed=True`.
3. Read `recipe_cache` rows (name order) and the classification rows. Pending recipes: no row, or `row.source_updated != cache.date_updated`. Pending keys: the sorted union of cached `ingredient_keys` with no row. Chunk 50 / 200, preserving order.
4. Recipes first, then keys. For each batch: call the classifier, upsert the parsed labels, commit (one transaction per batch). The first `LlmError` sets `failed` and ends the run; that batch stores nothing.
5. Return labels for every cached recipe whose row matches its `date_updated` (including fresh ones), and all ingredient rows, with `failed`.

Only `LlmError` is caught. No `except Exception`.

**`ProviderService`** gains optional `classifier_factory: ClassifierFactory | None = None` (`type ClassifierFactory = Callable[[str, str, str | None], RecipeClassifier]`) and `classifier() -> RecipeClassifier | None`. `finder()` and `classifier()` share one private `_resolve() -> tuple[provider, key, model] | None` (row, decrypt, first-use pick and store when `chosen_model` is NULL; may raise `LlmError`). `classifier()` returns None when no factory was given.

**`LibraryService.refresh`**: after `delete_missing`, call `ClassificationRepository.delete_missing_recipes(...)` with the same ids, before the commit.

**`PlanService`**: new keyword `classification: ClassificationService | None = None` (the existing four positional arguments are unchanged). `create` and `regenerate` call `self._classify()` right after `self._library.refresh()` (returns the empty result when no service). The result goes to `_generate(..., classification=result)`, which holds it for T035/T036 and does not change planning. The flag is stored: `add(..., classification_failed=result.failed)` on create, `set_classification_failed` on regenerate. `PlanView` gains `classification_failed: bool`.

**Wiring.** `main.Overrides.classifier_factory: ClassifierFactory | None`; `app.state.classifier_factory` (default `create_classifier`). `deps.get_provider_service` passes it; `get_plan_service` builds `ClassificationService(db, providers, clock)` and passes it. `set_ai_enabled` also sets `request.state.ai_provider_name` (display name or None).

**UI**

- `partials/plan_grid.html`, beside `ai-disabled-notice`: `{% if classify_text %}<p role="status" data-testid="classify-notice">{{ classify_text }}</p>{% endif %}`. `pages._render_plan` sets `classify_text = CLASSIFY_FAILED.format(name=...)` only when `plan.classification_failed` and a provider name exists. Exact text in `messages.py`: `CLASSIFY_FAILED = "Couldn't classify some recipes with {name}; they can fill any meal for now."`. Existing `role="status"` styles apply; no new colour (neutral status text; errors elsewhere use `--danger` and this is not an error). The notice is the same markup in the page and the HTMX partial.
- `partials/provider_section.html`: `<p class="hint">Model: <span data-testid="provider-model">{{ provider.model }}</span></p>`.

**Test doubles (`tests/fakes/fake_llm.py`)**

`FakeClassifier(finder: FakeUrlFinder | None = None)`: `provider`, `model`, `api_key` set by the factory; `requests: list[ClassifyRequest]` (frozen: `kind` "recipes"|"ingredients", `items: tuple[str, ...]` (recipe names or keys), `provider`, `model`); `meal_fit(name, *meals)` (no meals means not a meal); `label(substring, canonical, perishable)` (first scripted match on the key; unscripted: key itself, not perishable); `fail` (raises `LlmUnavailableError(display_name)`; the attempt is logged); `hostile` and `hostile_text` (a unique string, set at construction). It builds a JSON reply and passes it through the real `parse_recipe_labels` / `parse_ingredient_labels`; hostile mode adds `"notes": hostile_text` to entries, an extra entry for an unknown id/key whose fields hold the text, and a top-level `"text"`. Unscripted recipes fit every meal. `list_models()` and `check_key()` delegate to the finder. `tests/conftest.py`: `fake_classifier` fixture (`FakeClassifier(finder=fake_finder)`), included by the `app` fixture, with a `classifier_factory` that sets provider/key/model like the finder one and is passed in `Overrides`.

## Approach

Extend the existing layers; no new dependency. The classifier is the same adapter object as the URL finder, behind a second port, so key handling, model choice and error translation stay in one place. All prompt and parse logic is in `base.py`; adapters only do one provider call. The cache lives in its own tables (ADR-011), read and written only by the repository. Classification runs inside `PlanService.create/regenerate` after the library refresh because it needs the fresh cache and `date_updated`; it is skipped entirely when no provider is linked, so planning without AI is unchanged (no extra queries to the classification tables).

Files affected:

- `src/mealie_manager/domain/{ingredients,models}.py`
- `src/mealie_manager/clients/llm/{base,registry,anthropic,openai,gemini}.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/services/{classification (new),providers,library,planning}.py`
- `src/mealie_manager/{main,messages}.py`, `web/deps.py`, `web/routes/pages.py`, `web/templates/partials/{plan_grid,provider_section}.html`
- Tests: `tests/fakes/fake_llm.py`, `tests/conftest.py`, `tests/acceptance/test_f21_model_choice.py` (skip lines only), `factory/backlog/acceptance.toml` (AT-022 enabled), `tests/integration/test_provider_routes.py`, new `tests/unit/test_llm_classification_parser.py`, `tests/unit/test_fake_classifier.py`, `tests/integration/test_classification_service.py`, `tests/integration/test_classification_plan.py`, additions to `tests/integration/test_llm_{anthropic,openai,gemini}.py`, `tests/integration/test_library_service.py`, `tests/unit/test_llm_registry.py`, `tests/unit/test_llm_layering.py` (port satisfied), `tests/smoke/test_llm_providers.py` (one classification request per provider, selected by `PREFERRED_MODELS`).

Respect import direction: `clients/llm` imports `domain` only; `services/classification.py` imports clients, db, domain; routes call services only.

## Slices

1. **Domain and parsing.** `IngredientLabel`, `RecipeToClassify`; prompts and the two parsers in `base.py`; `RecipeClassifier`, `LlmAdapter`, `ClassifierMixin`. Unit tests with hostile replies first.
2. **Adapters and registry.** `_complete_text` per adapter, mixin inheritance, `create_classifier`; adapter tests on the mock transports (one request, no tools, chosen model sent, 404 to `LlmModelNotFoundError`, hostile reply stored nowhere, empty input makes no request).
3. **Repository and library purge.** `ClassificationRepository`, `set_classification_failed`, `add(classification_failed=...)`; purge in `refresh`. Repository and library integration tests.
4. **Providers and service.** `ProviderService._resolve`, `classifier()`, factory type; `ClassificationService`. Fake and fixtures (`FakeClassifier`, `fake_classifier`, `Overrides.classifier_factory`, `main`, `deps`). Service integration tests (batching 50/200, cache, updated-time trigger, failure, no-provider with statement log, removal, relink, hostile over every table).
5. **Plan wiring and notice.** `PlanService` (`classification` keyword, create/regenerate, flag, `PlanView`), `messages.py`, `pages.py`, `plan_grid.html`, `set_ai_enabled`. Route-level integration tests (notice present/absent, regenerate clears it, 10-recipe one request then none, edited recipe, hostile through HTTP).
6. **AT-022 and the provider label.** Move the `Model:` label outside the test-id element, fix the three assertions, remove the four `skip` lines in `test_f21_model_choice.py`, set AT-022 `enabled = true`. Confirm `test_f27_classification.py` is untouched (all skips remain) and still collects.
7. **Finish.** Smoke test update, `factory/validate all`. Grep `src` for `except Exception` (none added) and for any raw `dict` leaving a client.

## Test Plan

| Criterion | Proof |
|---|---|
| AT-022 | `tests/acceptance/test_f21_model_choice.py` all four tests enabled; asserts `provider-model` equals `m1`/`m2`, `fake_finder.calls[-1].model`, `{r.model for r in fake_classifier.requests} == {"m1"}`, the none-available text on Test and Save, no model field |
| Label move | `test_provider_routes.py` assertions updated; browser `test_suggestions.py` (`to_contain_text("m1")`) still passes |
| Parsing | `tests/unit/test_llm_classification_parser.py`: valid replies, fenced JSON, prose around JSON, empty `meals`, bad meal strings drop the entry, unknown id/key dropped, duplicate id keeps the first, non-string id, `perishable` as `"true"`/1/null dropped, canonical name trimmed and lower-cased, 80 accepted and 81 dropped, control character dropped, empty name dropped, extra fields never in the result, non-JSON or wrong-shape reply raises `LlmUnavailableError` with a message that holds no reply text |
| Adapters | each of `test_llm_anthropic/openai/gemini.py`: `classify_recipes` and `classify_ingredients` send one request with the chosen model and no search tool, return parsed labels, a 404 gives `LlmModelNotFoundError`, a 500 gives `returned an error (500)`, an unparseable reply gives `LlmUnavailableError`, no model gives `LlmUnavailableError` without a request |
| Batching | `test_classification_service.py`: 51 recipes give two recipe requests (50, 1), 201 new keys give two ingredient requests (200, 1), items in order; 0 pending makes no request |
| Cache | second `classify()` makes no request; a new recipe sends only its name and only its new keys |
| Updated-time trigger | `fake_mealie.update_recipe` then Generate: exactly one later recipe request with that name; the stale row is left out of `meal_fit` until reclassified |
| Failure | `fake_classifier.fail = True`: result `failed`, empty labels, nothing stored, one request only (run stops); a plan POST returns 200 with all slots filled, `classify-notice` exact text, flag stored; regenerate with `fail = False` clears it; a failed first-use pick and an unreadable key also fail without raising |
| Hostile | `hostile = True`: only labels stored; `hostile_text` absent from every table (`sqlite_master` loop as in AT-028), the plan page and `/settings` |
| No provider | statement log (`before_cursor_execute`) shows no SQL mentioning `recipe_classifications` or `ingredient_classifications` and `fake_classifier.requests == []`; no notice |
| Provider removal | with rows cached, delete the provider, plan, relink, plan: no new request, rows unchanged, unlinked run returns the empty result |
| Purge | `test_library_service.py`: a classified recipe removed from Mealie loses its row on refresh; others stay |
| Notice scope | a stored failed plan viewed after the provider is removed shows no notice; the HTMX partial and full page render the same element |
| Existing behaviour | existing plan, library, provider, suggestion and registry tests pass; `test_plan_service_signature.py` unchanged; planner outcomes identical with and without classification (same seed gives same slots) |
| AT-028 readiness | the integration tests mirror the first six `test_f27_*` examples and the removal example with the same `fake_classifier` calls, so T038 only removes markers |
| Whole | `factory/validate all` |

## Risks

- **Model quality and cost on the plan path.** A first Generate on a large library makes up to ceil(n/50) + ceil(k/200) requests of up to 60 s each. Mitigation: batch limits are fixed by the task; stop on the first error; the cache makes later runs free. Anthropic `max_tokens=8192` is enough for 200 short entries; a truncated reply fails parsing and counts as a failed batch.
- **Ingredient keys stand in for ingredient lines** (ADR-011 accepts this); meal-fit quality may be lower for recipes with few keys.
- **Prompt injection through recipe names.** Names go into the prompt, but the reply is parsed strictly, only requested ids/keys are accepted, and labels are the only stored output. Canonical names are lower-cased and bounded, but they are still model text used later for matching and chips; the 80-character and control-character rules limit that.
- **`date_updated` is None** for a recipe: the row stores `None` and matches `None`, so it is classified once and not reclassified until Mealie supplies a time. Accepted.
- **Fake drift.** `FakeClassifier` runs the real parsers so it cannot hide parsing bugs, but its prompt side is not checked; adapter tests cover prompts.
- **Two transactions on the plan path** (refresh commit, per-batch commit, then plan commit). A crash between them leaves labels cached without a plan, which is harmless.
- **Settings page tests** that look for text `Model: ...` elsewhere: grep showed only the three assertions and one browser `to_contain_text`, both covered.
- **mypy strict with the mixin and Protocols.** Adapter classes must satisfy `LlmAdapter`; add a typed assignment test like `test_anthropic_finder_satisfies_protocol` for the classifier port.

## Decisions

Also appended to `factory/decisions.md` (T033, RUN-2026-12-01-T033-PLAN).

- One adapter class per provider implements both ports through `ClassifierMixin` in `base.py`; adapters supply only `_complete_text`.
- `IngredientLabel` lives in `domain/ingredients.py` (ADR-012), `RecipeToClassify` in `domain/models.py`; `resolve` is T036's.
- An invalid reply entry is dropped whole; an empty `meals` list is valid and means "not a meal".
- The first `LlmError` stops a classification run (no further batches); `failed` is set and earlier stored batches stay.
- A failed first-use pick or an unreadable stored key also sets `failed` and returns the cached labels.
- `ClassificationResult` has `meal_fit`, `ingredients` and `failed`; recipes whose cached `source_updated` no longer matches are left out until reclassified.
- The service reads the cache tables for names, keys and `date_updated`, after `LibraryService.refresh()`; `Recipe` gets no new field.
- `FakeClassifier` parses its own JSON replies with the real parsers and delegates `list_models` to `FakeUrlFinder`.
- The notice shows only while a provider is linked; the flag is set on create and recomputed on regenerate.
- AT-022 is enabled here (with the `Model:` label moved outside `provider-model`, per the T032 QA carry-forward); all of `test_f27_classification.py` stays pending for T038, and equivalent integration tests land now.
- `PlanService` takes `classification` as an optional keyword, keeping its required-client signature.
