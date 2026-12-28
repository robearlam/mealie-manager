# T091 — Show counted meals in chips, swaps and the web search
Epic: E36
Milestone: M18
Depends on: T089, T090
Size: M
Priority: 60
Acceptance tests: AT-083

## Summary

The shared-ingredient chips, swap options, suggestion placement and web search all see the meals
the plan counted, while "to buy" and saving do not (PRD 014 N4, ADR-032).

## Scope

In scope:
- `plan_insights` takes the counted recipe ids: `×N` includes them, and "shared across meals" is the
  names at least one planned recipe uses that are used twice or more overall.
- "To buy", the shopping list, the suggestion saving and preference figures look at planned recipes
  only.
- Swap options apply the date rule to the stored counted meals (only when `no_repeat_days` is above
  0) and count their ingredients in the reuse score.
- Placement and the search's ingredient list include the counted names; suggestion cards mark
  counted ingredients as shared.

Out of scope: reading Mealie again on a page view or an edit.

## Acceptance Criteria

- [ ] AT-083 is enabled and passes.
- [ ] Unit tests for the insights with counted meals: `×N`, shared, "to buy" and the suggestion
      saving.
- [ ] Integration tests: a swap option blocked by a counted date; placement with a counted name.
- [ ] A plan with no counted meals shows and behaves as before; `factory/validate all` passes.

## Notes

The stored list can be out of date until Regenerate (ADR-032); that is expected.
