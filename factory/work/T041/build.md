# Build Record — T041: Change model on the provider card

Task: T041
Run: RUN-2026-12-02-T041-BUILD
Date: 2026-12-02

## Summary

A linked provider's card now has working Change model / Choose model. `GET
/settings/providers/{p}/model` re-fetches the key's list with the stored key and opens the shared
Model dropdown on the card (stored model selected when still listed, otherwise the default pick),
with Save and Cancel; it writes nothing. `POST /settings/providers/{p}/model` revalidates against a
fresh list and updates `chosen_model` only (the encrypted key blob is untouched, verified
byte-identical in a test). An unlisted or empty model is a 422 with `error-model` and the dropdown
still open. A rejected, unreadable or empty-list stored key leaves the card unchanged with the
error in `provider-<name>-status` ("Anthropic rejected the API key"). Cancel is the existing
`GET /settings/providers`. The dropdown markup is one shared partial used by Check key and the
card. The carry-forward about `factory-verify` on the plan: the build.md template headings
(Summary, Files Changed, Validation Evidence, Acceptance Tests Enabled) verified fine; nothing
looked off in the plan.

## Files Changed

Source:
- `src/mealie_manager/db/repositories.py`: `LlmProviderRepository.set_model` (updates the existing row only).
- `src/mealie_manager/services/providers.py`: `choices_for_stored`, `change_model`.
- `src/mealie_manager/web/routes/settings.py`: `open_model_picker` (GET) and `save_model` (POST); POST outcomes go through the existing `_provider_response`.
- `src/mealie_manager/web/templates/partials/provider_model_field.html` (new): shared label, select, `error-model`.
- `src/mealie_manager/web/templates/partials/provider_status.html`: includes the shared field.
- `src/mealie_manager/web/templates/partials/provider_card.html`: editing state (form with Save and Cancel, no Remove) when `entry.options` is present; `hx-get` on Change model / Choose model.

Tests:
- `tests/acceptance/test_f30_change_model.py`: seven skip markers removed (and the then-unused `import pytest`).
- `tests/integration/test_provider_service.py`: 9 tests for `choices_for_stored` and `change_model`.
- `tests/integration/test_provider_routes.py`: 8 tests (guest redirect, 404, key never shown, HTMX section only, unlinked, save, 422, rejected key, Choose model card).
- `factory/backlog/acceptance.toml`: AT-031 `enabled = true`.

## Validation Evidence

- `factory/validate all`: PASS (3/3), first round.
  - lint PASS (ruff check, 208 files formatted)
  - typecheck PASS (mypy strict, 203 source files)
  - test PASS: 1503 passed, 21 skipped (contract, no `MEALIE_TEST_URL`), 9 deselected (smoke).
- Focused earlier: `uv run pytest tests/acceptance/test_f30_change_model.py tests/acceptance/test_f28_model_picker.py tests/integration/test_provider_routes.py`: 57 passed.

## Acceptance Tests Enabled

- AT-031 `tests/acceptance/test_f30_change_model.py`: all 7 tests, skip markers removed, assertions unchanged; `enabled = true` in `factory/backlog/acceptance.toml`.

## Standards Additions

- None new: `provider-model-select`, `provider-model-save`, `provider-model-cancel`, `provider-change-model`, `provider-choose-model`, `error-model` already exist.
- New partial: `partials/provider_model_field.html` (shared Model dropdown).
- Routes: `GET` and `POST /settings/providers/{provider}/model`.

## Assumptions and Follow-ups

- No CSS change and no screenshot test: the mockup predates the picker; the editing form reuses `summary-actions`, `field`, `actions` and `btn`. I did not eyeball it at desktop and phone width; T044's browser flow should cover it.
- The editing state is a `<form class="summary-actions">`; if the flex layout of `summary-actions` stacks poorly, a small token-only CSS tweak may be needed.
- POST to a provider that is not linked returns the 422 add-form with the "enter API key" message rather than creating a row; GET for an unlinked provider returns the section unchanged.
- The `model_invalid` branch of `_provider_response` shows status "Key accepted" text (`PROVIDER_KEY_ACCEPTED`) on the card in the 422 case; harmless but slightly odd wording for Change model.
- No CI changes.
