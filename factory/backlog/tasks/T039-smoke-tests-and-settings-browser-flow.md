# T039 — Smoke tests and settings browser flow
Epic: E12
Milestone: M4
Depends on: T034, T038
Size: M
Priority: 40
Acceptance tests: None

## Summary

Prove what acceptance tests with fakes cannot: the real providers list models and classify, and the
settings cards work in a real browser, including the typed API key surviving a Test.

## Scope

In scope:
- Live smoke tests (`tests/smoke/`, `@pytest.mark.smoke`, run by hand with real keys): per
  provider, one `list_models` call checking every `PREFERRED_MODELS` entry is available, one
  classification request (`classify_recipes` and `classify_ingredients`) returning strict labels,
  and one web search with the chosen model. Update the existing T020 smoke tests for the single
  provider and the app-chosen model.
- Browser test (`tests/browser/`, Playwright): enter a Mealie URL and key, press "Test connection"
  and check "Connected" and that the fields still hold the typed values; Save; the card shows;
  Remove then Cancel keeps the card; Remove then confirm returns the empty form. The same for an AI
  provider (picker, key, Test, Save, Remove).
- Check the card states in the browser at desktop and phone width against
  `factory/design/screens/settings.png`, and that no external request is made.

Out of scope: any behaviour change.

## Acceptance Criteria

- [ ] The browser tests pass in `factory/validate test`; the smoke tests are deselected there and
      collect cleanly.
- [ ] The smoke tests document how to run them, and the expected `PREFERRED_MODELS` check.
- [ ] `factory/validate all` passes.

## Notes

A human runs the smoke tests with real keys before release. A wrong preferred-model name is the
failure the live check exists to catch.
