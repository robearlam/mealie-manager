# T027 — Plan insights: summary bar, shared chips and servings line
Epic: E8
Milestone: M3
Depends on: T026
Size: M
Priority: 50
Acceptance tests: AT-015, AT-016, AT-017

## Summary

Add the pure `domain/insights.py` (ADR-010) and the three read-only plan displays that use it: the
summary bar (to buy, shared, from leftovers), the shared-ingredient chips with `×N`, and the
`serves S · cooking for P` line on every recipe slot.

## Scope

In scope:
- `domain/insights.py` with `plan_insights(slots, staples)` (frozen result: `to_buy`, `shared`,
  `shared_counts`, `leftovers`), `suggestion_saving(slots, staples, suggestion)` and
  `format_saving(delta)`, reusing `ingredient_keys`, `staple_set` and the existing placement
  logic. Pure, no I/O. T030 uses `suggestion_saving` and `format_saving`; write and unit-test them
  here so the module lands whole.
- Cooked meals are recipe slots only; a recipe in two slots counts twice; staples are excluded
  everywhere; the chip test id is `shared-<normalised key>`.
- Wire `plan_insights` into the plan view model so the `plan_grid` partial gets the figures on
  every render (create, reload, swap, clear, regenerate, approve).
- `plan_grid.html`: a summary bar above the grid with `summary-to-buy`, `summary-shared` and
  `summary-leftovers` (each element's text is only its number, the label sits outside it) and a
  `summary-review` link with `href="#suggestions"` shown when the plan has suggestions; give the
  suggestions section `id="suggestions"`. Chips inside each recipe slot (`shared-<key>`, text
  `<key> ×N`, the multiplication sign U+00D7). The servings line inside each recipe slot
  (`serves S · cooking for P` with U+00B7, or `cooking for P` without servings). Keep `slot-note`
  and `Leftovers: <name>` as they are.
- Unit tests for the pure functions (all PRD examples, staples, a recipe twice, leftovers not
  counted, empty plan) and a test that `to_buy` equals the planner's own distinct-ingredient count
  for a generated plan.
- Minimal classes only; the visual design of these elements belongs to T028.

Out of scope: styling to the mockups (T028), suggestion saving on cards (T030), any change to
the planner, save or suggestion pipeline.

## Acceptance Criteria

- [ ] AT-015, AT-016 and AT-017 are enabled (`skip` markers removed, nothing else changed) and pass.
      The suggestion cards already render today, so the Review-link test passes here too.
- [ ] `domain/insights.py` imports nothing from `services`, `web`, `clients` or `db`.
- [ ] The summary and chips are consistent after `clear` and `regenerate` (integration test).
- [ ] AT-001 to AT-013 pass unchanged; `factory/validate all` passes.

## Notes

Check AT-004 and AT-006 after the slot markup grows: they match slot text with `in`, so the new
line must not break them.
