# T030 — Suggestion cards and ingredients saved
Epic: E8
Milestone: M3
Depends on: T027, T028
Size: M
Priority: 20
Acceptance tests: AT-018

## Summary

Style the suggestion review queue as the cards in the mockup and show on each card how many fewer
(or more) ingredients the plan needs if it were used in its slot.

## Scope

In scope:
- Design: factory/design/screens/web-suggestions.png (`web-suggestions.html` for structure). The
  queue stays the `suggestions` section of the plan page.
- Wire `suggestion_saving` and `format_saving` (from T027) into the suggestion view so each card
  shows `data-testid="suggestion-saving"` with `+N ingredient(s) to buy`, `−N ingredient(s) to
  buy` (U+2212) or `no change to the shopping list`. A `placement == none` suggestion shows no
  change. Figures refresh with every `#plan-grid` re-render (approve, deny, find more).
- Card layout: title link, site, URL, servings, saving line, the ingredients inside the single
  `suggestion-ingredients` element (shared ones as chips, the rest as plain pills, all names
  present), `data-status` states (pending, approved, auto-imported, denied), Approve and Deny
  buttons, "extra option" tag, Find more and `suggestion-status`.
- Keep `suggestion-url`, `suggestion-servings`, `suggestion-state`, `data-placement` and
  `data-placement-kind` exactly as they are.
- Check the cards at desktop and phone width and in dark mode against the mockup.

Out of scope: a separate suggestions page or route; any change to discovery, placement, approval
or import.

## Acceptance Criteria

- [ ] AT-018 is enabled (`skip` markers removed, nothing else changed) and passes.
- [ ] The cards match `web-suggestions.png` at desktop and phone width in layout, components and
      states; dark mode follows the tokens.
- [ ] AT-010, AT-011, AT-012, AT-013 and the approve and deny browser test pass unchanged.
- [ ] `factory/validate all` passes.

## Notes

The saving is always measured against the current plan, so after an approval that fills a slot the
remaining cards recompute; that is expected.
