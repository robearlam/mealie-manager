# Task Plan — T063: Drop web recipes for dishes the library already has

Task: T063
Run: RUN-2026-12-06-T063-PLAN
Date: 2026-12-06

## Goal

The active AI provider gives every library recipe and every surviving web preview title a short
dish name. A web recipe whose dish name equals a library dish name is dropped before it is stored
or auto-imported, so the same dish from another site is never suggested (PRD 008 C1, ADR-020 as
amended by ADR-023). The `find_recipe_urls` call is not touched: the finder gets no new argument in
this task, and listing names in the search request is T064. This avoids T061's failure, where a
fifth `find_recipe_urls` argument broke AT-044's four-parameter stand-in.

## Acceptance Criteria

- AT-055 (all seven tests in `tests/acceptance/test_f54_same_dish.py`) has its `@pytest.mark.skip`
  lines removed and passes with unchanged assertions. Every earlier acceptance test passes unchanged,
  AT-044 (`test_f43_find_more_...`) included. `test_f55_search_avoids_dishes.py` stays pending (T064).
- Dish names are trimmed, lower-cased, space-collapsed, and 1 to 80 printable characters. The reply
  parser drops unknown ids, repeated ids and bad values. A reply with no `dishes` list raises
  `LlmUnavailableError`.
- The prompt asks for one spelling of regional variants, leaves out words such as "easy",
  "classic" and "best", says the titles are data, and asks for the JSON shape
  `{"dishes": [{"id": "...", "dish_name": "..."}]}`.
- Library dish names are stored once in `recipe_dish_names`. A recipe is named again only when it has
  no row or its stored `source_updated` differs from Mealie's updated time. Rows of recipes gone from
  Mealie are purged with the meal-fit rows. "Nothing pending" in `ClassificationService.classify` now
  includes dish names.
- Dish-name requests go in batches of 50, are split on a cut-off reply, and commit once per
  request. A failure ends the classify run (after recipes and ingredients), keeps what was stored,
  and gives the existing classification notice and `plans.classification_failed`.
- Each surviving web preview title is named with one request, after the test scrape and before the
  meal-fit request. The name is not stored.
- A preview whose name is in the run's library-name set is dropped before it is stored or
  auto-imported. Its URL stays in `run.seen`, so it counts towards the shortfall and the next search
  asks for the missing count and excludes that URL.
- After a successful import in a run (placed or not, read back or not), that title's name joins the
  run's set. All cached recipes' names count, whatever their meal fit or repeat window.
- Find more drops against the stored names and requests no library classification.
- A title the reply leaves out, or names badly, is checked by URL only, with no notice and no flag. A
  failed request (`LlmError` incl. a cut-off reply, or a classifier that cannot be built) is logged
  with step `dishes` (provider, model, step, error class; no key, message or reply text) and sets only
  `plans.classification_failed`, committed at once; `ingredients_failed` is never cleared.
- No SQLite write transaction is held across a request.
- Migration `0012` creates `recipe_dish_names`; the migration test shows existing labels survive.
- Each of the three adapters has a `respx` test for the dish-name request.
- `factory/validate all` passes.

## Design

No UI change. The notice is the existing `classify-notice` (same text as `CLASSIFY_FAILED`); no new
`data-testid`, route or message.

**Data model** (revision `0012`, down_revision `0011`): table `recipe_dish_names`

| column | type |
|---|---|
| `mealie_id` | String, primary key, no FK |
| `dish_name` | String, not null |
| `source_updated` | String, nullable |
| `classified_at` | DateTime(timezone=True), not null |

ORM class `RecipeDishName` in `db/models.py` beside `RecipeClassification`. `recipe_classifications`
is unchanged. Downgrade drops the table.

**Domain** (`domain/dishes.py`, pure): `normalise_dish(value: object) -> str | None` returns the
trimmed, lower-cased, space-collapsed name when it is a str of 1 to 80 printable characters, else
None. Constant `MAX_DISH_NAME = 80`.

**LLM port** (`clients/llm/base.py`):
- `RecipeClassifier.classify_dish_names(items: Sequence[tuple[str, str]]) -> dict[str, str]`, taking
  `(id, title)` pairs.
- `build_dish_name_prompt(items)` and `parse_dish_names(reply_text, requested_ids, provider_name)`
  beside the other prompts and parsers, using `_read_json_list(text, "dishes")` and `normalise_dish`.
- `ClassifierMixin.classify_dish_names`: empty input returns `{}` with no request; otherwise
  `require_model`, then `_complete_text(prompt)`, then the parser. The three adapters inherit it, so
  no adapter code changes.
- `find_recipe_urls`, `RecipeUrlFinder` and `build_prompt` are not changed in this task.

**Classification service** (`services/classification.py`):
- `DISH_BATCH_SIZE = 50`; `Step` gains `"dishes"`.
- `ClassificationResult` gains `dish_names: Mapping[str, str]` (valid names by recipe id) and
  `dishes_failed: bool = False`. `failure_message` returns `CLASSIFY_FAILED` for `dishes_failed`, after
  the recipe and ingredient cases. `labels()` and `_result()` fill `dish_names` from rows whose
  `source_updated` matches the cache (same rule as meal fit).
- `_pending()` also returns the recipes needing a dish name. `_run` runs recipes, then keys, then dish
  names, ending at the first failure with that step.
- `DishNameResult(name: str | None, failed: bool)` and
  `ClassificationService.name_dish(title) -> DishNameResult`. With no active provider it returns
  `(None, False)` and requests nothing. A classifier that cannot be built, or any `LlmError`, returns
  `(None, True)` after `_log_failure("dishes", ...)`. A reply without the title returns `(None, False)`.

**Repository** (`db/repositories.py`):
- `ClassificationRepository.dish_rows() -> dict[str, tuple[str, str | None]]`.
- `upsert_dish_names(rows: Mapping[str, tuple[str, str | None]], now)`.
- `delete_missing_recipes` also deletes `RecipeDishName` rows (two single DELETEs, no reads).
- `PlanRepository.mark_classification_failed(plan_id)` sets only `classification_failed = true`.

**Suggestion service** (`services/suggestion.py`):
- `_Run` gains `dish_names: set[str]`, filled in `_start` from `self._classification.labels().dish_names`
  (empty without a classification service or provider).
- In `_consider`, after the title and keys checks and before `_fit`: `dish = self._dish(run, title)`.
  `_dish` returns None without a classification service; otherwise it calls `name_dish`. On
  `failed` it calls `PlanRepository.mark_classification_failed` and commits at once. If the name is in
  `run.dish_names` the preview is dropped (return).
- `_auto_import` receives the name and, once `result.outcome` is not `FAILED`, adds it to
  `run.dish_names` (so READBACK_FAILED and unplaced imports count too).
- `approve` outside a run is not touched.

**Planning** (`services/planning.py`): `create` and `regenerate` store
`classification_failed = labels.recipes_failed or labels.dishes_failed`. `_warn_classification` already
goes through `failure_message`, so the overlay's sort step warns on a dishes failure too.

**FakeClassifier** (`tests/fakes/fake_llm.py`): `classify_dish_names(items)` logs a `ClassifyRequest`
with kind `"dishes"` and `items` = the titles; `_attempt` already honours `fail` and a missing model;
`fail_dishes` raises `LlmUnavailableError` for this kind. It builds a `{"dishes": [...]}` reply (scripted
name via `dish_name(title, name)`, else the normalised title; titles that normalise to nothing are
omitted) and returns `parse_dish_names(...)`, so the real parser runs. It adds a `dishes_cut_off_above`
field (default None) that raises `LlmTruncatedError` when a dishes request has more items, used only
by the batch-splitting test; the existing `cut_off_above` still applies to ingredients only. It supports
`hostile` like the other kinds. It keeps `FakeUrlFinder` as is.

## Approach

Build on the existing patterns rather than new machinery: dish names are a third label kind next to
meal fit and ingredient labels, stored with the same staleness rule and cache purge, requested in the
same batched, split-on-cut-off, commit-per-request loop. The web-title step lives in
`SuggestionService._consider` where the other drops are, using one new method on
`ClassificationService`, so the classifier is still reached only through `RecipeClassifier`. The
shared `ClassifierMixin` gives all three adapters the method with no per-adapter code.

T061's route is not repeated: nothing here changes `find_recipe_urls`, `RecipeUrlFinder`,
`build_prompt` or `FakeUrlFinder`. T064 adds `avoid_dishes` and the prompt list on top of the set this
task holds in the run.

Files affected: `domain/dishes.py` (new), `clients/llm/base.py`, `db/models.py`, `db/repositories.py`,
`db/migrations/versions/0012_recipe_dish_names.py` (new), `services/classification.py`,
`services/planning.py`, `services/suggestion.py`, `tests/fakes/fake_llm.py`, and the tests below.

## Slices

1. `domain/dishes.py` with `normalise_dish`, and its unit tests.
2. `clients/llm/base.py`: port method, prompt, strict parser, mixin method. Unit tests for the parser and
   prompt; `respx` tests for the three adapters.
3. Data: `RecipeDishName` model, revision `0012`, repository methods, purge in `delete_missing_recipes`.
   Update `tests/integration/test_migrations.py` (`EXPECTED`, head `"0012"` at the five places, a
   `test_0012_...`).
4. `FakeClassifier.classify_dish_names`, `dishes_cut_off_above`, and the `tests/unit/test_fake_classifier.py`
   cases.
5. `ClassificationService`: result fields, pending, dish batches, `_result`/`labels`, `name_dish`,
   `failure_message`; planning stores the flag. Integration tests in
   `tests/integration/test_classification_service.py`.
6. `SuggestionService`: run set, naming, drop rule, flag on failure, auto-import adds the name.
   Integration tests in `tests/integration/test_suggestion_service.py`.
7. Remove the seven `@pytest.mark.skip` lines in `test_f54_same_dish.py`, then run
   `factory/validate all`, fixing existing tests that count classifier requests (see Risks).

## Test Plan

| Criterion | Proof |
|---|---|
| Normal form | `tests/unit/test_dishes.py`: trim, lower-case, collapse spaces, empty, 81 chars, non-printable, non-str |
| Prompt and strict parser | `tests/unit/test_llm_base.py` (or the existing prompt/parser unit file): prompt wording and data marking; unknown and repeated ids and bad values dropped; hostile extra text not kept; no `dishes` list raises `LlmUnavailableError` |
| Adapters | `respx` tests in `test_llm_anthropic.py`, `test_llm_openai.py`, `test_llm_gemini.py`: one request, no tools, parsed names; no model makes no request; empty input makes none; cut-off reply raises `LlmTruncatedError`; key absent from errors |
| Migration | `test_migrations.py`: `EXPECTED` lists the table and columns; `test_no_autogenerate_diff`; `test_0012` upgrades from 0011 with `recipe_classifications` rows kept and the new table empty; head asserts updated |
| Storage and staleness | `test_classification_service.py`: names stored once, redone only when `source_updated` changes, purged with a removed recipe, batches of 50, split on cut-off, one commit per request, "nothing pending" requests nothing, failure keeps stored names and sets `dishes_failed` |
| Auto-import counts | `test_suggestion_service.py`: an allow-listed import adds its name, and a second page with the same name in the same run is dropped; also for READBACK_FAILED |
| Title with no name or failed request | `test_suggestion_service.py`: left-out title is kept with no flag; failed request sets only `classification_failed`, logs step `dishes` without the key, and does not clear `ingredients_failed` |
| No write across a request | the service test asserts the session has no pending changes when the fake classifier's dishes request runs |
| AT-055 | the seven `test_f54_*` acceptance tests, enabled; AT-044 and all earlier acceptance tests run unchanged |
| Everything | `factory/validate all` |

## Risks

- Linked-provider tests now see extra `"dishes"` requests. A test that asserts the whole
  `fake_classifier.requests` list or its length would change. Acceptance tests must not be edited, so
  Build must find the cause in the implementation first. The default name (the normalised title) was
  designed so unrelated titles never match.
- A recipe the reply leaves out stays pending and is requested again every run; accepted, since the
  cost is one batch.
- Calling `name_dish` per surviving page after a failed request means repeated failed requests in one
  run. Accepted: each page is independent, and the run is bounded by `MAX_SEARCH_REQUESTS`.
- AT-044's run has a library dish name: nothing in this task changes `find_recipe_urls`, so its
  four-parameter stand-in still works. Build must check this test explicitly.
- Just after upgrade Find more matches by URL only until a plan has been made (ADR-020).

## Decisions

- No `avoid_dishes` or prompt change in T063 — both are T064's scope and ADR-023's finder change is built
  there; T063 only holds the name set in the run.
- A failed library dish-name step uses `CLASSIFY_FAILED` text via `failure_message`, after the recipe and
  ingredient failures — the task says it gives the same notice and flag as `recipes_failed`.
- `name_dish` returns a `DishNameResult` and the `SuggestionService` sets the plan flag — the
  classification service has no plan id, and ADR-023 puts the flag in a repository method committed at
  once.
- `FakeClassifier` gets a separate `dishes_cut_off_above` rather than widening `cut_off_above` — keeps
  every existing test's behaviour unchanged.
- Each surviving title is named even after an earlier failure in the same run — the ADR says one request
  per surviving page and gives no retry rule; skipping would add untested state.
- Dish-name rows are purged inside `delete_missing_recipes` — one call site in `LibraryService`, as the
  ADR says they are purged with the meal-fit rows.
