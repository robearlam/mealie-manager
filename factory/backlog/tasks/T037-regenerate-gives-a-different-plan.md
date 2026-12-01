# T037 — Regenerate gives a different plan
Epic: E11
Milestone: M4
Depends on: T036
Size: S
Priority: 30
Acceptance tests: AT-026

## Summary

Regenerate plans again, using the recipes cooked in the current plan only where nothing else can
fill a slot. (ADR-012; PRD C6.)

## Scope

In scope:
- The planner's second priority: after the number of empty slots and before reuse, the fewest
  recipes taken from `avoid_recipe_ids`. `POST /plans/{plan_id}/regenerate` passes the recipe ids
  cooked in the plan being replaced. Variety rule, meal fit and leftovers apply as usual, and web
  suggestions are found again for the new plan, as today. Regenerate still draws a new seed.
- Classification runs first on Regenerate and recomputes `plans.classification_failed`.
- Update the regenerate integration tests (`test_plan_editing.py`, `test_plan_discovery_routes.py`,
  `test_plan_routes.py`) and add planner unit tests for the priority.

Out of scope: any UI change to the Regenerate button.

## Acceptance Criteria

- [ ] AT-026 is enabled (`skip` markers removed, nothing else changed) and passes.
- [ ] A unit test shows the avoid list yields to fewer empty slots (4 recipes: the 4th plus two of
      the old three).
- [ ] An old plan (stored before the upgrade) regenerates under the new rules.
- [ ] `factory/validate all` passes.

## Notes

None.
