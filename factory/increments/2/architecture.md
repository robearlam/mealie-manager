# Architecture Review — Increment 2

Date: 2026-12-01

## Summary

The existing architecture holds. The restyle changes presentation only, so layering (ADR-002), routes and the HTMX contract (ADR-008), planning semantics (ADR-006), storage (ADR-004) and testing (ADR-003) are unchanged. There is no schema change, no new dependency and no new route. Two things needed a decision:

1. **Pico.css is removed.** Its element defaults fight the design's tokens and component sizes. The app now owns its CSS: `tokens.css` (a tested copy of `factory/design/tokens.css`), `fonts.css` and `app.css`. The five fonts are vendored into `static/fonts/` with `factory-fetch` at the PRD's exact URLs, pinned with `--sha256`. All existing `data-testid`s, the `#plan-grid` `outerHTML` target and the text the existing tests assert are kept (ISO dates, `Leftovers: <name>`, `slot-note`, the `suggestion-*` elements). The plan stays a `<table>` styled to the design's grid and phone cards. The suggestion queue stays a section of the plan page.
2. **The new read-only figures** (summary counts, shared chips and `×N`, suggestion savings) need a pure `domain/insights.py` that reuses the existing ingredient keys and staples. It does not touch the planner, save or suggestion pipeline, which limits the regression risk to AT-003 to AT-013.

The intake's open points are settled in the ADRs: cooked meals are recipe slots only, staples are excluded everywhere, a `placement == none` suggestion shows no change, and the chip test id uses the normalised ingredient name unchanged.

For the delivering tasks: check every page and HTMX partial visually once Pico is gone, because unstyled leftovers like `<small>` and status messages are the main risk. Add tests for token and font files (served, no Google or gstatic reference, `tokens.css` identical to the design copy), the focus rule and nav `aria-current`.

## ADR Changes

- **New: ADR-009** (visual design system, fonts, Pico.css removal).
- **New: ADR-010** (plan insights: `domain/insights.py` for the summary, chips and suggestion savings).
- **ADR-001:** the Pico.css styling decision in "Front end" is marked Superseded by ADR-009. The rest of ADR-001 still holds.

## Stack Changes

None. No dependency, service or tool changes, so `factory/stack.toml` (validate commands, environment, permissions, self-test) stays as it is. Fonts are static files fetched once with the sanctioned `factory-fetch` and committed. Pico's CSS file is deleted from `web/static/`.

## Standards Changes

- `factory/standards/design-standard.md`: the Styling bullet now describes the design-token approach (ADR-009) instead of Pico. A bullet on plan displays (ADR-010) is added. The `data-testid` vocabulary lists the new ids: `summary-to-buy`, `summary-shared`, `summary-leftovers`, `shared-<ingredient>` and `suggestion-saving`.
- `AGENTS.md`: the stack line, the layout (`domain/insights`) and a convention on tokens, fonts and insights.
- Coding and testing standards: no change.
