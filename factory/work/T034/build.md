# T034 Build: Settings cards and input retention

Run: RUN-2026-12-01-T034-BUILD

## Summary

Implemented the plan's slices in order.

- A saved Mealie connection and a linked AI provider now show as summary cards. Each card shows the URL or provider name, `••••` plus the last 4 characters, and Remove.
- Remove first shows a prompt ("Remove this Mealie connection?" or "Remove <Provider>?"). The prompt writes nothing until confirmed, and Cancel returns the card.
- With nothing saved, the Mealie form shows. The AI section shows one "Add AI provider" form with a provider picker (no model field).
- An HTMX Test (Mealie or provider) returns only the status wrapper, so typed values stay in the browser and the key is never rendered.
- A bodyless `POST /settings/mealie/test` tests the saved connection.
- T033's `provider-picker` bridge on the panel is replaced by the real `<select>`.

Notes and assumptions:

- The provider display name for Gemini in the registry is `Gemini`, not `Google Gemini`. The picker and card use the registry name, which AT-021 expects (`"Gemini" in provider-name`).
- An unlinked provider's status line is empty in the add form. The old `Not linked` text went away with the per-provider rows, so `PROVIDER_NOT_LINKED` in `messages.py` is now unused. I left it in place.
- Planner heading carry-forward: `factory-verify headings build.md` only listed Summary, Files Changed, Validation Evidence and Acceptance Tests Enabled. Those are the headings used here. There was no heading complaint to resolve.
- Not done: the by-hand Playwright screenshots (form, card and prompt states at 1280 px and 375 px, light and dark) from slice 5. They were not run in this pass, so the layout has not been compared against `settings.png`. This is a follow-up for QA or the milestone review. The CSS uses tokens only, with 44 px touch targets below 640 px.
- No CI, dependency or schema changes.

Standards Additions (test ids and ids introduced, for the design standard):

- Mealie: `mealie-card`, `mealie-url`, `mealie-key-mask`, `mealie-remove`, `mealie-remove-prompt`, `mealie-remove-confirm`, `mealie-remove-cancel`, wrapper `id="mealie-test-result"`.
- Provider: `provider-card`, `provider-name`, `provider-key-mask`, `provider-remove`, `provider-remove-prompt`, `provider-remove-confirm`, `provider-remove-cancel`, `provider-picker` (now the `<select>`), wrapper `id="provider-test-result"`.
- Routes: `GET /settings/mealie`, `GET /settings/mealie/remove`, `POST /settings/mealie/delete`, `GET /settings/providers`, `GET /settings/providers/{provider}/remove`.
- Message: `Mealie connection removed`.
- Removed ids: `mealie-key-masked`, `provider-<name>-key-masked`, `provider-<name>` (per-provider section).

## Files Changed

Source:

- `src/mealie_manager/db/repositories.py`: `SettingsRepository.clear_mealie_connection()`.
- `src/mealie_manager/services/settings.py`: `MealieSettingsService.delete()`.
- `src/mealie_manager/messages.py`: `MEALIE_REMOVED`, `REMOVE_MEALIE_PROMPT`, `REMOVE_PROVIDER_PROMPT`.
- `src/mealie_manager/web/routes/settings.py`:
  - new context flags and a rewritten providers context (card, entry, selected, options);
  - the HTMX Test branches for Mealie and provider;
  - the bodyless Mealie test;
  - the new GET routes and `delete_mealie`.
- `src/mealie_manager/web/templates/partials/`:
  - rewrote `mealie_settings.html` and `ai_providers.html`;
  - added `mealie_status.html`, `provider_status.html`, `provider_card.html`, `provider_add_form.html` and `provider_remove_prompt.html`;
  - deleted `provider_section.html`.
- `src/mealie_manager/web/static/app.css`: `.summary-card`, `.confirm-prompt`, `.add-form` and mobile rules. The dead `.provider*` rules are removed.
- `factory/backlog/acceptance.toml`: AT-019, AT-020 and AT-021 set to `enabled = true`.

Tests:

- `tests/acceptance/test_f18_input_retention.py`, `test_f19_mealie_card.py`, `test_f20_single_provider.py`: skip markers and the then-unused `import pytest` removed. Assertions are untouched.
- `tests/integration/test_settings_cards.py`: new.
- `tests/integration/test_settings_routes.py`, `test_provider_routes.py`, `test_settings_service.py`: updated and extended.
- `tests/browser/test_suggestions.py`: `provider-anthropic-key-masked` changed to `provider-key-mask`.

## Validation Evidence

- `factory/validate all`: PASS (3/3).
  - lint: PASS (ruff check and format, 189 files).
  - typecheck: PASS (mypy strict, 184 source files).
  - test: PASS, 1258 passed, 84 skipped (pending PRD tests for F22 to F27, contract tests without `MEALIE_TEST_URL`), 3 deselected.
- Validate rounds: 3. The first two runs failed on my own test expectations, all fixed:
  - a Mealie-card assertion that also matched the provider's `api_key` input;
  - a picker assertion that also matched other `<option>` elements;
  - two tests that needed the `HX-Request` header for the section-only response.
- `grep -rn "key-masked\|provider_section\|provider-grid\|providers.entries\|provider-head" src tests`: only an unrelated test function name matched.

## Acceptance Tests Enabled

- AT-019: `tests/acceptance/test_f18_input_retention.py`, 5 tests, passing.
- AT-020: `tests/acceptance/test_f19_mealie_card.py`, 5 tests, passing.
- AT-021: `tests/acceptance/test_f20_single_provider.py`, 5 tests, passing.
- `enabled = true` is set for all three in `factory/backlog/acceptance.toml`.
- AT-001, AT-009, AT-022 and the other enabled acceptance tests still pass unedited.
