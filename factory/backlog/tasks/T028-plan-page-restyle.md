# T028 — Plan page restyle
Epic: E8
Milestone: M3
Depends on: T027
Size: M
Priority: 40
Acceptance tests: None

## Summary

Style the plan page and its HTMX partial to the mockups: the summary bar, the day-by-meal grid,
recipe, leftover and empty slots, chips, the swap options list, status messages and the
save and regenerate actions, at desktop and phone width.

## Scope

In scope:
- Design: factory/design/screens/plan-review.png (desktop, with `plan-review.html` for the exact
  structure) and factory/design/screens/plan-review-phone.png (phone).
- `plan_grid.html` and `app.css`: the summary bar, the grid (`display: grid` on desktop, stacked
  day cards below 640px, using the `data-label` cells), recipe slot (name, servings line in the
  data font, chips), leftover slot (uppercase "Leftovers" tag by CSS only, the literal
  `Leftovers: <name>` text kept inside the slot, plus a `from <Day> <meal>` line), empty slot,
  `save-result` states, slot actions, the options list, `ai-disabled-notice`, `discovery-status`,
  `plan-approximate`, `save-warning`, `save-status`, `edit-status`.
- ISO dates stay in `plan-heading` and the row headers (data font allowed); a `Tue 01 Dec`
  form may be added as extra text, for example on phone card headers.
- The plan heading, the Save to Mealie and Regenerate buttons to the design.
- Check the page in the browser at desktop and phone width and in dark mode against the mockups.

Out of scope: the suggestion cards (T030), the new-plan form and settings (T029).

## Acceptance Criteria

- [ ] The plan page matches `plan-review.png` at desktop width and `plan-review-phone.png` at
      phone width in layout, components and states; dark mode follows the tokens.
- [ ] No horizontal scroll at 375px width.
- [ ] Every `data-testid`, the `#plan-grid` target and the `outerHTML` swaps are unchanged; the
      HTMX options list, edit status and save results look designed after each swap.
- [ ] AT-001 to AT-018 outcomes unchanged (AT-014 to AT-017 pass, AT-018 stays pending until
      T030); `factory/validate all` passes.

## Notes

Remember the existing browser tests (`tests/browser/`) drive the plan page: run them, since
control markup (buttons, links) may move.
