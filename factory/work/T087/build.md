# Build Record — T087: Reach the most preference points on plans with leftovers

Task: T087
Run: RUN-2026-12-29-T087-BUILD-3
Date: 2026-12-29

## Summary

Second fix pass, for the two blocking issues of QA round 2 ("Next day's lunch" plans with few lunch
recipes, search stopped by its budget).

- Confirmed on baf7703 before changing `domain/`. Both new tests failed: 34 points instead of 56
  (1 empty slot either way), and 1 empty slot instead of 0 with a 7-day window.
- Issue 1: a claiming cook goes first only when no later slot can make the same leftovers at a
  lower cost in points (the slot's best cook minus its best claiming cook).
- Issue 2: the shortage check now counts the cooks the no-repeat window still allows in the open
  slots ahead, from each recipe's last cook so far.
- The 28 and 43 point totals and the three round 1 `next_day_lunch` cases still pass. With no
  preference there is no bound, so the order is unchanged. The points bound values are unchanged.
- QA's non-blocking findings (issues 3 to 5) were not addressed.

## Files Changed

- `src/mealie_manager/domain/pointsbound.py`: `target_outlook`, with two helpers.
- `src/mealie_manager/domain/planner.py`: names and docstrings for the sort key.
- `tests/integration/test_planner_performance.py`: two budget-limited tests.

## Validation Evidence

`factory/validate all` (PASS, 3/3):

- lint (`ruff check`, `ruff format --check`): PASS, 293 files already formatted.
- typecheck (`mypy`): PASS, no issues in 287 source files.
- test (`pytest`): PASS, 2234 passed, 61 skipped, 12 deselected (188 s). Contract tests skip
  without `MEALIE_TEST_URL`.

## Acceptance Tests Enabled

None; the task has no PRD acceptance tests. No acceptance test file was edited.

## Assumptions and Follow-ups

- "Lower cost" is strict: at equal cost the earlier slot claims.
- The candidate order is still a heuristic; a search stopped by its budget is not guaranteed to
  find the best plan.
- The shortage check now walks recipes and slots, so a time-limited search may cover fewer nodes
  (adds to QA issue 5). The 500-recipe tests pass.
