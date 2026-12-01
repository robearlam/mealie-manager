# T026 QA Review: Design tokens, fonts and page frame

Run: RUN-2026-12-01-T026-QA-REV2. Base: 5aaafe7. Full re-review.

## Verdict

Pass With Minor Issues

No blocking issue found. Slice 5 (the visual comparison against the design screenshots) could not be run and is NOT verified. See Acceptance Criteria Review.

## Acceptance Criteria Review

I re-ran `factory/validate all`: lint, typecheck and test pass (1052 passed, 34 skipped, 3 deselected).

- AT-014 enabled, nine skip lines removed, nothing else changed: Met. The diff of `tests/acceptance/test_f13_designed_look.py` removes only the nine `@pytest.mark.skip` lines and the then-unused `import pytest`. `acceptance.toml` is updated.
- `/static/tokens.css` is identical to the design tokens: Met. `tokens.css` content matches what I read, and `test_f13_served_tokens_are_the_design_tokens` passes. I could not read `factory/design/tokens.css` directly (a hook blocks it), so I rely on that test.
- `fonts.css` declares five `@font-face` rules with the right families, weights and swap, and every file serves `wOF2`: Met (read `fonts.css`; acceptance test passes).
- No Google font hosts: Met (acceptance test).
- `base.html` links tokens, fonts, app in order; Pico removed, file deleted, 404: Met (`base.html` lines 8-10; `test_f13_pico_css_is_gone`).
- Nav order, test ids, `aria-current` on Plan (`/`, `/plans*`) and Settings (`/settings`, `/settings/*`): Met (`base.html:16-22`; `request is defined` guard kept).
- One `:focus-visible` rule and no fixed colours in `app.css`: Met. `app.css` has one such rule (line 78) and no hex, rgb or hsl values. It has no `prefers-color-scheme` block.
- Sizes and radii from tokens, except structural values: Met as the plan defines it. Radii and spacing use tokens. Font sizes, 40/44/56px heights and the 560/1120/400px widths are literals, as the plan decision allows. See Issue 4.
- Login and setup as a centred card with ids unchanged: Met (browser and integration tests pass; `.auth-card` styles present).
- `<small>`, `role="status"`, `role="alert"`, tables, fieldsets, lists, select and textarea are styled: Met on reading the CSS. Not checked in a browser.
- Fonts ship in the image: Met by config reading only (Dockerfile `COPY src ./src`, hatch package). No wheel or image was built.
- AT-001 to AT-013 unchanged and passing: Met.

Not verified, because the environment gives me no browser (I may run only `factory/validate` and read-only git, which includes no Playwright screenshot):
- Slice 5, the visual pass at 1280px and 390px, light and dark, against `factory/design/screens/*.png`. I read `new-plan.png` and compared it with the CSS. The nav (56px, white surface, brand, 13px/600 links, basil current link with underline), the 1120px column and the field styling all match the mockup's intent. The option tiles (bordered Meals and Leftovers rows) and the "How plans are made" card in the mockup are not delivered. The plan assigns those to T029, so this is not a T026 defect.
- Whether the built pages actually match the screenshots, and whether any element still falls back to a browser default. This remains an open human check. It is the main residual risk of a false pass, and I am not counting it as passed.
- Dark-mode contrast.
- The font sha256 pins. Build could not recompute them either. I did not recompute them.

## Correctness Pass Findings

1. `app.css:369` `.plan-grid td:first-child`: Confirmed. Rows begin with `<th scope="row">` (`plan_grid.html:13`), so no `td` is `:first-child`. The desktop rows lose the left border and rounded left corners, and the `th` has no surface background. Low, non-blocking: purely cosmetic, and the plan assigns the final grid layout to T028. Fix by `th:first-child`/`th[scope=row]` styling, or `td:first-of-type`.
2. `app.css:100` mobile nav overflow: Partly confirmed. By estimate, the brand plus Plan, Settings and Log out need about 340px against 288px available at 320px. At 390px (the plan's phone width) it fits. The brand would wrap or squeeze rather than break the page. Low, non-blocking: edge width, no criterion at 320px. Not seen in a browser.
3. `app.css:459` touch target for `.slot-actions a`: Confirmed. The Swap/Choose links get no 44px minimum on phones. The plan lists "buttons, inputs, selects and nav links" and not these links. Low, non-blocking: small deviation from the design standard's 44px rule, with no acceptance criterion broken. Include in the follow-up.
4. Hard-coded sizes: Rejected as a defect. `tokens.css` defines `--space-*`, `--radius-*` and fonts, with no size variables for the font sizes, heights or widths. The plan decision, recorded in `decisions.md`, allows those literals. It does conflict with the wording of AGENTS.md ("sizes come from tokens"). I recorded it as a spec question, non-blocking, in `decisions.md`.
5. `.warning` styled neutral: Rejected. This is a recorded plan decision, backed by `design.md` and the design standard (saffron is for shared ingredients only). The finding contradicts a deliberate decision, so it is a spec question and not a defect.
6. Missing 700 for Inter: Confirmed in principle, Low, non-blocking. Inter 700 would be synthesised for `strong`/`b`/`dt`/`mark`. No template uses those elements today (grep), so there is no current effect. Headings and buttons use 600.
7. `rendering.py:11` `request` collision: Confirmed as theoretical. `render(request, ..., **context)` with `request=` in the context raises TypeError, but Python would already reject a duplicate `request` keyword at the function signature. So it is not newly introduced. No caller passes one (grep). Rejected as a defect.
8. `aria-current` `startswith("/plans")`: Confirmed, Low, non-blocking. It also matches `/plansfoo`, but no such route exists (all routes are `/plans/...` or `/plans`). It is inconsistent with the `/settings/` handling. Fix with `path == "/plans" or path.startswith("/plans/")`.

## Issues

Blocking: none.

Non-blocking:
- Low: `.plan-grid td:first-child` never matches (finding 1). Cosmetic, T028 owns the grid.
- Low: nav may squeeze at 320px (finding 2). Edge width.
- Low: `.slot-actions a` lacks the 44px phone target (finding 3). Small deviation, no criterion breaks.
- Low: Inter 700 not vendored, so `strong`/`b` would be synthesised (finding 6). Not used today.
- Low: `aria-current` prefix match `/plans` is looser than `/settings/` (finding 8). No such route exists.
- Medium (process): slice 5, the visual comparison, was not performed by Build or QA. A human should view the pages at 1280px and 390px in light and dark before relying on the look. Non-blocking because every functional criterion has a passing test, and the unverified part is visual fidelity that the plan itself says is checked by eye.
- Spec question: AGENTS.md says "sizes come from tokens", but the tokens define none. Resolved in `decisions.md`.

## Test Coverage Review

- Each AT-014 criterion has a test that fails without the change: tokens, fonts, no Google hosts, Pico gone, nav order, `aria-current` both ways and the focus outline.
- `tests/integration/test_web_shell.py` adds link order, `app.css` token-only and one-focus-rule, current page on settings sub-routes, and the auth card (read from the diff stat; the suite passes).
- No test covers the plan-grid cell selectors, the 44px phone targets or mobile nav width, because the project's tests do not assert layout. These would need a browser check.
- The contract diff for earlier acceptance tests shows only the F13 skip removals, with no weakened assertions.
- No `.github/` changes.

## Follow-ups

Candidate task: tidy the T026 frame CSS. Fix `.plan-grid` first-cell selectors (`th[scope=row]`), add `.slot-actions a` to the 44px phone rule, let the nav wrap or shrink at 320px, tighten `aria-current` to `/plans` or `/plans/`, and consider vendoring Inter 700. Also run the manual visual pass (slice 5) with screenshots in `factory/work/T026/screens/`.
