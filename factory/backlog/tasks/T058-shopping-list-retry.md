# T058 — Shopping-list retry
Epic: E21
Milestone: M7
Depends on: T057
Size: M
Priority: 50
Acceptance tests: AT-049

## Summary

A recipe that missed the plan's shopping list is added on the next save, and never added twice
(PRD 006 C9, ADR-018). Depends on T057 only for the migration order.

## Scope

In scope:
- Revision `0011`: `plans.listed_recipe_ids` (JSON, not null, default `[]`), backfilled for plans
  with a list from their saved `recipe` slots.
- Recipes to add are the distinct saved recipe-slot ids not yet recorded; each successful addition
  is recorded and committed at once. "Nothing new to save" and the `saved` status follow ADR-018.

Out of scope: lists deleted by hand in Mealie, recipes whose meal-plan entry failed, additions that
time out after Mealie applied them.

## Acceptance Criteria

- [ ] AT-049 is enabled and passes; `test_f10_partial_failure_reports_saved_and_failed_entries` is
      unchanged and passes.
- [ ] Integration tests cover a recipe swapped out and back (not added again), a list that failed
      to be created, and the partial-to-saved status change.
- [ ] The migration test covers `0011` and its backfill, including a plan without a list.
- [ ] `factory/validate all` passes.

## Notes
