# Build Record — T090: Plan around meals already in Mealie

Task: T090
Run: RUN-2026-12-29-T090-BUILD
Date: 2026-12-29
Commit: 88a82e5

## Summary

With the new `reuse_existing` box ticked, library recipes already in Mealie's meal plan on the
plan's dates (outside its slots) count towards ingredient reuse and the no-repeat window. They are
stored with the plan, named under the grid, re-read by Regenerate, and never filled, bought, saved
or changed. The plan's slices were implemented as written.

## Files Changed

- `src/mealie_manager/domain/counted.py` (new), `domain/models.py`, `domain/variety.py`,
  `domain/planner.py`, `domain/pointsbound.py`
- `src/mealie_manager/db/migrations/versions/0015_counted_meals.py` (new), `db/models.py`,
  `db/repositories.py`
- `src/mealie_manager/services/planning.py`, `web/forms.py`, `web/routes/pages.py`, `messages.py`
- `src/mealie_manager/web/templates/partials/plan_form.html`, `plan_grid.html`,
  `web/static/app.css`
- Tests: `tests/unit/test_counted.py`, `tests/unit/test_planner_counted.py`,
  `tests/integration/test_plan_counted.py` (new); `tests/unit/test_variety.py`,
  `test_planner_points.py`, `test_forms.py`, `tests/integration/test_migrations.py`,
  `tests/browser/test_run_flows.py`
- `factory/decisions.md`, `factory/work/T090/plan.md`

## Validation Evidence

`factory/validate all` (one round): PASS, 3/3.

- lint (`ruff check`, `ruff format --check`): PASS, 299 files.
- typecheck (`mypy`): PASS, 293 source files.
- test (`pytest`): PASS, 2348 passed, 53 skipped, 12 deselected. The skips include the contract
  tests (`MEALIE_TEST_URL` is not set) and the pending acceptance tests.

Before it, `uv run ruff format .` changed nothing. CI is unchanged.

## Acceptance Tests Enabled

None, as the plan says. AT-083 keeps its skip markers until T091.

Assumptions and follow-ups:

- **AT-083 has a defect that T091 will hit.** `tests/acceptance/test_f82_reuse_mealie_meals.py`
  plans 1 day from `2026-12-28` (`_lunches` defaults to `days=1`) but puts the stir-fry on
  `2026-12-29`, which is not a plan date, so ADR-032 does not count it. The PRD example is a
  5-lunch plan. By reading the code and tests (they were not run), these cannot pass as written:
  `counted_ingredients_drive_the_choice`, `the_counted_meals_stay_until_regenerate` (its second
  entry is on the 28th, so it would count 1, not 2) and
  `the_web_search_is_asked_to_use_counted_ingredients`. The file was not edited.
- The T090 integration tests cover the same behaviour with plans that start on `2026-12-29`.
- As the plan notes, chips, "to buy", swaps and suggestions ignore counted meals until T091.

## Standards Additions

- `data-testid="counted-meals"`: the line under the plan grid.
- Plan form field `reuse_existing` (value `on`).
