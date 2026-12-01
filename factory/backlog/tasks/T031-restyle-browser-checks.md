# T031 — Restyle browser checks
Epic: E8
Milestone: M3
Depends on: T029, T030
Size: S
Priority: 10
Acceptance tests: None

## Summary

Cover what HTML tests cannot see: keyboard focus, phone and dark layouts, and that nothing still
loads from a CDN, with a short Playwright test, then a final look of every screen against its mockup.

## Scope

In scope:
- `tests/browser/test_restyle.py` (`@pytest.mark.browser`, `live_server`, `data-testid` selectors,
  waits on elements, no `time.sleep` or `networkidle`):
  - Tab to a button and a link and check the computed outline is 2px solid on each.
  - At 375px width the plan page has no horizontal scroll and the day cards stack.
  - With `prefers-color-scheme: dark` emulated, the page background differs from light mode.
  - No request goes to a host other than the live server while loading the plan and settings
    pages (fonts included).
- A final comparison of each screen with `factory/design/screens/*.png` at desktop and phone
  width. Fix small differences found; list any larger ones in the task's Notes when done.

Out of scope: new screens, behaviour changes and screenshot-diff tooling.

## Acceptance Criteria

- [ ] The new browser test passes headless under `factory/validate test`, in under 30 s.
- [ ] No `time.sleep` and no `networkidle`; assertions use `data-testid` only.
- [ ] AT-014 to AT-018 and AT-001 to AT-013 all pass; `factory/validate all` passes.

## Notes

The requests check proves the fonts come from the app, which the stylesheet tests only imply.
