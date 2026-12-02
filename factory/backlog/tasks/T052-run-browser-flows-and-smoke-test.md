# T052 — Browser flows and live smoke test
Epic: E18
Milestone: M6
Depends on: T045, T049, T051
Size: M
Priority: 30
Acceptance tests: None

## Summary

Prove the overlay and button row in a real browser, and give the human a live test that a Make
plan run adds a web suggestion (PRD 005 Environment, ADR-017).

Design: factory/design/screens/new-plan.png

## Scope

In scope:
- Browser tests at 1280 px and 375 px: Make plan shows the overlay (a step held with a
  `threading.Event`, no sleeps) and opens the plan; a Mealie failure then **Back to the form**
  keeps the entered values; Regenerate through the overlay; Check key and Save are side by side
  with Save disabled until a check. No horizontal overflow, same-origin requests only. Fix layout
  bugs in `app.css`; report other bugs.
- The smoke test of ADR-017: `MEALIE_SMOKE_URL`, `MEALIE_SMOKE_API_KEY` and a provider key,
  temporary database, empty allow list, at least one web suggestion; skips when unset.

Out of scope: running the smoke test, and CI changes.

## Acceptance Criteria

- [ ] The browser flows pass in `factory/validate test` at both widths.
- [ ] The smoke test collects without real keys and skips without them.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes
