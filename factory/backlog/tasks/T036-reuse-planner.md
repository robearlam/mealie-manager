# T036 — Reuse planner
Epic: E11
Milestone: M4
Depends on: T035
Size: L
Priority: 20
Acceptance tests: AT-024

## Summary

The planner maximises ingredient reuse, weighted towards perishables, instead of minimising distinct
ingredients, and with an AI provider linked it compares ingredients by canonical name. (ADR-012;
PRD C5.)

## Scope

In scope:
- One shared ingredient resolver in `domain/ingredients.py`: key to canonical name when classified,
  otherwise Mealie's parsed food name or the cleaned text as today; weight 2 for a perishable
  ingredient and 1 otherwise (always 1 with no provider); staples match an ingredient's key or its
  canonical name.
- `domain/reuse.py` (pure): `reuse_score(plan_recipes)` = the sum over non-staple ingredients of
  `(k − 1) × weight` for the `k` cooked recipes using it. Leftover slots are not cooked recipes.
- Planner objective in order: fewest empty slots; (priority 2, after Regenerate only, added in
  T037 as a parameter with a no-op default); highest reuse score; the seed breaks ties. Rework the
  branch and bound with a new admissible upper bound on reuse (adding a recipe can raise the
  score). The existing budgets and cut-off surfacing stay. The 500-recipe, 7-day, 3-meal
  performance test must still pass.
- Insights (`domain/insights.py`) keep their signatures and receive resolved name sets, so the
  summary figures, chips and swap scoring (T038) agree with the planner.
- Reword the registry-visible docstrings in `tests/acceptance/test_f04_shared_ingredients.py` that
  quote distinct counts and the tie (two docstrings), changing no assertion. Update the planner
  unit tests (`test_planner.py`, `test_planner_leftovers.py`, `test_variety_swap.py`) for the new
  objective.

Out of scope: Regenerate's avoid list (T037); suggestion swaps (T038).

## Acceptance Criteria

- [ ] AT-024 is enabled (`skip` markers removed, nothing else changed) and passes.
- [ ] AT-003 (assertions unchanged), AT-004 and AT-008 pass.
- [ ] Unit tests: the C5 examples (A + D reuse 3 beats A + B 2; with perishables a tie of 4; three
      dinners A, B, D score 8), X + Y over P + Q, a canonical-name match across `2 chicken breasts,
      diced` and `chicken breast`, staples matching by canonical name.
- [ ] The 500-recipe performance test passes.
- [ ] `factory/validate all` passes.

## Notes

The old "distinct ingredient count" no longer matters in the objective, but the summary bar's
"to buy" figure still counts distinct names; keep it in insights.
