# T034 — Settings cards and input retention
Epic: E10
Milestone: M4
Depends on: T033
Size: M
Priority: 30
Acceptance tests: AT-019, AT-020, AT-021

## Summary

A saved Mealie connection and a saved AI provider show as summary cards with a confirmed Remove,
the AI section is one "Add AI provider" form with a picker, and testing a connection or provider
keeps what the user typed, with the key never sent back in the page. (ADR-013; PRD C1, C2, C3.)

## Scope

In scope:
- Design: factory/design/screens/settings.png (`settings.html` for structure). The screen
  matches its mockup's layout, components and states at desktop and phone width, in dark mode too.
  The mockup has no card for these states, so build them from the existing tokens and components
  (`field`, `btn`, `chip`) and keep the section's look consistent with the others.
- Mealie section: when saved, a card with `mealie-card`, `mealie-url`, `mealie-key-mask`
  (`••••` + last 4), `mealie-remove` and a "Test connection" button that tests the saved
  connection (the test route with no body). Remove loads `mealie-remove-prompt`
  ("Remove this Mealie connection?") with `mealie-remove-confirm` and `mealie-remove-cancel`.
  Routes: `GET /settings/mealie` (card), `GET /settings/mealie/remove` (prompt, Cancel returns the
  card), `POST /settings/mealie/delete` (deletes the saved URL and key, returns the empty form).
  Stored plans and suggestions are kept. Not saved: the form (an invalid key keeps the form).
- AI section: with no provider, one form with `provider-picker` (Anthropic, OpenAI, Google Gemini),
  an API key field (`type="password"`), Test and Save, posting to the existing
  `/settings/providers/{provider}` and `/test` routes (the picker sets the target; extra fields are
  ignored). With a provider, a card with `provider-card`, `provider-name`, `provider-key-mask`,
  `provider-model` and `provider-remove`; Remove loads `provider-remove-prompt`
  ("Remove <Provider>?") with `provider-remove-confirm` and `provider-remove-cancel`. Routes
  `GET /settings/providers`, `GET /settings/providers/{provider}/remove`, and the delete route from
  T032. No form to add another provider while one is linked (the service refusal from T032 shows an
  error line if posted anyway).
- HTMX Test responses (Mealie and provider) replace only the status wrapper
  (`hx-target` on the status element, `hx-swap="outerHTML"`), so typed values stay in the browser.
  The key is never rendered. A non-HTMX Test still re-renders the whole page with the key empty.
- Update the integration tests this changes (`tests/integration/test_settings_routes.py` and
  `test_provider_routes.py`: "Saved key" text, the active form).

Out of scope: editing a saved connection or provider in place; a model field; the browser flow
(T039).

## Acceptance Criteria

- [ ] AT-019, AT-020 and AT-021 are enabled (`skip` markers removed, nothing else changed) and pass.
- [ ] The unchanged AT-001 tests and the unchanged AT-009 tests pass.
- [ ] The settings screen matches `factory/design/screens/settings.png` in layout, components and
      states at desktop and phone width.
- [ ] Cancel on both prompts changes nothing (integration test); Remove keeps stored plans.
- [ ] Integration tests for each new route: success, and the unauthenticated redirect.
- [ ] `factory/validate all` passes.

## Notes

Routes and test ids from the design standard are the contract: keep `mealie-status` and
`provider-<name>-status`.
