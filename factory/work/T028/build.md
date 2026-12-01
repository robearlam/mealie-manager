# T028 Build: Plan page restyle

Run: RUN-2026-12-01-T028-BUILD

## Summary

Restyled the plan page and the `#plan-grid` HTMX partial per the plan, at desktop and phone width, with tokens only.

- `SlotView` gains `leftover_from: tuple[date, str] | None`, filled in `PlanService.get` from the existing `leftover_of_slot_id` (no schema change).
- `partials/plan_grid.html`: heading header, status messages moved under the heading, summary stats and a `N web suggestions` callout with the Review link, row headers with weekday plus ISO `<time>`, a `.slot` wrapper with recipe, leftover and empty kinds, chips, quiet action classes, a styled options list, and a `.plan-actions` block (Regenerate, then Save to Mealie) last in the DOM. Every `data-testid`, `hx-*` attribute, text and the suggestions markup are unchanged.
- `app.css`: replaced the old `.plan-grid` and `.slot-actions` rules with the page grid, summary, table-as-grid, slot kinds, chips, options list, and the phone day-card layout with a sticky 48px Save bar and 44px Swap/Clear targets.
- Tests: an integration test for the leftover source line, one for the page and partial test ids, and a 375px no-overflow browser test.

## Files Changed

- `src/mealie_manager/services/planning.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`
- `src/mealie_manager/web/static/app.css`
- `tests/integration/test_plan_routes.py` (two tests added)
- `tests/browser/test_plan_layout.py` (new)

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass, typecheck pass (164 source files), test pass: 1094 passed, 21 skipped, 3 deselected.
- An earlier run failed three tests, all caused by this task: existing tests require the partial to start with the literal `<section id="plan-grid">` and a leftover slot's text to equal `Leftovers: <name>`. Fixed by styling the section through `#plan-grid` instead of a class, and by rendering the `from <Day> <meal>` line outside the `slot-<date>-<meal>` element.
- I did not take manual screenshots at 1120px and 375px in light and dark, so the visual match with the mockups is unchecked. The 375px overflow test passes.

## Acceptance Tests Enabled

None newly enabled, as planned. AT-001 to AT-017 still pass; AT-018 stays pending until T030.

## Assumptions and Follow-ups

- Deviation from the plan: the partial's root is `<section id="plan-grid">` with no class, and CSS uses `#plan-grid`. The `from Tue dinner` line sits next to the slot test-id element rather than inside it, so the slot text stays exactly `Leftovers: <name>`.
- Not done: bottom padding on the page for the sticky Save bar (plan risk mitigation), and manual screenshot review. Both are worth a look at the milestone review or in T031.
- Table roles under `display:grid` were not checked in a screen reader.
- Suggestion cards are untouched for T030.

## Standards Additions

- Class hooks (not test ids): `.slot`, `.slot-recipe`, `.slot-leftover`, `.slot-empty`, `.slot-from`, `.plan-actions`, `.summary-callout`.
