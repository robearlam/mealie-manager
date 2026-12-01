# T026 — Design tokens, fonts and page frame
Epic: E8
Milestone: M3
Depends on: None
Size: M
Priority: 60
Acceptance tests: AT-014

## Summary

Replace Pico.css with the design's own stylesheets and give every page the designed frame: tokens,
self-hosted fonts, the navigation bar, base typography and the keyboard focus outline. Later tasks
style each screen on top of this base.

## Scope

In scope:
- Copy `factory/design/tokens.css` verbatim to `web/static/tokens.css`.
- Vendor the five woff2 files into `web/static/fonts/` with `factory-fetch` at the PRD's exact URLs,
  pinned with `--sha256` (Inter 400 and 600, Bricolage Grotesque 600 and 700, IBM Plex Mono 500).
  Write `web/static/fonts.css` with the `@font-face` rules (`font-display: swap`).
- Rewrite `web/static/app.css`: reset, base typography from `design.md`, buttons (`.btn`,
  `.btn-secondary`, `.btn-quiet`), fields, status messages (`role="status"`, `<small>`), and the
  one `:focus-visible` rule (2px `--basil` outline, 2px offset). Only token variables, no fixed
  colours, sizes or radii. Dark mode comes from the tokens only.
- `base.html`: link `tokens.css`, `fonts.css`, `app.css` in that order, remove the Pico link and
  delete `pico.classless.min.css`. Build the designed nav: "Mealie Manager", Plan, Settings,
  Log out. The current page's link gets `aria-current="page"` (Plan on `/`, Settings on
  `/settings` and its sub-pages). Keep `nav`, `nav-plan`, `nav-settings`, `nav-logout-form` and
  `nav-logout`.
- Style the login and setup pages to the design (centred card, the same fields and messages).
- Unit or integration tests for what the acceptance tests do not cover, for example that the
  nav marks Settings current on `/settings/planning`.

Out of scope: restyling the plan page, new-plan form, settings sections and suggestion cards
(T028 to T030), and the new read-only plan displays (T027).

## Acceptance Criteria

- [ ] AT-014 is enabled (its `skip` markers removed, nothing else changed) and passes.
- [ ] `tokens.css` is byte-identical to `factory/design/tokens.css`; every font `url()` resolves to
      a served woff2; no response mentions `fonts.googleapis.com` or `fonts.gstatic.com`.
- [ ] No page or partial depends on Pico: `<small>`, `role="status"`, tables, fieldsets and lists
      still look intentional (checked by loading every page and the HTMX partials once).
- [ ] AT-001 to AT-013 pass unchanged; `factory/validate all` passes.

## Notes

Existing tests read HTML by `data-testid`, so classes and wrapper elements may change freely, but
no test id, form field, route or HTMX target may change. Keep the Docker image copying `static/`
including `fonts/` (check `Dockerfile` and package data).
