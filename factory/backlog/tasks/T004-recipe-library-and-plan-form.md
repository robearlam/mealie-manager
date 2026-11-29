# T004 — Recipe library and plan form
Epic: E2
Milestone: M1
Depends on: T003
Size: L
Priority: 70
Acceptance tests: AT-002

## Summary

Read the recipe library from Mealie and accept a validated plan request that creates a plan with
its empty slots and shows the review page (PRD feature 3).

## Scope

In scope:
- `MealieClient` recipe list (paged) and recipe detail methods, mapped to domain models
  (id, name, servings from `recipeServings`, parsed ingredient food names with text fallback,
  `org_url`); `FakeMealie` handlers and contract tests.
- `recipe_cache` refresh per plan generation; `domain/models.py` and `domain/ingredients.py`
  (key normalisation: parsed food name, else ingredient text with quantities and units removed;
  lowercased and trimmed).
- Plan form at `GET /` (fields `start`, `days` 1-14, `people` 1-12, `meals`, `leftovers`, hidden
  `seed`); start defaults to tomorrow from the clock; the "Next day's lunch" radio is `disabled`
  unless lunch is selected, re-rendered through `GET /?meals=...` for HTMX.
- `POST /plans` validates (422 with `Choose at least one meal` in `data-testid="error-meals"` and
  similar field errors), stores the plan and one slot per (day, meal) in order, redirects to
  `GET /plans/{id}` which renders the grid with `data-testid="slot-<date>-<meal>"` and
  `data-kind`. Slots are left `empty` here; the planner arrives in T005.
- Unit tests for ingredient normalisation and form validation boundaries (days 1 and 14, people
  1 and 12).

Out of scope: choosing recipes, leftovers, history.

## Acceptance Criteria

- [ ] AT-002: skip markers removed from `test_f03_plan_configuration.py`; all pass.
- [ ] Recipe paging handles more than one page in the fake.
- [ ] `factory/validate all` passes.

## Notes

The plan is held in SQLite between generation, review and save (intake).
