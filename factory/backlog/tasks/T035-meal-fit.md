# T035 — Meal fit
Epic: E11
Milestone: M4
Depends on: T033
Size: M
Priority: 30
Acceptance tests: AT-023

## Summary

Only recipes that suit the meal fill a cooked slot. A recipe's meal fit comes from its Mealie tags
or categories, then the AI classification, otherwise it fits every meal. Desserts, sauces and
sides never appear in a plan or as a manual swap choice. (ADR-012; PRD C4.)

## Scope

In scope:
- Mealie client: `Recipe.tags: frozenset[str]` (lower-cased names of tags and categories merged),
  read from `tags` and `categories` in `list_recipes` and `get_recipe` (camelCase inside
  `clients/mealie.py` only). `FakeMealie.add_recipe(..., tags=None, categories=None)` and
  `update_recipe` support them; add a contract test. Library service stores them in
  `recipe_cache.tags`.
- `domain/mealfit.py` (pure): `meal_fit(tags, classified_fit) -> frozenset[Meal]` with the order
  Mealie tags (`Breakfast`, `Lunch`, `Dinner`, `Not a meal`, case-insensitive, `Not a meal` wins),
  then the classified set, then every meal. Unit tests for every precedence case.
- The planner receives each recipe's meal fit and fills a cooked slot only with a recipe whose fit
  includes the slot's meal; leftover slots follow ADR-006 and ignore the target meal. An empty
  slot shows "No recipe — find more or leave empty". The slot options list (manual swap choices)
  applies the same rule for cooked slots. With no provider the cache labels are not used.
- Apply the labels from T033 in planning (classified fit passed in, unclassified means fits all).
- Unit and integration tests; the planner performance test still passes.

Out of scope: the reuse objective (T036); suggestion meal fit (T038).

## Acceptance Criteria

- [ ] AT-023 is enabled (`skip` markers removed, nothing else changed) and passes.
- [ ] AT-002, AT-004 and AT-008 pass unchanged (untagged library, no AI: every recipe fits every
      meal).
- [ ] A leftover slot is still filled by the source recipe whatever the target meal (unit test).
- [ ] `factory/validate all` passes.

## Notes

`tests/acceptance/test_f22_meal_fit.py` uses the `categories=` argument as well as `tags=`.
