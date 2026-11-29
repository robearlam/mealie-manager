# T007 — Leftovers
Epic: E3
Milestone: M1
Depends on: T006
Size: M
Priority: 40
Acceptance tests: AT-004

## Summary

Place leftover slots after cooked ones according to the plan's leftover setting (PRD feature 5).

## Scope

In scope:
- `domain/planner.py` leftover placement per ADR-006: portions = servings minus people (missing
  or zero servings = people); one leftover slot when portions >= people; targets `same_meal`,
  `next_day_lunch`, `none`; no target outside the plan or on an already decided slot; leftover
  slots never cook and never produce leftovers; assigning a recipe places its leftover slot at
  once so the search sees it.
- Slot rendering: `data-kind="leftover"` and text "Leftovers: <recipe name>"; the note
  "serves S, cooking for P" in `data-testid="slot-note"` when servings are below people.
- `POST /plans` validation: `next_day_lunch` is refused when lunch is not chosen.
- Unit tests for each PRD example, the surplus drop, last-day and missing-slot cases.

Out of scope: preferring leftover-producing recipes (the objective is unchanged), scaling.

## Acceptance Criteria

- [ ] AT-004: skip markers removed from `test_f05_leftovers.py`; all pass.
- [ ] Tests in T005 and T006 still pass.
- [ ] `factory/validate all` passes.

## Notes

Slot count stays `days x meals`; leftover slots replace cooked slots.
