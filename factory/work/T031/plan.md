# T031 Plan: Restyle browser checks

Run: RUN-2026-12-01-T031-PLAN. Task: `factory/backlog/tasks/T031-restyle-browser-checks.md` (Epic E8, Milestone M3, depends on T029 and T030). Binding: ADR-009, ADR-010, `factory/design/design.md`, the design and testing standards. Mockups: `factory/design/screens/*.png`.

## Goal

Add one short Playwright file, `tests/browser/test_restyle.py`, that proves what HTML tests cannot see: keyboard focus outlines, the phone layout (no horizontal scroll, day cards stacked), dark mode, and that nothing loads from outside the live server (fonts included). Then compare every screen with its mockup at desktop and phone width and fix small differences. List larger ones in the task's Notes. No new screens, no behaviour change, no screenshot-diff tooling.

## Acceptance Criteria

- [ ] `tests/browser/test_restyle.py` exists, every test is `@pytest.mark.browser` (the browser conftest adds it automatically; the file also states it), uses `live_server` and the shared helpers `setup_and_login`, `commit_plan_field` and `tid`.
- [ ] Focus: pressing Tab moves focus to the `nav-logout` button and to the `nav-plan` link (a bounded loop of Tab presses, at most 15, checking `document.activeElement` against the element). On each the computed `outline-style` is `solid` and `outline-width` is `2px`.
- [ ] Phone: at a 375px viewport the plan page shows `plan-grid`, `document.documentElement.scrollWidth <= clientWidth`, and the day cards stack. Two slot cells of different days (`slot-<date>-<meal>`) have bounding boxes with the same left edge (within 1px) and the second's top is at or below the first's bottom.
- [ ] Dark: the computed `background-color` of `body` with `prefers-color-scheme: dark` emulated differs from the value with `light` emulated, on the plan page.
- [ ] Origins: while loading the plan page and the settings page, every request URL the browser makes has the live server's origin (`data:` and `blob:` URLs ignored). After `document.fonts.ready`, at least one `.woff2` request was seen, which proves the fonts come from the app.
- [ ] No `time.sleep`, no `networkidle`, no `wait_for_timeout`. Selectors are `data-testid` only, except the plan-form field ids the shared helpers already use (`#plan-start`, `#plan-days`, `#mealie-base-url`, `#mealie-api-key`).
- [ ] The file runs headless in under 30 s under `factory/validate test`.
- [ ] A final look at all five mockups (`new-plan`, `plan-review`, `plan-review-phone`, `settings`, `web-suggestions`) against the running app at 1280px and 375px, light and dark. Small differences are fixed in `app.css` or templates, using tokens only. Larger ones are listed in the task file's Notes.
- [ ] AT-001 to AT-018 pass unchanged; `factory/validate all` passes.

PRD acceptance tests this task turns on: none. AT-001 to AT-018 are regression guards only. Nothing is un-skipped.

## Design

UI: no new UI. Only the final visual pass can touch existing styles. Fix only what is visibly off against a mockup; keep `data-testid` values, `hx-*` attributes and copy unchanged. HTTP routes, data model and integration contracts: none.

Test structure (all in one file, one shared helper):

- `_make_plan(page, live_server, fake_mealie)`: saves the Mealie connection on `/settings`, then creates a 3-day plan on `/`. It is the same flow as `tests/browser/test_plan_layout.py`, copied into the helper (that file is not edited). It ends on `plan-grid` visible. Recipes: two recipes with servings, so day cards have content.
- `test_keyboard_focus_shows_a_2px_outline_on_button_and_link`: log in, stay on the plan form. `_tab_to(page, testid)` presses Tab until `document.activeElement` matches `[data-testid=...]` (max 15 presses, assert it arrived). Then read `getComputedStyle(el)` outlineStyle and outlineWidth.
- `test_phone_plan_page_stacks_day_cards_without_horizontal_scroll`: viewport 375x800, `_make_plan`, check scroll widths and stacking as above. This overlaps `test_plan_layout.py` for the scroll check by design; the new part is stacking. Keep the scroll assertion because the task asks for it.
- `test_dark_mode_changes_the_page_background`: `page.emulate_media(color_scheme="light")`, read body background; `"dark"`, read again; assert not equal.
- `test_pages_load_only_from_the_live_server`: register `page.on("request", ...)` before navigation, visit `/settings` and then the plan page, wait on `document.fonts.ready` via `page.evaluate("document.fonts.ready.then(() => true)")`, then assert on collected URLs. Use `urllib.parse.urlparse` against `live_server.url` netloc.

## Approach

Plain pytest and Playwright sync API, nothing new to install. Waits are Playwright `expect` on elements and `page.evaluate` on promises, never sleeps. The Tab loop is bounded and asserts arrival, so it fails with a clear message and never hangs. Use `locator.evaluate("el => getComputedStyle(el).outlineWidth")` for outline.

Files:

- new: `tests/browser/test_restyle.py`
- possibly edited by the visual pass: `src/mealie_manager/web/static/app.css`, and templates in `src/mealie_manager/web/templates/` (only for small fixes, markup contract unchanged)
- possibly edited: `factory/backlog/tasks/T031-restyle-browser-checks.md` (Notes only, for larger differences)

`web/static/tokens.css` stays an identical copy of `factory/design/tokens.css`. No `domain/` or `services/` change.

## Slices

1. Write `tests/browser/test_restyle.py` with the shared `_make_plan` and `_tab_to` helpers and the focus test. Run it alone (`uv run pytest tests/browser/test_restyle.py -k focus`).
2. Add the phone-stacking test and the dark-mode test.
3. Add the origins test. If it finds a real external request, fix the source (template or CSS) in the same slice.
4. Visual pass: start the app with seeded data, screenshot each page at 1280px and 375px in light and dark (a throwaway script outside the repo, not committed), and compare with `factory/design/screens/*.png`. Fix small differences with tokens only. Record larger ones in the task Notes.
5. Run `factory/validate all`, check the browser file timing, and confirm no `sleep`, `networkidle` or `wait_for_timeout` in the file.

## Test Plan

| Criterion | Proof |
|---|---|
| 2px solid outline on a button and a link after Tab | `test_keyboard_focus_shows_a_2px_outline_on_button_and_link` |
| No horizontal scroll at 375px, cards stack | `test_phone_plan_page_stacks_day_cards_without_horizontal_scroll` |
| Dark background differs | `test_dark_mode_changes_the_page_background` |
| Nothing leaves the live server, fonts come from the app | `test_pages_load_only_from_the_live_server` |
| No sleeps and no networkidle, under 30 s | review of the file with `Grep`, and the run time reported by pytest (`--durations`) |
| No regression | `factory/validate all` (AT-001 to AT-018, existing browser tests) |

The tests exercise already-built behaviour, so they should pass first time. If one fails, it has found a real restyle defect: fix the defect, not the test. Each test is checked to fail meaningfully, for example by confirming the focus test reads the outline of the focused element rather than an unfocused one.

## Risks

- Focus order: a skip link or extra tab stop may come before `nav-plan`. The bounded loop handles this. If a button is not reachable in 15 presses, the test fails loudly.
- `:focus-visible` is only set when the browser sees keyboard focus. Tabbing with the real keyboard avoids this; do not use `locator.focus()` first.
- Dark mode emulation affects only the media query. If `body` background comes from a variable that does not change, the test fails and the tokens are wrong. That is the point of the test.
- Request collection: the page may make requests before the listener is attached if it is registered late. Register it before the first `goto`.
- Browser test time: each test logs in and builds a plan, which can add several seconds. Keep to four tests, and share no state between them.
- The visual pass is subjective. Limit fixes to clear mismatches (spacing, weight, colour token, alignment). Anything that needs new markup or behaviour goes to Notes.

## Decisions

- Focus is checked on `nav-logout` (button) and `nav-plan` (link) because they exist on every page and have stable test ids, so no plan is needed for that test.
- "Day cards stack" is checked geometrically on two slot cells (same left edge, second below first) because CSS class names must not be asserted.
- The dark-mode check compares `body` background only; per-component dark colours are covered by the visual pass.
- The origin check ignores `data:` and `blob:` URLs, and also asserts at least one `.woff2` request came from the live server, so a passing test cannot mean the fonts never loaded.
- A new file duplicates the short plan-creation flow from `test_plan_layout.py` instead of moving it into `conftest.py`, to keep the change small and leave existing tests untouched.
- Screenshots for the visual pass use a throwaway script outside the repo; no diff tooling is added (out of scope).
