# T006 — Variety rule and planning settings
Epic: E3
Milestone: M1
Depends on: T005
Size: L
Priority: 50
Acceptance tests: AT-008

## Summary

The hard no-repeat window, fed by Mealie's meal-plan history, and the planning settings form
(PRD feature 12).

## Scope

In scope:
- `MealieClient` meal-plan read for `start-N+1 .. start-1` (recipe-linked entries only; notes
  ignored); `FakeMealie` handler and contract test.
- `domain/variety.py` and planner integration per ADR-006: history blocks, in-plan spacing of at
  least N days (N > 0), at most one cook per plan when N = 0, no history fetch when N = 0. Slots
  that cannot be filled stay `empty`.
- `POST /settings/planning` with `no_repeat_days` (0-365, default 14), `suggestion_count` (0-10,
  default 3, stored for M2), `staples` (one per line); 422 with `Must be between 0 and 365` in
  `data-testid="error-no_repeat_days"`; settings page section; staples editable here.
- Unit tests for the boundaries (0, 1, 7, 14, 365, 366) and the PRD examples.

Out of scope: web suggestions, matching `org_url` of suggestions (M2), manual swaps (T008).

## Acceptance Criteria

- [ ] AT-008: skip markers removed from `test_f12_variety.py`; all pass.
- [ ] History comes only from Mealie; the app never repeats a recipe to fill a slot.
- [ ] `factory/validate all` passes.

## Notes

One rule for history and in-plan (ADR-006, amended at checkpoint): a recipe may be cooked
on day x only if x − (last cook date) ≥ N. History therefore covers start-N+1 through start-1.
Add a boundary test: N=14, start 2026-12-15, recipe cooked 2026-12-01 (exactly 14 days before)
→ allowed; cooked 2026-12-02 → blocked.
