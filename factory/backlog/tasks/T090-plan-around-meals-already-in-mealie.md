# T090 — Plan around meals already in Mealie
Epic: E36
Milestone: M18
Depends on: T087
Size: L
Priority: 50
Acceptance tests: None

## Summary

With the box ticked, recipes already in Mealie's meal plan on the plan's dates count towards
ingredient reuse and no-repeat, and the plan page names them (PRD 014 N4, ADR-032).

## Scope

In scope:
- The `reuse_existing` checkbox ("Reuse ingredients from meals already in Mealie on these dates"):
  ticked on `GET /` with no `start`, unticked for a POST without it.
- The pure rule for what counts: an entry with a recipe in the library cache, on a plan date, not
  in a slot this plan is filling. Notes do not count. The same recipe twice is two meals.
- `plan_meals(..., counted=...)`: counted recipes seed the name counts and reuse score, never slots
  or points; with `no_repeat_days` above 0 they block a recipe within the window before and after.
- A new revision after `0014`: `plans.reuse_existing` and `plans.counted_meals`. Regenerate reads
  Mealie again.
- The line `Counting N meals already in Mealie: <names>` (`1 meal`), and nothing when none.
- A failed read behaves like a failed history read.

Out of scope: chips, `×N`, "to buy", swap options, placement and the search's ingredient list (all
T091). Never changing or deleting a counted entry.

## Acceptance Criteria

- [ ] Unit tests for the counting rule and for the planner with counted meals, including a
      brute-force comparison and `no_repeat_days=0`.
- [ ] Integration tests for the line, the stored meals, Regenerate, the failed read and the migration.
- [ ] With the box unticked no extra request is made and a seed gives the same plan as before.
- [ ] The browser tap-target test counts the new checkbox, and it is at least 44 px.
- [ ] `factory/validate all` passes.

## Notes

`tests/browser/test_run_flows.py` asserts an exact tap-target count (13); update it for the new box.
AT-083 stays skipped until T091.
