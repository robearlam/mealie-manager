# T005 — Planner with shared ingredients
Epic: E3
Milestone: M1
Depends on: T004
Size: L
Priority: 60
Acceptance tests: AT-003

## Summary

Fill the plan's slots from the library so that the number of distinct non-staple ingredients is
minimal, with seeded tie-breaking (PRD feature 4).

## Scope

In scope:
- `domain/planner.py` per ADR-006: pure depth-first branch and bound over cooked slots, seeded
  shuffle then stable sort by new keys, node and time budgets (injectable monotonic clock),
  lexicographic objective (empty slots, then distinct keys). In this task a recipe is cooked at
  most once per plan; spacing rules arrive in T006 and leftovers in T007.
- Staples: a setting with the default list (salt, pepper, black pepper, olive oil, vegetable oil,
  water), applied after the same normalisation; read from settings (editing UI comes in T006).
- Planning service wiring `POST /plans` to the planner; slots render `data-kind="recipe"` with
  `data-recipe-id` and the recipe name, or `empty` with "No recipe — find more or leave empty".
  Planning works with no LLM.
- Unit tests of the PRD example library (2 dinners, 3 dinners, staples) with several seeds;
  `tests/integration/test_planner_performance.py` (500 synthetic recipes, 7 days x 3 meals, under
  10 s).

Out of scope: variety history, leftovers, web suggestions.

## Acceptance Criteria

- [ ] AT-003: skip markers removed from `test_f04_shared_ingredients.py`; all pass.
- [ ] Same seed gives the same plan; different seeds only vary among tied plans.
- [ ] The performance test passes.
- [ ] `factory/validate all` passes.

## Notes

The planner is pure: no Mealie, no DB, no clock inside `domain/`.
