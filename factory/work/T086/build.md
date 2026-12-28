# Build Record — T086: Steady the browser plan waits and tighten the level tests

Task: T086
Run: RUN-2026-12-29-T086-BUILD
Date: 2026-12-29

## Summary

- Added `PLAN_TIMEOUT_MS` (30 s) and `wait_for_plan(page)` to `tests/browser/conftest.py`, and used
  it at every row of the plan's table. URL and Find more assertions now come after it.
- The regenerate level test holds the HTMX run, posts seed 7, and asserts two `High calorie` chips
  and `0 of 2 meals low calorie`, after `2 of 2` before it. The planner had not run this
  expectation; it holds against real behaviour in both cases.
- Added the HTMX swap test and the preference-line (swap, then clear) test, which share a
  `_swap_to_the_toastie` helper.
- The approve test now runs `full-page` and `htmx`.
- The recipe prompt test asserts the reply shape with `calorie`, `protein` and `cost`.
- Commit `d1776de`. Only files under `tests/` changed; no `src/` change, dependency, retry plugin or
  new skip.

## Files Changed

- `tests/browser/conftest.py`
- `tests/browser/test_plan_and_save.py`
- `tests/browser/test_plan_layout.py`
- `tests/browser/test_restyle.py`
- `tests/browser/test_run_flows.py`
- `tests/browser/test_run_overlay.py`
- `tests/browser/test_suggestions.py`
- `tests/integration/test_plan_insights.py`
- `tests/unit/test_llm_classification_parser.py`

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate all` | PASS 3/3: lint (293 files formatted), typecheck (287 source files), test (2220 passed, 61 skipped, 12 deselected) |
| `uv run pytest tests/browser` (run 1) | 35 passed |
| `uv run pytest tests/browser` (run 2) | 35 passed |
| `uv run pytest tests/browser` (run 3) | 35 passed |
| `uv run pytest tests/integration/test_plan_insights.py -v -k "regenerate or swap or preference_line or approving"` | 8 passed, 5 deselected |

No validate-fix round was needed.

A search of `tests/browser` sources for `plan-grid` finds only the helper, `test_restyle.py:61` and
`test_run_overlay.py:168`, as the Test Plan expects.

## Acceptance Tests Enabled

None; the task has no PRD acceptance tests.

## Assumptions and Follow-ups

- No browser wait timed out, so the other 5 s waits named under the plan's Risks are unchanged.
- Three clean runs make the flake less likely; they do not show it is gone.
- The planner's decision-log entries in `factory/decisions.md` and `factory/work/T086/` were left
  uncommitted for the factory to handle.
