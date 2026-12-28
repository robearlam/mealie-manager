# T087 — Reach the most preference points on plans with leftovers
Epic: E34
Milestone: M18
Depends on: T083
Size: M
Priority: 20
Acceptance tests: None

## Summary

On a large library with leftovers and a preference ticked, the planner gives the plan with the most
preference points instead of running out of search budget below it (PRD 014 C2, ADR-029; T083 QA
issues 1 and 2).

## Scope

In scope:
- Candidates with equal points: the search tries one that does not claim a leftover slot first, or
  ranks by net points (`domain/planner.py`).
- A tighter points bound that allows for the leftover slots future cooks will claim, still
  admissible (`domain/pointsbound.py`), so that reuse can prune.
- A large-library test that asserts the points reached, not only the time and the empty slots.

Out of scope: changing the objective (fewest empties, fewest avoided, most points, most reuse, seed),
plans with no preference, counted meals (T090), placement of suggestions (T089).

## Acceptance Criteria

- [ ] A test with 14 dinners, same-meal leftovers, 2 people and many 2-point recipes serving 2 or 4
      reaches the highest possible points total. It fails on today's code.
- [ ] The brute-force comparison with points still passes, with leftover cases included.
- [ ] With no preference, a seed gives the same plan and node count as before.
- [ ] The 500-recipe performance tests pass, with and without preferences.
- [ ] AT-076, AT-077 and `factory/validate all` pass unedited.

## Notes

Fewer leftovers on preference plans is expected (ADR-029, change intake risks). Record a decision if
the candidate sort key differs from the one ADR-029 gives.
