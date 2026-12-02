# T048 — Remove the approximate notice
Epic: E16
Milestone: M6
Depends on: None
Size: S
Priority: 70
Acceptance tests: AT-037

## Summary

The plan page no longer says "Approximate plan: the search was cut short" (PRD 005 C4, ADR-016).

Design: factory/design/screens/plan-review.png

## Scope

In scope: remove the template text, the message constant and any styling used only by it. Update
the integration tests in `tests/integration/test_plan_routes.py` so they assert the stored
`exhaustive` flag and the absence of the notice.

Out of scope: the planner budget and the `plans.exhaustive` column, which stay.

## Acceptance Criteria

- [ ] AT-037 is enabled and passes.
- [ ] `plans.exhaustive` is still stored, False for a cut-short search.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes
