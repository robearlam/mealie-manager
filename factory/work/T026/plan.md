# T026 Plan: Design tokens, fonts and page frame

Run: RUN-2026-12-01-T026-PLAN. Task: `factory/backlog/tasks/T026-design-tokens-fonts-and-page-frame.md` (Epic E8, Milestone M3, no dependencies). Binding: ADR-009 (visual design system), `factory/design/design.md`, the design standard.

## Goal

Replace Pico.css with the design's own stylesheets and give every page the designed frame. That means design tokens, five self-hosted woff2 fonts, the navigation bar with `aria-current="page"`, base typography, buttons, fields, status messages and the one keyboard focus outline. The login and setup pages become a centred card. Pages and partials that later tasks restyle (T027 to T030) must look intentional on the new base, not broken. No route, form field, `data-testid` or HTMX target changes.

## Acceptance Criteria

- [ ] AT-014 is enabled: the nine `@pytest.mark.skip(reason="pending: F13 ...")` lines in `tests/acceptance/test_f13_designed_look.py` are deleted and nothing else in that file changes. All nine tests pass.
- [ ] `GET /static/tokens.css` returns text equal to `factory/design/tokens.css`, byte for byte (the file is a verbatim copy).
- [ ] `/static/fonts.css` declares exactly five `@font-face` rules with `font-display: swap`: Inter 400 and 600, Bricolage Grotesque 600 and 700, IBM Plex Mono 500. Each `url()` is `/static/fonts/<file>.woff2` (relative `fonts/<file>.woff2` is accepted by the test), and each resolves with status 200 and a body starting `wOF2`.
- [ ] No response (setup page, plan page, settings page, any stylesheet) contains `fonts.googleapis.com` or `fonts.gstatic.com`.
- [ ] `base.html` links `/static/tokens.css`, `/static/fonts.css`, `/static/app.css` in that order. It has no Pico link, and `/static/pico.classless.min.css` returns 404 (the file is deleted). The word "pico" appears nowhere in a rendered page.
- [ ] The nav reads "Mealie Manager", Plan, Settings, Log out in that order, keeping `nav`, `nav-plan`, `nav-settings`, `nav-logout-form` and `nav-logout`. The current page's link has `aria-current="page"` and the other link has no `aria-current`. Plan is current on `/` and `/plans/...`. Settings is current on `/settings` and every `/settings/...` path, including the POST re-renders such as `/settings/planning`.
- [ ] `app.css` contains exactly one `:focus-visible` rule, `outline: 2px solid var(--basil); outline-offset: 2px`, and no fixed colours (`#hex`, `rgb(`, `hsl(`, named colours except `transparent` and `currentColor`), no `--pico-*` references, no `@media (prefers-color-scheme)` blocks. Sizes and radii come from token variables, except structural values the tokens do not cover (nav height 56px, 44px touch targets, 1px borders, 2px outline, 560px form width, 1120px content width, the 640px breakpoint). See Decisions.
- [ ] The login and setup pages render as a centred card with the same fields, labels, button text, error messages and test ids as before. `login-error`, `error-password` and `error-password_confirm` are unchanged.
- [ ] `<small>`, `role="status"`, `role="alert"`, tables, fieldsets, lists, `<select>` and `<textarea>` on every page and HTMX partial have intentional styling (checked by loading each page and partial once, at desktop and phone width).
- [ ] `src/mealie_manager/web/static/` is still copied whole into the image, including `fonts/` (Dockerfile `COPY src ./src`; no change needed, confirmed by a packaging check).
- [ ] AT-001 to AT-013 pass unchanged; `factory/validate all` passes.

PRD acceptance tests turned on: AT-014 (`tests/acceptance/test_f13_designed_look.py`, nine tests).

## Design

### UI

Mockups for structure and exact sizes: `factory/design/screens/new-plan.html` (nav, buttons, fields, option tiles) and `settings.html` (status messages). No mockup exists for login or setup, so they follow the component spec in `design.md`.

Page frame (`base.html`):
- `<head>`: viewport, title, `color-scheme`, then the three stylesheets in order, the `htmx-config` meta and `htmx.min.js` (kept as they are).
- `body > header > nav[data-testid=nav][aria-label="Main"]`: the brand (`<span class="brand">Mealie Manager</span>`), a `<ul>` with Plan and Settings links (`data-testid` as today) and the logout form. The logout button is `<button type="submit" class="btn btn-quiet" data-testid="nav-logout">Log out</button>` in the form `data-testid="nav-logout-form"`.
- Current page: `{% set path = request.url.path if request is defined else "" %}`. Plan link gets `aria-current="page"` when `path == "/"` or `path.startswith("/plans")`. Settings link gets it when `path == "/settings"` or `path.startswith("/settings/")`. The `request is defined` guard keeps `test_base_template_has_nav`, which renders `base.html` with no context, working.
- `body > main` is the content column.

Nav and layout (from `design.md`): nav 56px high on `--surface` with a `--line` bottom border, brand in `--font-display` 18px/700, links 13px/600 Inter in `--ink`, the current link `--basil` with a 2px inset underline. `body > header` and `body > main` are centred with max width 1120px and side padding `--space-8` on desktop and `--space-4` below 640px. The nav's inner content aligns to the same 1120px column, with the header background full width.

Base typography: body is `--font-sans` 15px/1.5 in `--ink` on `--ground`. `h1` is `--font-display` 32px/38px 700 with -0.01em letter-spacing, `h2` 18px/24px 650 (a value from the mockup, use 600 so a loaded face applies), `h3` 15px/600. Data style (`.data`, `time`, `code`) is `--font-mono` 500.

Components in `app.css`:
- Button: bare `button` and `.btn` are primary (`--basil` fill, `--on-basil` text, 40px high, 44px on phones, `--radius-sm`, 13px/600 Inter, `cursor: pointer`, hover `--basil-deep`, disabled at 0.5 opacity). `.btn-secondary` is `--surface` with a 1px `--line` border and `--ink` text. `.btn-quiet` is transparent with `--basil` text. Bare buttons are styled primary because T028 to T030 have not yet added classes to the existing forms.
- Field: `label` 13px/600; text, number, date, password, `select` and `textarea` controls 40px high (textarea auto), 1px `--line` border, `--radius-sm`, `--surface` background, `--ink` text, full width up to 560px. Hint text is `<small>` in `--ink-muted` 13px. An error is `[role="alert"]` in `--danger` 13px. A `.field` wrapper class is defined (label, control, hint or error stacked with `--space-1` gaps) for the login and setup pages.
- Disabled controls: 0.5 opacity, `not-allowed` cursor.
- Checkbox and radio: `accent-color: var(--basil)`; `fieldset` is a 1px `--line` border box, `--radius-md`, `--space-4` padding, `legend` 13px/600; `fieldset label` stays `display: block` (one option per line). Option tiles are T029's work.
- Status messages: `[role="status"]` is a block with `--space-2 --space-3` padding, `--radius-sm`, `--ink` on `--surface-sunk` (info). `[role="status"][data-status="success"]` and `.success` use `--success` on `--success-tint`. `[role="alert"]` is `--danger` text; when it is a block message it gets `--danger-tint` background. Empty status elements (`:empty`) are hidden so the layout has no blank bars. `.warning` uses the plain info look (`--surface-sunk`, `--ink`) because saffron is reserved for shared ingredients.
- Links: `--basil`, underline on hover.
- Tables: the plan grid keeps its table markup. `.plan-grid` gets `border-collapse: separate; border-spacing: 0 var(--space-3)`, cells with `--surface` background and `--line` borders, `th` 13px/600 `--ink-muted`. The phone rule (stacked cards below 640px) is kept and converted to tokens. Final grid layout belongs to T028.
- Lists in partials (`.suggestions li`, `site_settings` list, swap options `ul`): no bullets in `.suggestions` and `.slot-actions` lists keep the disc; other lists get `padding-left: var(--space-4)`.
- `.slot-actions`, `.save-result` (`--success`; `[data-status="failed"]` `--danger`) are kept, rewritten in tokens.
- Login and setup: `main` holds `.auth-card`, a centred column of max width 400px, `--surface` with a 1px `--line` border, `--radius-md`, `--space-6` padding, with the `h1` and the form inside, and the submit button full width. These pages override `block nav` with nothing, so no nav shows, as today.
- One focus rule: `:focus-visible { outline: 2px solid var(--basil); outline-offset: 2px; }`, and nowhere else sets `outline`. Controls may add `outline: none` only on `:focus:not(:focus-visible)`; the build avoids this entirely.
- Touch targets: `@media (max-width: 639px)` raises buttons, inputs, selects and nav links to a 44px minimum height.
- Dark mode: nothing in `app.css`; the token variables switch.

Fonts (`fonts.css`): five `@font-face` rules with `font-family` "Inter" (400, 600), "Bricolage Grotesque" (600, 700), "IBM Plex Mono" (500), `font-style: normal`, `font-display: swap`, `src: url("/static/fonts/<file>.woff2") format("woff2")`. Absolute `/static/...` paths work because the app mounts `/static` at the root.

### HTTP routes

No new routes, no changed paths or form fields. `/static/tokens.css`, `/static/fonts.css` and `/static/fonts/*.woff2` come from the existing public `/static` mount. `/static/pico.classless.min.css` becomes a 404.

`web/rendering.py::render` adds `request` to the template context (`html = ...render(request=request, **context)`) so `base.html` can read the path. Existing contexts do not use a `request` key (checked: no route passes one).

### Data model

None. No migration.

### Integration contracts

None. The font URLs are used only at vendoring time through `factory-fetch`; the app never fetches them at runtime.

## Approach

The simplest change that satisfies ADR-009: add three static files, rewrite one, adjust one template and one render helper. Pages keep their markup except where a class or a wrapper helps the frame.

Files affected:
- New: `src/mealie_manager/web/static/tokens.css` (verbatim copy of `factory/design/tokens.css`), `src/mealie_manager/web/static/fonts.css`, `src/mealie_manager/web/static/fonts/*.woff2` (five files).
- Rewritten: `src/mealie_manager/web/static/app.css`.
- Edited: `src/mealie_manager/web/templates/base.html`, `templates/pages/login.html`, `templates/pages/setup.html` (card wrapper, `.field` classes), `src/mealie_manager/web/rendering.py` (pass `request`).
- Deleted: `src/mealie_manager/web/static/pico.classless.min.css`.
- Tests: `tests/acceptance/test_f13_designed_look.py` (remove skip markers only), `tests/integration/test_web_shell.py` (replace the Pico test, add new ones).
- Unchanged: `Dockerfile` (`COPY src ./src` already ships `static/fonts/`); hatch packages `src/mealie_manager` ship non-Python files under it. The build checks this with a wheel-content listing (see Test Plan).

How the tokens file is copied: Build reads `factory/design/tokens.css` and writes the identical content with the Write tool. The acceptance test compares them, which catches drift. Build must preserve the trailing newline.

How fonts are vendored: Build runs `factory-fetch` once per file with the PRD's URLs and a `--sha256` pin, writing into `src/mealie_manager/web/static/fonts/`. The URLs, from `factory/prds/002-mealie-restyle.md`:
- `https://cdn.jsdelivr.net/npm/@fontsource/inter@5.0.16/files/inter-latin-400-normal.woff2` and `…inter-latin-600-normal.woff2`
- `https://cdn.jsdelivr.net/npm/@fontsource/bricolage-grotesque@5.2.8/files/bricolage-grotesque-latin-600-normal.woff2` and `…-700-normal.woff2`
- `https://cdn.jsdelivr.net/npm/@fontsource/ibm-plex-mono@5.0.8/files/ibm-plex-mono-latin-500-normal.woff2`

The sha256 values are not known at planning time. `factory-fetch` is run without `--sha256` first to learn the digest from its output, then each fetch is repeated with `--sha256` so the pin is verified. If `factory-fetch` offers a different way to record the hash, use it. If a fetch fails, stop and report the failing URL rather than substituting another source.

## Slices

1. **Tokens and fonts.** Copy `tokens.css`. Fetch the five woff2 files with pinned hashes. Write `fonts.css`. Confirm the files start with `wOF2`.
2. **Page frame.** Rewrite `app.css` (reset, typography, nav, buttons, fields, status, focus, tables and lists, phone rules, auth card). Edit `base.html` for the links and nav. Pass `request` in `render`. Delete the Pico file.
3. **Auth pages.** Edit `login.html` and `setup.html` for the card and `.field` markup with the same ids, names, messages and test ids.
4. **Tests.** Remove the nine skip markers. Replace `test_pico_is_vendored_served_and_linked_before_app_css` with the new integration tests. Run the focused tests, then `factory/validate all`.
5. **Visual pass.** Load every page and HTMX partial once (setup, login, `/`, a plan page with leftovers, empty slots, suggestions and a swap-options list, `/settings` and each settings partial including error states) at 1280px and 390px, light and dark, and compare with `factory/design/screens/*.png` for the frame, buttons and fields. Fix anything that falls back to a browser default.

## Test Plan

| Criterion | Test |
|---|---|
| AT-014 tokens, dark values | `test_f13_stylesheet_defines_the_design_tokens_with_dark_values` (acceptance) |
| tokens identical to design | `test_f13_served_tokens_are_the_design_tokens` |
| fonts declared, served, woff2 | `test_f13_fonts_are_served_by_the_app` |
| no Google font hosts | `test_f13_no_response_references_google_fonts` |
| Pico gone | `test_f13_pico_css_is_gone` |
| nav order and test ids | `test_f13_nav_shows_brand_plan_settings_and_log_out_in_order` |
| current page on `/settings` and `/` | `test_f13_settings_link_is_the_current_page_on_settings`, `test_f13_plan_link_is_the_current_page_on_the_plan_form` |
| focus outline | `test_f13_keyboard_focus_gets_a_two_pixel_outline` |
| stylesheet order, no CDN | new `tests/integration/test_web_shell.py::test_base_links_tokens_fonts_then_app_css` (index order; no `https://` in stylesheet link lines) |
| Settings current on sub-pages | new integration test: POST `/settings/planning` with valid data and with invalid data (422); both re-renders mark `nav-settings` current. Also GET `/plans/<id>` marks Plan current |
| nav still renders without a request | existing `test_base_template_has_nav` (unchanged, must pass) |
| every font `url()` resolves | covered by the acceptance font test; new integration test also fetches each `url()` in `fonts.css` and checks a font content type (ADR-009) |
| `app.css` token-only, one focus rule | new unit-level test reading `web/static/app.css`: no `#hex`, `rgb(`, `hsl(`, `--pico` or `prefers-color-scheme`; exactly one `:focus-visible` rule |
| auth pages unchanged in behaviour | existing `tests/integration/test_auth_routes.py`, `tests/browser/test_setup_and_login.py`, and AT-001 to AT-013; new integration test that the login and setup pages contain `.auth-card` markup and still carry `login-error` and `error-password` ids on failure |
| image ships fonts | the build lists package files with a wheel build or checks `Dockerfile` copies `src`; no automated test beyond existing packaging, recorded in build notes |
| visual checks | manual pass in slice 5, recorded in the build notes with the viewport and mode |

Existing tests that name Pico (`test_pico_is_vendored_served_and_linked_before_app_css`) contradict ADR-009 and are replaced, not weakened; the replacement asserts the opposite. `tests/acceptance/test_f13_designed_look.py` itself changes only by deleting the skip lines.

## Risks

- **Font hashes unknown until fetched.** Mitigation: fetch once to learn, then re-fetch pinned; stop on any failure.
- **Browser defaults reappear** wherever Pico used to style an element no CSS covers (`<small>`, `<select>`, `<textarea>`, nested lists, `<mark>`). Mitigation: the slice 5 pass over every page and partial, including 422 and HTMX-swapped states.
- **Bare `<button>` is primary-styled**, so unclassed buttons in plan and settings partials look like primary actions (Swap and Clear included, they are in `.slot-actions` and get compact quiet-like styles there). T028 to T030 re-class them.
- **`request` in the template context** could shadow a route's own context key. Mitigation: grep shows none; keep the key name `request`, which Starlette templates also use.
- **Test using `app.state.templates.get_template("base.html").render()`** has no `request`. Mitigation: the `is defined` guard.
- **Visual drift from the mockup** is checked by eye, not by a pixel test; the PNGs are the reference.
- **Dark mode contrast** of `.btn` text relies on `--on-basil` from the tokens; check once in dark mode.

## Decisions

- Plan link is current on `/` and every `/plans/...` path, Settings on `/settings` and `/settings/...` — the task fixes only `/` and `/settings*`; the plan page belongs to Plan.
- `render()` passes `request` to every template, and `base.html` derives the current page from `request.url.path` — one place, no per-route `current` argument, and every sub-page and re-render is covered.
- Bare `<button>` elements are styled as primary buttons as well as `.btn` — existing forms have no classes until T028 to T030, and unstyled browser buttons would look broken.
- `.warning` and plain info status use `--surface-sunk` and `--ink`, not saffron — `--saffron` only marks shared ingredients (design.md).
- The "no fixed sizes" rule applies to colours, radii and spacing; structural dimensions the tokens lack (nav 56px, 44px touch targets, 560px and 1120px widths, 640px breakpoint, 1px and 2px lines, font sizes) are literals — the tokens define no size variables for them and design.md gives these exact numbers.
- Headings use weight 600 or 700 only — only those Bricolage weights are vendored, so the mockup's 650 would be synthesised.
- The auth card is max 400px wide — design.md gives only forms max 560px and no auth mockup; a narrower card suits a two-field form.
- Fonts use absolute `/static/fonts/...` URLs in `fonts.css` — the app mounts `/static` at the root and the acceptance test accepts either form.
- Digests for the font pins are learned from a first `factory-fetch` run — the PRD gives URLs but not hashes, and the versions are exact so the content is stable.
- The existing Pico integration test is replaced rather than kept — ADR-009 supersedes ADR-001's Pico choice, and the task requires deleting the file.
