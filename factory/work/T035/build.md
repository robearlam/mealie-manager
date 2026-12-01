# Build Record — T035: Meal fit

Task: T035
Run: RUN-2026-12-01-T035-BUILD
Date: 2026-12-01

## Summary

Implemented every plan slice: tags and categories on the Mealie client, FakeMealie, cache and `Recipe`; pure `domain/mealfit.py`; the planner's per-slot meal filter; `swap_options` meal filter; `ClassificationService.labels()`; `PlanEditService` and `deps` wiring; `PlanService._generate` passing `meal_fit`. The plan template check (`factory-verify template task-plan.md`) ran and the plan's headings match.

**BLOCKED: 1 of 7 AT-023 acceptance tests fails and cannot pass without editing it.** `test_f22_untagged_library_without_ai_is_unchanged` creates 2 recipes and plans 2 days with breakfast and dinner (4 cooked slots). The default `no_repeat_days` is 14, so each recipe can be cooked once in the plan and 2 slots are empty, with or without this task's change. The test asserts all four slots are `recipe`. This is a defect in the PRD example's setup, not in the implementation. The plan said only the skip markers may change, and the testing standard says not to edit an example silently, so I left the test as written (marker removed, failing). The smallest fix is one of: add two more recipes to the test, or `set_planning(logged_in_client, no_repeat_days=0)` first. Please decide; the assertion itself need not change. The other 11 acceptance cases pass.

## Files Changed

- `src/mealie_manager/domain/models.py`: `tags` on `RecipeSummary`, `RecipeDetail`, `Recipe`.
- `src/mealie_manager/domain/mealfit.py` (new): `tag_meal_fit`, `effective_meal_fit`, `meal_fit`, `meal_fits`.
- `src/mealie_manager/domain/planner.py`: `meal_fit` parameter and the cooked-slot candidate filter.
- `src/mealie_manager/domain/variety.py`: `swap_options(meal=, meal_fit=)`.
- `src/mealie_manager/clients/mealie.py`: `_tag_names`, used by list and detail.
- `src/mealie_manager/db/repositories.py`: `RecipeCacheRepository.upsert(tags=)`.
- `src/mealie_manager/services/library.py`, `classification.py` (`labels()`), `planning.py`, `plan_editing.py`.
- `src/mealie_manager/web/deps.py`: `get_plan_edit_service` passes classification.
- `tests/fakes/fake_mealie.py`: `tags` and `categories` on add, update, list and detail JSON.
- `tests/acceptance/test_f22_meal_fit.py`: seven skip markers removed, nothing else.
- `factory/backlog/acceptance.toml`: AT-023 `enabled = true`.
- New tests: `tests/unit/test_mealfit.py`, `tests/unit/test_planner_mealfit.py`, `tests/unit/test_mealie_client_tags.py`, `tests/integration/test_meal_fit.py`; contract test added to `tests/contract/test_mealie_recipes.py` (skips without `MEALIE_TEST_URL`, so not run here).

## Validation Evidence

- `factory/validate all`: lint PASS, typecheck PASS (189 source files), test FAIL: 1 failed, 1323 passed, 73 skipped, 3 deselected. The one failure is `test_f22_untagged_library_without_ai_is_unchanged` described above.
- Focused runs: `uv run pytest tests/unit` 640 passed; `tests/integration/test_meal_fit.py` 7 passed; `tests/acceptance/test_f22_meal_fit.py` 11 passed, 1 failed.
- Performance test (500 recipes) is in the full run and passed.

## Acceptance Tests Enabled

AT-023 (`tests/acceptance/test_f22_meal_fit.py`): markers removed and `enabled = true`. Passing: AI not-a-meal (4 seeds), `Not a meal` tag (3 cases), category, tag beats AI, no eligible recipe, swap options. Failing: untagged library (see Summary).

## Assumptions and Follow-ups

- No CI change. No new dependency.
- Existing cache rows keep `tags = []` until their recipe's `dateUpdated` changes (plan Decision).
- The contract test lists the recipe through the first 3 list pages only and tolerates the list omitting it; real Mealie list tag support is unconfirmed.

## Standards Additions

None.
