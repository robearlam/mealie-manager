# T083 — Plan by Lower calorie and Higher protein using Mealie's figures
Epic: E34
Milestone: M17
Depends on: None
Size: L
Priority: 10
Acceptance tests: AT-076, AT-077

## Summary

The user ticks preferences on the plan form, the plan stores and shows them, and the planner
chooses recipes by preference points before ingredient reuse, using calorie and protein levels
from Mealie's nutrition figures (PRD 014 C1, C2, N1 from Mealie; C5; ADR-029).

## Scope

In scope:
- `domain/levels.py`: levels, preferences, the first number in a nutrition value, the thresholds,
  preference points (ADR-029).
- `MealieClient` reads `nutrition.calories` and `nutrition.proteinContent` with the recipe detail;
  `FakeMealie.add_recipe(calories=..., protein=...)` under the testing standard's names; a contract
  test for the nutrition of a recipe.
- Revision `0013` as ADR-029 lists it (including `recipe_ai_levels`, unused until T085).
- The one-off re-read of every recipe (`nutrition_reread_done`), sharing the detail read with the
  tags re-read.
- The Preferences group on the plan form (all three boxes; "Lower cost" disabled with its hint
  without a provider with a model, and ignored if posted), `plans.preferences`, Regenerate, and
  `plan-preferences` beside the heading.
- Planner points, and the swap-option order (points, then reuse, then name; name order with no
  preference).
- C5: change the Out of Scope line about nutrition in `factory/prd.md` to the PRD 014 wording.

Out of scope: level chips and summary figures (T084), AI levels (T085), web previews, the
description box and counted Mealie meals (M18). Never writing or storing nutrition figures.

## Acceptance Criteria

- [ ] AT-076 and AT-077 are enabled and pass.
- [ ] With no preference ticked, the plan for a given seed is the same as before this task; the
      earlier planner and acceptance tests pass unedited.
- [ ] Unit tests cover `domain/levels.py`, including 400/401/650/651 kcal, 25/24.9/10/9 g, a
      thousands separator, a value with no number, and points per level.
- [ ] Unit tests compare the planner with a brute-force search on small libraries with points, and
      the 500-recipe performance test passes with a preference ticked as well as without.
- [ ] A migration test covers upgrading to `0013`; earlier plans show no preferences.
- [ ] `factory/prd.md` has the new Out of Scope wording.
- [ ] `factory/validate all` passes.

## Notes

A "Lower cost" plan scores every recipe 1 until T085 adds cost levels. A stored `lower_cost` stays
on Regenerate without a provider.
