# T032 Plan: Single provider and app-chosen model

Run: RUN-2026-12-01-T032-PLAN. Task: `factory/backlog/tasks/T032-single-provider-and-app-chosen-model.md` (Epic E9, Milestone M4, no dependencies). Binding: ADR-011, ADR-013 (routes and test ids only), ADR-004, ADR-007, the coding, testing and design standards.

## Goal

At most one AI provider is linked at a time. There is no model field and no "active" provider. The app picks the model itself: it asks the provider which models the key can use, then takes the first entry of the build-time `PREFERRED_MODELS` list that is available (`pick_model`). Test and Save do this; a row with `chosen_model` NULL (the upgrade case) is picked on first use. Web search uses the chosen model. A provider 404 on that model gives "`<Provider>` doesn't offer the model Mealie Manager uses (`<model>`)" in `discovery-status`, and the plan still shows. All schema for the increment lands in one Alembic revision, `0007`.

## Acceptance Criteria

PRD acceptance tests turned on: AT-027 (`tests/acceptance/test_f26_model_errors.py`, both tests, only the `skip` lines removed). AT-009 (unchanged tests), AT-010 to AT-013, AT-015, AT-016 and AT-018 keep passing. AT-021 and AT-022 stay pending (T034, T033).

- [ ] AT-027: with Anthropic linked and the test preferred list `("m1", "m2")`, the plan's web search is called with provider `anthropic`, model `m1`, and one suggestion appears.
- [ ] AT-027: with `fake_finder.model_missing = True`, the plan page returns 200, `discovery-status` reads exactly `Anthropic doesn't offer the model Mealie Manager uses (m1)`, all requested slots are `recipe` slots, and there are no suggestions.
- [ ] `test_f02_edited_model_is_used_for_searches` and `test_f02_active_provider_is_the_one_used` are deleted. The other `test_f02_*` tests pass with assertions unchanged (Valid, rejected key text, masked key `••••abcd`, `ai-disabled-notice`).
- [ ] Migration `0007_classification_single_provider.py` (batch mode): creates `recipe_classifications` and `ingredient_classifications`; adds `recipe_cache.tags`, `plans.classification_failed`, `llm_providers.chosen_model`; drops `llm_providers.model` and `app_settings.active_provider`. A 0006 database with two providers and one active upgrades to only the active row with `chosen_model` NULL. A lone row with no active provider is kept. A fresh database has no autogenerate diff.
- [ ] `pick_model(preferred, available)` returns the first preferred name present in `available` (second when only it is there, `None` when none).
- [ ] Each adapter has `list_models()` (respx-style mock tests) and maps a 404 on the model to `LlmModelNotFoundError`; other statuses still give `<Provider> returned an error (<status>)`. `check_key` is built on `list_models` with the same errors.
- [ ] `ProviderService.save` and `test` list models and pick. None available gives `None of the models Mealie Manager uses are available to this <Provider> key` and Save stores nothing. Save stores `chosen_model`. A second provider cannot be linked while one exists (service test). Delete unlinks.
- [ ] A row with `chosen_model` NULL is picked and stored on first use; if the pick fails the plan is still produced and `discovery-status` shows the provider error.
- [ ] The Test response has `data-testid="provider-model"` with the chosen model, and the `provider-<name>-status` text is still `Valid`. The settings page has no `model` or `chosen_model` input or select, no "Make active", no `active-provider`, and `POST /settings/providers/active` is gone (404/405).
- [ ] `link_provider(client, provider="anthropic", api_key="sk-test-1234")` has no `model` or `active`; its contract docstring is updated. `FakeUrlFinder` has `available_models`, `model_missing`, `list_models()`.
- [ ] `factory/validate all` passes.

## Design

No new page, and no card design (T034). Data model and the adapter contract change; the route surface shrinks.

**Data model (revision `0007`, down_revision `0006`)**

| Table / column | Change |
|---|---|
| `recipe_classifications` | `mealie_id` String PK, `meal_fit` JSON not null, `source_updated` String nullable, `classified_at` DateTime(tz) not null |
| `ingredient_classifications` | `key` String PK, `canonical_name` String not null, `perishable` Boolean not null, `classified_at` DateTime(tz) not null |
| `recipe_cache.tags` | JSON not null, `server_default '[]'` |
| `plans.classification_failed` | Boolean not null, `server_default false` |
| `llm_providers.chosen_model` | String nullable; `model` dropped |
| `app_settings.active_provider` | dropped |

Upgrade order: read `active_provider`; delete `llm_providers` rows other than the active one (when no active provider is set and there is exactly one row, keep it; otherwise delete all); then the batch alters (`op.batch_alter_table`, add `chosen_model`, drop `model`; drop `active_provider`) and the new tables and columns. Downgrade reverses the schema (re-adds `model` and `active_provider`, drops the rest). If the batch rebuild of `app_settings` loses `ck_app_settings_single_row`, pass it back in `table_args` (the existing single-row test catches this).

**Config.** `config.py` drops `DEFAULT_*_MODEL` and `DEFAULT_MODELS`. It gains `PREFERRED_MODELS: Mapping[str, tuple[str, ...]]`, 2 entries per provider, lightest first, bare names (no `models/` prefix):

- `anthropic`: `("claude-haiku-4-5", "claude-sonnet-4-5")`
- `openai`: `("gpt-5-mini", "gpt-5")`
- `gemini`: `("gemini-2.5-flash-lite", "gemini-2.5-flash")`

These are the one place T039's smoke test reads; they are unverified until T039. `Overrides.preferred_models: Mapping[str, tuple[str, ...]] | None` goes to `app.state.preferred_models`.

**Adapter contract (`clients/llm/`)**

- `base.py`: new `LlmModelNotFoundError(LlmError)` with `__init__(provider_name, model)`, message `"{provider_name} doesn't offer the model Mealie Manager uses ({model})"`. New `pick_model(preferred: Sequence[str], available: Iterable[str]) -> str | None`. `RecipeUrlFinder` gains `list_models() -> list[str]`. A small helper `require_model(provider_name, model)` raises `LlmUnavailableError` when an adapter built without a model is asked to search.
- Adapters are built `(api_key, model: str | None, *, http_client=...)`.
  - Anthropic: `models.list(limit=1000)`, returns the ids of the first page.
  - OpenAI: `models.list()`, returns `[m.id for m in page.data]`.
  - Gemini: `models.list(config=ListModelsConfig(page_size=1000))`, first page only, names with a leading `models/` stripped.
  - Each `check_key` is `self.list_models()` and ignores the result, with the same errors.
- `_translate(exc, model)` in each adapter: the not-found error (Anthropic and OpenAI `NotFoundError`; Gemini `errors.APIError.code == 404`) raises `LlmModelNotFoundError` only when `model` is given. `find_recipe_urls` passes `self.model`; `list_models` passes `None`, so a 404 there stays `returned an error (404)`.
- `registry.py`: `ProviderSpec` loses `default_model` and the adapter type becomes `Callable[[str, str | None], RecipeUrlFinder]`. `create_finder(name, api_key, model: str | None = None)` builds the adapter with the model as given (no default).

**Service (`services/providers.py`)**

- `FinderFactory = Callable[[str, str, str | None], RecipeUrlFinder]`. The constructor gains `preferred_models: Mapping[str, tuple[str, ...]]`.
- `ProviderView`: `name`, `display_name`, `chosen_model: str | None`, `masked_key`, `key_unreadable`, `linked`. No `default_model`, `model` or `active`.
- `ProviderResult` gains `model: str | None = None` and `refused: bool = False`.
- `linked_name() -> str | None` (replaces `active_name`).
- `test(provider, api_key) -> ProviderResult`: uses the typed key, or the stored key when blank (as now); builds `factory(provider, key, None)`; `list_models()`; `pick_model`. Success is `ProviderResult(True, "Valid", model=picked)`. None available is `ProviderResult(False, NONE_AVAILABLE.format(name=display_name))`. An `LlmError` is `ProviderResult(False, exc.user_message)`. Writes nothing.
- `save(provider, api_key) -> ProviderResult`: refuse (`refused=True`, message `Remove <Linked name> before linking another provider`) when a row exists for a different provider; otherwise the same resolve and pick as `test`; on success encrypt (a blank key keeps the stored one), `upsert(provider, encrypted, chosen_model)`, commit, `ProviderResult(True, "Saved", saved=True, model=picked)`. On any failure nothing is stored.
- `delete(provider)`: delete the row, commit. Unknown provider raises `UnknownProviderError`; an unlinked one changes nothing.
- `finder() -> RecipeUrlFinder | None` (replaces `active_finder`): None when there is no row or the key is unreadable. When `chosen_model` is NULL it lists and picks, stores and commits it, and raises the `LlmError` on failure. Then `factory(name, key, chosen_model)`.
- `set_active`, `active_name`, `set_active_provider` and the `ACTIVE_*` / `LINK_PROVIDER_FIRST` messages are removed.

**Routes (`web/routes/settings.py`, HTML only)**

| Route | Change |
|---|---|
| `POST /settings/providers/active` | removed |
| `POST /settings/providers/{provider}` | `api_key` only (an extra `model` field is ignored). Refused link: 422 re-render with `error-provider`. Key missing: 422 as now. Else 200 with status `Saved` or the failure text, `data-status` success or error |
| `POST /settings/providers/{provider}/test` | `api_key` only; status `Valid`, `provider-model` shows the picked model |
| `POST /settings/providers/{provider}/delete` | stays (already present); confirm UI is T034 |

**UI.** `partials/ai_providers.html`: drop the `active-provider` line. `partials/provider_section.html`: drop the "Make active" form, the Model field and `data-active`; keep `provider-<name>`, `provider-<name>-form`, `provider-<name>-status`, `provider-<name>-key-masked`, `error-api_key`, Save, Test and Remove (posting to `/delete`). Add `<p class="hint" data-testid="provider-model">` holding the model: the acted-on Test or Save result's model, else the stored `chosen_model`; omitted when neither exists, with a plain hint (no test id) "The model is chosen the first time it is needed." when the row is linked with NULL. The route context lists only the linked provider's section when one is linked, otherwise all three. No new CSS (the old `.pill-active` and `data-active` rules stay unused until T034). No hard-coded colours.

**Plan page.** No template change: `discovery-status` already renders `DiscoveryResult.status`. `set_ai_enabled` becomes `providers.linked_name() is not None`.

## Approach

Smallest sound change: extend the existing layers rather than add new ones. Order bottom up so each slice type-checks.

Files affected:

- `src/mealie_manager/config.py`, `main.py` (Overrides, app.state), `messages.py`
- `src/mealie_manager/clients/llm/{base,registry,anthropic,openai,gemini}.py`
- `src/mealie_manager/db/{models,repositories}.py`, `db/migrations/versions/0007_classification_single_provider.py`
- `src/mealie_manager/services/{providers,suggestion}.py`
- `src/mealie_manager/web/{deps.py,routes/settings.py}`, `templates/partials/{ai_providers,provider_section}.html`
- Tests: `tests/conftest.py`, `tests/fakes/fake_llm.py`, `tests/acceptance/{helpers,test_f02_llm_providers,test_f26_model_errors}.py`, `tests/integration/{test_migrations,test_provider_service,test_provider_routes,test_suggestion_service,test_settings_routes,test_llm_anthropic,test_llm_openai,test_llm_gemini}.py`, `tests/unit/{test_llm_registry,test_fake_llm,test_llm_layering}.py` plus a new `tests/unit/test_pick_model.py` and config test, `tests/smoke/test_llm_providers.py`, `tests/browser/test_suggestions.py`.

`SuggestionService.discover` becomes: if `providers.linked_name()` is None return `DiscoveryResult(0, 0, None)`. Then `_start`, compute `asked` (return when 0). Then inside the existing `try`, `finder = self._providers.finder()` (None gives `DiscoveryResult(0, 0, None)`), then `_ask`. An `LlmError` (including `LlmModelNotFoundError` and a failed first-use pick) gives `DiscoveryResult(asked, 0, exc.user_message)`. `plan_editing` and `save` mention "provider" only in an unrelated sense; the build should confirm by `grep -n "active" src`.

No new dependency. Classification repositories, `Recipe.tags`, the Mealie client tags and `RecipeClassifier` are T033; this task adds only the ORM models and schema for them.

## Slices

1. **Config and adapter layer.** `PREFERRED_MODELS`; `LlmModelNotFoundError`, `pick_model`, `require_model`, `list_models` on the port; the three adapters (model `str | None`, `list_models`, `check_key` on it, 404 mapping); `registry.py` (no default model). Unit test `pick_model`, config shape, and registry; adapter tests for each adapter. Update `test_llm_registry.py`, and `test_llm_layering.py` still passes.
2. **Schema.** `0007` revision, ORM models (`RecipeClassification`, `IngredientClassification`, `RecipeCache.tags`, `Plan.classification_failed`, `LlmProvider.chosen_model`, drop `AppSettings.active_provider` and `LlmProvider.model`). `LlmProviderRepository.upsert(name, api_key_enc, chosen_model)`; drop `set_active_provider`. Update `test_migrations.py` (EXPECTED columns and tables, version `0007`, new 0006 to 0007 test, no-diff).
3. **Service and wiring.** Rewrite `ProviderService`; `main.py` `Overrides.preferred_models` and `app.state.preferred_models`; `deps.py` (`get_provider_service` passes it; `set_ai_enabled`); `messages.py` (add `NONE_AVAILABLE`, `PROVIDER_ALREADY_LINKED`, remove `ACTIVE_*`, `LINK_PROVIDER_FIRST`); `SuggestionService.discover`. Rewrite `test_provider_service.py` and fix `test_suggestion_service.py`.
4. **Test support.** `FakeUrlFinder` (`model: str | None`, `preferred_models`, `available_models: list[str] | None`, `model_missing`, `list_models()` which also raises `LlmAuthError` for rejected keys; `find_recipe_urls` raises `LlmModelNotFoundError(display_name, model)` when `model_missing`); `tests/conftest.py` (`TEST_PREFERRED_MODELS = {anthropic: ("m1","m2"), openai: ("o1","o2"), gemini: ("g1","g2")}` passed to both `Overrides` and the `fake_finder` fixture; factory takes `str | None`); `helpers.link_provider` and docstring; remove the two f02 tests; remove the two `skip` lines in `test_f26_model_errors.py`.
5. **Routes and templates.** Settings routes and the two partials as in Design; update `test_provider_routes.py`, `test_settings_routes.py` (drop `active-provider`), and `tests/browser/test_suggestions.py` (remove the "Make active" step and assert `provider-anthropic-key-masked` and `provider-model` instead). `tests/smoke/test_llm_providers.py`: read `PREFERRED_MODELS`, add `list_models()` and a `pick_model` assertion, search with the picked model.
6. **Finish.** `factory/validate all`. Check `grep -rn "active_provider\|active_finder\|default_model\|DEFAULT_.*MODEL" src tests` has no hits.

## Test Plan

| Criterion | Proof |
|---|---|
| AT-027 | `tests/acceptance/test_f26_model_errors.py` enabled, both tests |
| AT-009/010-013/015/016/018 unchanged | existing acceptance files pass; only the two superseded f02 tests removed |
| Migration | `test_migrations.py`: build a 0006 database via `command.upgrade(alembic_config(path), "0006")` with two `llm_providers` rows and `active_provider` set, `run_migrations`; assert one row left, `chosen_model` NULL, columns dropped, version `0007`. Variants: lone row and no active (kept); two rows and none active (all deleted). Fresh DB: expected tables and columns, `test_no_autogenerate_diff`, single-row CHECK still raises, foreign-key check clean |
| `pick_model` | `tests/unit/test_pick_model.py`: first preferred wins, second when only it is available, none, empty available, order of `available` irrelevant |
| Config shape | unit: every registry provider has 2 to 4 distinct preferred names, none with a `models/` prefix |
| Adapters | `test_llm_anthropic/openai/gemini.py`: `list_models` returns ids (Gemini strips `models/`), makes one request, `check_key` still raises `LlmAuthError` and `LlmUnavailableError` as before, a 404 on the search call gives `LlmModelNotFoundError` with the exact message and the model, a 404 on the list call stays `returned an error (404)`, 500 stays `returned an error (500)`, no key or body text in any message |
| Service | `test_provider_service.py`: test picks first preferred (`Valid`, model returned, nothing written); none available message and nothing stored for test and save; save stores `chosen_model`; blank key on re-save keeps the stored key and re-picks; second provider refused (`refused=True`, no row added, first row unchanged); delete unlinks; NULL `chosen_model` is picked and stored by `finder()`; the pick failure raises and stores nothing; unreadable key gives None; the factory receives `None` for listing and the chosen model for use |
| Routes | `test_provider_routes.py`: test and save responses (`Valid` and `provider-model`), 422 on missing key, 422 with `error-provider` on a second provider, `/settings/providers/active` gives 404/405, a stray `model` field is ignored, delete returns the section, only the linked section renders, no `model` input, no `active-provider`, unauthenticated redirect for each route, 404 for an unknown provider |
| First-use failure | integration: NULL `chosen_model` and `available_models=["x"]`, post a plan, 200, `discovery-status` is the none-available text, slots from the library |
| No model field, `provider-model` | acceptance f21/f20 stay pending (T033/T034); the integration route test covers it for this task |
| Browser | `tests/browser/test_suggestions.py` still links a provider and sees the key mask and model |
| Whole | `factory/validate all` (lint, mypy strict, tests) |

## Risks

- **Real model names are guesses.** Anthropic's models endpoint may return dated ids (for example `claude-haiku-4-5-20251001`) so an exact match on an alias would fail for real keys. Mitigation: names live in one constant; T039's live smoke test confirms them. The build records in `build.md` that the names are unverified.
- **SQLite batch rebuild of `app_settings`** can drop the named CHECK constraint or the `staples` server default. The migration test asserts both, and the fix is `table_args`.
- **Existing integration tests are large and tied to the model field and "active".** `test_provider_routes.py` and `test_provider_service.py` need a rewrite, not a patch. Keep their intent and assertions on unchanged behaviour (masking, 404 on unknown provider, auth redirects).
- **Fake finder is shared state.** The fixture factory sets `provider`, `api_key` and `model` on one object, and `model` is now None during listing. Calls record the model at search time, after the final factory call with the chosen model.
- **Save now needs a working key and a network call.** A rejected key at Save stores nothing (a change from "Save without checking"). Covered by a test and recorded in Decisions.
- **Gemini pager and Anthropic `limit`.** Taking only the first page may miss models for accounts with more than 1000. Accepted; the preferred names are few and lightest-first.
- **`DiscoveryResult.asked` when the pick fails** is the count that would have been asked, so the "nothing new found" message path in `pages.py` (needs `status is None`) is not triggered by an error.

## Decisions

Also recorded in `factory/decisions.md` under "T032 Plan".

- `pick_model` lives in `clients/llm/base.py` and matches names exactly.
- Adapters strip Gemini's `models/` prefix, so `PREFERRED_MODELS` holds bare names for every provider.
- `PREFERRED_MODELS` real names are best guesses until T039's smoke test; tests use the `("m1", "m2")` override.
- Save lists models, so a rejected key or unreachable provider at Save stores nothing.
- A second provider link returns 422 with `error-provider`, "Remove `<Provider>` before linking another provider" (PRD gives no wording).
- Re-saving the already linked provider is allowed (new key, model picked again).
- While a provider is linked the settings page renders only its section; with none, all three stay (the picker is T034).
- `provider-model` is omitted when `chosen_model` is NULL, with a plain hint instead.
- New tables, `recipe_cache.tags` and `plans.classification_failed` get ORM models but no repositories or reads (T033 consumes them).
- On upgrade with no active provider and several rows, all rows are deleted.
- The first-use pick is in `ProviderService.finder()`, which may raise `LlmError`; `SuggestionService.discover` turns it into the status text so planning keeps working.
- The `POST /settings/providers/{provider}/delete` route already exists; this task keeps it and only removes the model field, "Make active" and `/active`.
