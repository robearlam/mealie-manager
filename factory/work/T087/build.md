# Build Record — T087: Reach the most preference points on plans with leftovers

Task: T087
Run: RUN-2026-12-29-T087-BUILD-REV2
Date: 2026-12-29

## Summary

Recovery fix pass for QA round 3 (`qa.md` issue 1, blocking) and issue 2.

- Added QA's two budget-limited tests first and ran them on the unchanged code. Both failed with
  the totals QA traced: (11, 20) instead of (11, 28), and (14, 36) instead of (14, 40).
- Issue 1: a claim goes first only when leftovers in the target slot would leave fewer slots empty
  overall. The slots left empty are the largest shortage of allowed cooks over any set of meals, so
  every set with that shortage must include the target's meal. This replaces the two-part check
  (target's meal or whole plan).
- Issue 2: `earnable` is now the best points of a recipe the no-repeat window allows on the
  target's date, from the same scan the claim cost uses.
- The simpler "try both orderings" approach was considered and not used. A points-first pass gives
  QA's two totals, but it cannot replace the claim-first pass. That pass would still need the new
  shortage rule, and the cheaper-later-feeder rule, or it could give up points where a claim is
  needed for one meal and a free feeder exists. The second pass would only have added code. This
  is by reasoning; it was not built.
- With no preference there is no bound, so the order is unchanged. The points bound values
  (`upper`) are unchanged. QA issues 3 and 4 were not addressed.

## Files Changed

- `src/mealie_manager/domain/pointsbound.py`: `_fewer_empties`, `_shortage`, `_best_points`;
  `target_outlook` uses them.
- `tests/integration/test_planner_performance.py`: the two new tests; the 14-day helper is now
  `_fortnight_plan`, taking the meals and leftover mode. Earlier assertions are unchanged.
- `tests/unit/test_planner_points.py`: a test that `earnable` respects the window; the existing
  outlook test now sets the recipe's last cook when it uses it, as the search does (assertions
  unchanged).
- `factory/decisions.md`: one entry, added with `factory-state`.

## Validation Evidence

`factory/validate all`, first run: FAIL (1/3). Tests passed (2237 passed, 61 skipped, 12
deselected); lint (formatting) and typecheck (a test helper's argument type) failed. Both fixed.

`factory/validate all`, final run: PASS (3/3).

- lint (`ruff check`, `ruff format --check`): PASS, 293 files already formatted.
- typecheck (`mypy`): PASS, no issues in 287 source files.
- test (`pytest`): PASS, 2237 passed, 61 skipped, 12 deselected (186 s). Contract tests skip
  without `MEALIE_TEST_URL`.

## Acceptance Tests Enabled

None; the task has no PRD acceptance tests. No acceptance test file was edited.

## Assumptions and Follow-ups

- The candidate order is still a heuristic; a search stopped by its budget is not guaranteed to
  find the best plan.
- The shortage rule scans up to seven sets of meals per node instead of two, so a time-limited
  search may cover fewer nodes (adds to QA issue 4). The 500-recipe tests pass.
- The issue 2 example in `qa.md` (41 against 45 points) was not run as a test; the unit test
  covers the rule.
