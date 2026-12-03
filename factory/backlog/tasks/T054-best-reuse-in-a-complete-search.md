# T054 — Best reuse in a complete search
Epic: E19
Milestone: M7
Depends on: None
Size: M
Priority: 100
Acceptance tests: AT-042

## Summary

A search the planner records as complete returns the highest reuse score the library allows
(PRD 006 C2, ADR-019).

## Scope

In scope: the upper bound. A name has one weight per planning call (the library maximum), and a
recipe's total used by the bound is the sum of those library-wide weights.

Out of scope: how reuse is weighted, staples, the search space, node and time budgets.

## Acceptance Criteria

- [ ] AT-042 is enabled and passes.
- [ ] A unit test on 3,000 seeded random small libraries (labels merging raw names; leftovers and
      avoided recipes included where "complete" covers them) shows every complete plan matches a
      brute-force best over the same search space.
- [ ] The 500-recipe performance test passes; existing seeded tests are not weakened.
- [ ] `factory/validate all` passes.

## Notes
