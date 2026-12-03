# T054 Build — Best reuse in a complete search

Task: T054. Run: RUN-2026-12-03-T054-BUILD. Commit: 06e2df5.

## Summary

In `_library` (`domain/planner.py`), a recipe's total now sums the library-wide weights of its
resolved non-staple names, the same weights the score uses. The search bound can no longer fall
below what a recipe can add when labels merge raw names (ADR-019). The `_Library` docstring says
so. Nothing else in the planner changed.

The new brute-force test was run before the fix and failed: case 80, planner
`(empties, avoided, -reuse) = (0, 0, -6)` against a brute-force best of `(0, 0, -8)`. It passes
after the fix. This confirms by execution the cause the plan described.

Assumptions: none beyond the plan. No dependencies, CI changes or Standards Additions.

Follow-up (from the plan's risks): the bound is looser for labelled libraries, so large ones may
stop on a budget more often. The performance test uses no labels and does not measure this.

## Files Changed

- `src/mealie_manager/domain/planner.py`: the fix and docstring.
- `tests/unit/test_planner_bound.py` (new): 3,000 seeded random cases against a brute force.
- `tests/acceptance/test_f41_best_reuse.py`: skip marker removed; assertions unchanged.
- `factory/backlog/acceptance.toml`: AT-042 `enabled = true`.
- `factory/decisions.md`: entries appended by Plan, committed with this pass.
- `factory/work/T054/plan.md`: the task plan, committed with this pass.

## Validation Evidence

- `uv run pytest tests/unit/test_planner_bound.py` before the fix: 1 failed (case 80).
- `uv run pytest tests/unit/test_planner_bound.py tests/acceptance/test_f41_best_reuse.py
  tests/integration/test_planner_performance.py --durations=5` after the fix: 11 passed. The
  brute-force test took 0.35 s and each performance test 5.00 s (limit 10 s).
- `factory/validate all`: PASS (3/3), on the first round.
  - lint: PASS, 237 files already formatted.
  - typecheck: PASS, no issues in 232 source files.
  - test: PASS, 1755 passed, 18 skipped, 12 deselected, 11 warnings. The skips include contract
    tests without `MEALIE_TEST_URL`.

## Acceptance Tests Enabled

- AT-042 `tests/acceptance/test_f41_best_reuse.py`: passes for all 8 seeds.
