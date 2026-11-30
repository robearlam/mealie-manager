# T025 — Planner cut-off surfacing
Epic: E3
Milestone: M2
Depends on: T010
Size: S
Priority: 25
Acceptance tests: None

## Summary

Tell the user when the planner stopped searching early, and close the planner test gaps T005 and T007
noted. Suggestions make the plan's ingredient set matter more, so an approximate plan should be
visible.

## Scope

In scope:
- When the planner's `exhaustive` flag is false, the plan page shows a status message
  "Approximate plan: the search was cut short" with `data-testid="plan-approximate"`; it is absent
  otherwise. Persist the flag on the plan (new Alembic revision) so a reload shows it.
- Normalise staples inside `plan_meals` instead of at each caller; callers keep working.
- Tests: a unit test where empty slots and distinct-ingredient count pull in different directions;
  tighten `test_empties_do_not_count_leftover_slots` (exact kinds for a fixed seed, no `or`);
  move the `staple_set` tests to `test_ingredients.py`.
- The 500-recipe performance test must still pass in under 10 s.

Out of scope: making the search faster per node (dropped, see the M1 retrospective).

## Acceptance Criteria

- [ ] A plan produced with a tiny search budget shows `plan-approximate`; a normal plan does not.
- [ ] `plan_meals` gives the same plan whether staples arrive raw or normalised.
- [ ] AT-003, AT-004 and AT-008 pass unchanged; `factory/validate all` passes.

## Notes

The wording is new, not from the PRD; keep it in `messages.py` with the other constants.
