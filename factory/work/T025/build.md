# T025 Build: Planner cut-off surfacing

Run: RUN-2026-11-30-T025-BUILD. Commit: d76f3fc.

## Summary

- The plan page now shows "Approximate plan: the search was cut short" (`data-testid="plan-approximate"`, `role="status"`) when the planner stopped early. The flag is stored in the new `plans.exhaustive` column (migration `0002`, server default true, so old plans read as exhaustive). `regenerate` re-evaluates it. Manual swap and clear keep the stored flag.
- `plan_meals` now normalises staples itself with `staple_set`, and `PlanService` no longer calls `staple_set`.
- `PlanService._generate` passes `max_nodes=MAX_NODES` read from the `services.planning` module at call time, which is the test hook. A comment names it.
- Tests: `staple_set` test moved to `test_ingredients.py`. Added a raw-vs-normalised staples test. `test_empties_do_not_count_leftover_slots` is now exact (`[RECIPE, LEFTOVER, EMPTY]`, empties 1). Added `test_zero_empties_beats_fewer_ingredients_with_leftovers` (seeds 0-4). Added integration tests for create, reload and regenerate in both directions, and a migration test for the upgrade from `0001`.

## Files Changed

- `src/mealie_manager/domain/planner.py`
- `src/mealie_manager/services/planning.py`
- `src/mealie_manager/db/models.py`
- `src/mealie_manager/db/repositories.py` (`add(exhaustive=True)`, `set_exhaustive`)
- `src/mealie_manager/db/migrations/versions/0002_plan_exhaustive.py` (new)
- `src/mealie_manager/web/messages.py`
- `src/mealie_manager/web/routes/pages.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`
- `tests/unit/test_planner.py`, `tests/unit/test_ingredients.py`, `tests/unit/test_planner_leftovers.py`
- `tests/integration/test_plan_routes.py`, `tests/integration/test_migrations.py`

## Validation Evidence

- `factory/validate all`: PASS (3/3).
  - lint: pass (ruff check, 114 files formatted).
  - typecheck: pass (mypy strict, 109 source files).
  - test: pass, 570 passed, 36 skipped (contract tests skip without `MEALIE_TEST_URL`; pending acceptance tests for other tasks), 3 warnings.
- The performance tests and AT-003, AT-004, AT-008 were unedited and passed within the run.
- Not done: the planned sweep of `test_empties_do_not_count_leftover_slots` over seeds 0-5. An ad-hoc script was denied in this environment. The test passes at seed 1, and the plan argues the result does not depend on the seed with one recipe.

## Acceptance Tests Enabled

None. T025 delivers no pending PRD acceptance test. AT-003, AT-004 and AT-008 were already enabled and pass unchanged.

## Assumptions and follow-ups

- Follow-up for a human: `plan-approximate` is a new `data-testid` and is not in the design standard's vocabulary. The standard is protected, so I did not edit it.
- The message wording is not in the PRD (set in the plan).
- Plan headings were checked with `factory-verify headings build.md`: Summary, Files Changed, Validation Evidence, Acceptance Tests Enabled. This record uses them, plus an extra "Assumptions and follow-ups" section.
