# ADR-009: Visual design system, fonts and Pico.css removal

Date: 2026-12-01

## Status

Accepted (RUN-2026-12-01-PROJECT-ARCHREV)

## Context

Increment 2 restyles every screen to the binding design in `factory/design/` (`design.md`,
`tokens.css`, mockups). ADR-001 chose Pico.css (classless) with a small `app.css` using
`--pico-*` variables. The design has its own token set (`--basil`, `--saffron`, `--beet`,
`--line`, radii, spacing, dark values under `prefers-color-scheme: dark`), its own components
(nav, buttons, fields, option tiles, slots, chips, status messages, summary bar) and a
card-per-day phone layout. The PRD leaves Pico's removal to this review. Fonts must be
self-hosted (the app may run offline) and fetched with `factory-fetch`.

## Decision

**Remove Pico.css.** Delete `web/static/pico.classless.min.css` and its `<link>`. Pico's
element-level defaults (sizes, margins, `--pico-*` colours, full-width buttons, table styling)
fight the design's tokens and component sizes, and overriding them rule by rule would be larger
and more fragile than owning the styles. The design is small enough (five screens) to hand-write.

**Stylesheets.** `base.html` links, in order:
1. `/static/tokens.css`: a verbatim copy of `factory/design/tokens.css` (the design stays the
   source of truth; a test asserts the two files are identical).
2. `/static/fonts.css`: the `@font-face` rules for the five fonts, `font-display: swap`.
3. `/static/app.css`: reset, base typography and all components and layout. It uses only token
   variables, never fixed colours, sizes or radii. Dark mode comes from the tokens; no
   per-component dark rules and no theme switcher.

**Markup.** Semantic HTML stays, but classes are now allowed and expected for components
(`.btn`, `.btn-secondary`, `.btn-quiet`, `.field`, `.chip`, `.slot`, `.summary`, ...). Because Pico
no longer styles bare elements, `app.css` must give every element a style, including `<small>`,
`role="status"` messages, `<table>`, `<fieldset>`, `<dialog>` or lists inside HTMX partials and
the swap options list. Forms and HTMX attributes, routes, field names, `data-testid`s, the
`#plan-grid` target and the `outerHTML` swap contract (ADR-008) do not change. Existing text that
tests assert (ISO dates, `Leftovers: <name>`, `slot-note`, `suggestion-*` elements) stays inside
the new markup; new displays are added around or beside it.

**Plan layout.** The grid stays a `<table class="plan-grid">` with `data-label` cells for
accessibility; CSS (`display: grid` on desktop, stacked day cards below 640 px) provides the
designed layout. Markup may change if needed, provided every test id and HTMX target is kept.

**Fonts.** Five woff2 files are vendored into `src/mealie_manager/web/static/fonts/` with
`factory-fetch` at the exact URLs in the PRD (Inter 5.0.16 weights 400 and 600; Bricolage
Grotesque 5.2.8 weights 600 and 700; IBM Plex Mono 5.0.8 weight 500), pinned with `--sha256`.
They are served by the existing `/static` mount (public, ADR-008). No response may reference
`fonts.googleapis.com` or `fonts.gstatic.com`. A test checks every `url()` in `fonts.css` resolves
to a served file with a font content type.

**Focus.** `app.css` defines one rule giving every interactive element a 2px `--basil` outline
with a 2px offset on `:focus-visible`.

**Suggestions.** The review queue stays the `suggestions` section of the plan page, styled as
cards. The summary bar's "Review" link is an in-page anchor to it.

## Consequences

- One look, fully owned and with no third-party CSS. Future components must be added to
  `app.css` from tokens; the design standard is updated to say so.
- Any element the design doesn't cover now has browser-default styling until styled. The delivering
  task must check every page and partial (including error and HTMX-swapped states) visually.
- Fonts add about five files to the repo and image; no build step or network access at runtime.
- No dependency, migration or `stack.toml` change.
- Visual fidelity is asserted partly by tests (tokens, fonts, focus rule, nav `aria-current`) and
  partly by comparing screenshots with `factory/design/screens/*.png` at desktop and phone width.

## Alternatives Considered

- **Keep Pico and override with tokens:** every Pico rule (heading scale, spacing, button width,
  table and form styling) would need to be countered, and the `--pico-*` variables mapped to
  tokens. More code than writing the components, with a second source of truth.
- **Tailwind or another framework:** needs a build step or classes everywhere (rejected in ADR-001).
- **Load fonts from Google Fonts or a CDN:** breaks offline installs and leaks requests; the
  design forbids it.
- **Link `factory/design/tokens.css` directly:** it lies outside the package and the Docker image.
  A tested copy keeps it served.
