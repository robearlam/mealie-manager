# Build Record — T035: Meal fit

Task: T035
Run: RUN-2026-12-01-T035-BUILD
Date: 2026-12-01

## Summary

Implemented every plan slice: tags and categories on the Mealie client, FakeMealie, cache and `Recipe`; pure `domain/mealfit.py`; the planner's per-slot meal filter; `swap_options` meal filter; `ClassificationService.labels()`; `PlanEditService` and `deps` wiring; `PlanService._generate` passing `meal_fit`. The plan template check (`factory-verify template task-plan.md`) ran and the plan's headings match.

**Test-setup correction (coordinator decision):** `test_f22_untagged_library_without_ai_is_unchanged` created 2 recipes for 4 cooked slots (2 days, breakfast and dinner). With the default `no_repeat_days` of 14 two slots stay empty, with or without this task, so the setup could not meet its own assertion. Per the coordinator I added two recipes ("Fish pie", "Veg curry") so there are 4 for 4 slots. The assertion and docstring are unchanged, and `no_repeat_days` is not altered. All 12 AT-023 cases now pass.

## Fix pass (RUN-2026-12-01-T035-BUILD-2): CI contract failure

CI failed `tests/contract/test_mealie_recipes.py::test_tags_and_categories_read_back_merged_and_lower_cased`: `get_recipe(slug).tags` held only the tag. Cause: the client read categories from the key `categories`, but Mealie v2 returns a recipe's categories under `recipeCategory` (the contract test already PUT them there). `FakeMealie` had the same wrong key, so unit tests passed. Fix: `_tag_names` in `clients/mealie.py` now reads `tags` and `recipeCategory`; `FakeMealie` list and detail JSON emit `recipeCategory`; `tests/unit/test_mealie_client_tags.py` malformed-input cases use `recipeCategory`. I could not run the contract test here (no `MEALIE_TEST_URL`); the fix is from reasoning about Mealie's schema (`RecipeSummary.recipe_category` with alias `recipeCategory`), so CI is the confirmation.

Fix-pass files: `src/mealie_manager/clients/mealie.py`, `tests/fakes/fake_mealie.py`, `tests/unit/test_mealie_client_tags.py`.

Fix-pass validation: `factory/validate all` lint PASS, typecheck PASS (189 files), test PASS (1324 passed, 73 skipped, 3 deselected). RESULT: PASS (3/3).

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
- `tests/acceptance/test_f22_meal_fit.py`: seven skip markers removed; two recipes added to the untagged-library test setup.
- `factory/backlog/acceptance.toml`: AT-023 `enabled = true`.
- New tests: `tests/unit/test_mealfit.py`, `tests/unit/test_planner_mealfit.py`, `tests/unit/test_mealie_client_tags.py`, `tests/integration/test_meal_fit.py`; contract test added to `tests/contract/test_mealie_recipes.py` (skips without `MEALIE_TEST_URL`, so not run here).

## Validation Evidence

- `factory/validate all`: lint PASS, typecheck PASS (189 source files), test PASS: 1324 passed, 73 skipped, 3 deselected. RESULT: PASS (3/3).
- Performance test (500 recipes) is in the full run and passed.

## Acceptance Tests Enabled

AT-023 (`tests/acceptance/test_f22_meal_fit.py`): markers removed and `enabled = true`. All pass: AI not-a-meal (4 seeds), `Not a meal` tag (3 cases), category, tag beats AI, no eligible recipe, untagged library (setup corrected, see Summary), swap options.

## Assumptions and Follow-ups

- No CI change. No new dependency.
- Existing cache rows keep `tags = []` until their recipe's `dateUpdated` changes (plan Decision).
- The contract test lists the recipe through the first 3 list pages only and tolerates the list omitting it; real Mealie list tag support is unconfirmed.

## Standards Additions

None.
