# T044 — Model picker browser flow and smoke tests
Epic: E15
Milestone: M5
Depends on: T041, T042
Size: S
Priority: 30
Acceptance tests: None

## Summary

Prove in a real browser that the Check key, choose, Save and Change model flow works at desktop and
phone width, and update the live provider smoke tests to confirm the recommended model per provider
supports web search. (ADR-014; PRD Environment.)

Design: factory/design/screens/settings.png

## Scope

In scope:
- A browser test in `tests/browser/test_settings_cards.py` (or a new file beside it): Check key
  shows the dropdown with the recommended model selected, Save is disabled until then, choosing a
  model and saving shows the card, Change model then Cancel changes nothing, Change model then Save
  changes the model. Run at 1280 px and 375 px: visible, no horizontal overflow, 44 px targets,
  same-origin requests only. Fix a layout bug in `app.css` if one shows. Report any other bug.
- Update `tests/smoke/test_llm_providers.py` so each provider test lists the key's models, applies
  `domain/modelchoice.py` and checks that the recommended model completes a web-search request and a
  classification request. The env-var skip stays. Written here and run by a human with real keys.

Out of scope: running the smoke tests, and any behaviour change.

## Acceptance Criteria

- [ ] The browser flow passes in `factory/validate test` at both widths.
- [ ] The smoke tests import and collect without real keys, and skip without them.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes

If the recommended model of a provider fails the smoke test, report it for a decision; do not add a
model name to the code.
