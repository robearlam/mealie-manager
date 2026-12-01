# Build — T036: Reuse planner

Task: T036
Run: RUN-2026-12-01-T036-BUILD

## Summary

The planner now maximises weighted ingredient reuse (fewest empties, then highest reuse, then the
seeded order) instead of minimising distinct ingredients. With an AI provider linked, ingredients
compare by canonical name and perishables weigh 2.

- `domain/ingredients.py`: new `resolve(keys, labels, staples)` returning name -> weight.
- `domain/reuse.py` (new): `name_weights` and `reuse_score`.
- `domain/planner.py`: reworked search (running reuse, per-candidate gain, candidates ordered by
  gain descending with the seeded shuffle as tie order, admissible bound from per-meal maximum
  recipe weight less claimed leftover slots, single `_not_better` comparison). `plan_meals` takes
  `labels`; `PlanOutcome.distinct` became `reuse`. Budgets, `exhaustive` and leftover claiming
  are unchanged.
- `services/planning.py`: `_generate` passes `labels=classification.ingredients`; `get()` resolves
  recipe keys and each suggestion's ingredients to names before insights, chips, saving and
  `shared_keys`.
- `domain/insights.py`: docstrings only.

## Files Changed

- src/mealie_manager/domain/ingredients.py
- src/mealie_manager/domain/reuse.py (new)
- src/mealie_manager/domain/planner.py
- src/mealie_manager/domain/insights.py
- src/mealie_manager/services/planning.py
- factory/backlog/acceptance.toml (AT-024 enabled)
- tests/acceptance/test_f23_reuse_planning.py (skip markers removed, nothing else)
- tests/acceptance/test_f04_shared_ingredients.py is unchanged from the base commit (an earlier
  docstring reword was reverted; earlier increments' acceptance files must not change)
- tests/unit/test_planner.py, test_planner_leftovers.py, test_insights.py (updated for `reuse`)
- tests/unit/test_ingredients_resolve.py, test_reuse.py, test_planner_reuse.py (new)
- tests/integration/test_reuse_planning.py (new)
- tests/integration/test_plan_routes.py (two staples tests re-based on reuse)

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (194 source files); test pass:
  1399 passed, 41 skipped (pending PRD acceptance tests F24, F25, F27 and contract tests without
  `MEALIE_TEST_URL`), 3 deselected. This includes both 500-recipe performance tests, unchanged.
- Earlier rounds in this pass failed on lint (import order, ambiguous multiplication sign, seeded
  `random` in a test) and on tests encoding the old objective; all fixed (round 1 and 2 of 3).

## Acceptance Tests Enabled

- AT-024 (`tests/acceptance/test_f23_reuse_planning.py`): all nine tests enabled, passing.
  `enabled = true` set in `factory/backlog/acceptance.toml`.
- AT-003 (assertions unchanged), AT-004 and AT-008 still pass.

## Assumptions and Follow-ups

- Existing tests encoded the old objective; changes keep their intent:
  - Leftover tests: reuse never falls when a cook is added, so a leftover now appears only when it
    avoids an empty slot or is forced by a cook's claim. `test_same_meal_leftover_follows_the_cook...`
    and `test_surplus_portions_give_one_leftover_slot` use two recipes for three slots;
    `test_zero_empties_beats_reuse_with_leftovers` asserts no empty slot instead of a specific
    kind layout (ties on reuse 0).
  - `test_changed_staples_*` (two tests in `test_plan_routes.py`) used `Odd` as the cheapest recipe;
    they now use two recipes sharing three would-be staples (Odd1, Odd2), which win until the
    staples are set and then lose to Plain + Plus.
  - `test_to_buy_equals_the_planners_distinct` now computes the distinct count from the planned
    recipes (renamed accordingly).
- T038: `SuggestionService.place` still uses raw keys; plan page figures use resolved names.
- The plan page user-facing text "Fewest distinct ingredients to buy" is unchanged (no UI change in
  scope).

## Standards Additions

None.
