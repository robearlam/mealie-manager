# Build Record — T063: Drop web recipes for dishes the library already has

Task: T063
Run: RUN-2026-12-06-T063-BUILD
Date: 2026-12-06

## Summary

Built the plan's seven slices. The active AI provider now names every library recipe (stored once in
`recipe_dish_names`, redone only when `source_updated` changes, purged with the meal-fit rows) and each
surviving web preview title (one request, not stored). A preview whose dish name is in the run's
library-name set is dropped before it is stored or auto-imported; its URL stays in `run.seen`, so it
counts towards the shortfall and is excluded from the next search. After a successful import in a run,
that title's name joins the set. A failed library step gives the existing classification notice and
`plans.classification_failed`; a failed web-title request sets only that flag (committed at once) and is
logged with step `dishes`. `find_recipe_urls`, `RecipeUrlFinder`, `build_prompt` and `FakeUrlFinder` are
unchanged, so AT-044's four-parameter stand-in still works.

Existing integration tests that counted classifier requests (`test_classification_plan.py`,
`test_classification_service.py::test_nothing_pending_makes_no_request`) were updated for the extra
"dishes" request; the cause was the new (intended) request kind, not an implementation fault. No
acceptance test was edited except removing the skip markers (and the then-unused `import pytest`) in
`test_f54_same_dish.py`.

## Files Changed

- `src/mealie_manager/domain/dishes.py` (new): `normalise_dish`, `MAX_DISH_NAME`.
- `src/mealie_manager/clients/llm/base.py`: `classify_dish_names` on the port and `ClassifierMixin`,
  `build_dish_name_prompt`, `parse_dish_names`.
- `src/mealie_manager/db/models.py`: `RecipeDishName`.
- `src/mealie_manager/db/migrations/versions/0012_recipe_dish_names.py` (new).
- `src/mealie_manager/db/repositories.py`: `dish_rows`, `upsert_dish_names`, purge in
  `delete_missing_recipes`, `PlanRepository.mark_classification_failed`.
- `src/mealie_manager/services/classification.py`: `DISH_BATCH_SIZE`, `dishes` step, `dish_names` and
  `dishes_failed` on the result, `DishNameResult`, `name_dish`, `failure_message`.
- `src/mealie_manager/services/planning.py`: plan flag includes `dishes_failed`.
- `src/mealie_manager/services/suggestion.py`: run name set, `_dish`, drop rule, auto-import adds name.
- `tests/fakes/fake_llm.py`: `classify_dish_names`, `dishes_cut_off_above`, `fail_dishes` honoured.
- `tests/acceptance/test_f54_same_dish.py`: skip markers removed.
- `factory/backlog/acceptance.toml`: AT-055 `enabled = true`.
- Tests: `tests/unit/test_dishes.py` (new), `tests/unit/test_llm_classification_parser.py`,
  `tests/unit/test_fake_classifier.py`, `tests/integration/test_llm_{anthropic,openai,gemini}.py`,
  `tests/integration/test_migrations.py`, `tests/integration/test_classification_service.py`,
  `tests/integration/test_classification_plan.py`, `tests/integration/test_suggestion_service.py`.

## Validation Evidence

- `factory/validate all`: PASS (3/3): lint PASS (249 files formatted), typecheck PASS (244 source files,
  no issues), test PASS (1902 passed, 22 skipped, 12 deselected). The skips are the contract tests (no
  `MEALIE_TEST_URL`) and the pending `test_f55_search_avoids_dishes.py` (T064).
- `uv run pytest tests/acceptance` (focused, before the full run): 281 passed, 1 skipped (AT-056, T064).
  AT-044 (`test_f43_find_more_...`) passes unchanged.

## Acceptance Tests Enabled

- AT-055: all seven tests in `tests/acceptance/test_f54_same_dish.py` (skip markers removed, assertions
  unchanged); `enabled = true` in `factory/backlog/acceptance.toml`.

## Assumptions and Follow-ups

- A recipe the reply leaves out stays pending and is requested again each run (accepted in the plan).
- `_dish` names each surviving page even after an earlier failure in the same run (per the plan).
- Follow-up T064: `avoid_dishes` on the finder and the prompt list; `test_f55_*` stays pending.

## Standards Additions

- Classifier request kind `"dishes"` (in `FakeClassifier.requests`) and log step `dishes`.
- Table `recipe_dish_names` (migration `0012`); `FakeClassifier.dishes_cut_off_above`.
