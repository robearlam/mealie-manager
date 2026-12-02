# Build Record — T040: Model list, recommendation and Check key

Task: T040
Run: RUN-2026-12-02-T040-BUILD
Date: 2026-12-02

## Summary

"Test" is now "Check key". A good key lists its chat models, newest first, in a Model dropdown
with the recommended light model (by family) selected; Save stays disabled until a check
succeeds. Save always checks the key first, stores the chosen model, and stores nothing for a
rejected key or an unlisted model (422 `error-model`). A provider saved with no model has AI off:
the card shows "Model: none chosen" and Choose model, suggestion and classification make no
calls, and the plan page shows `model-notice`. The fixed preference list (`PREFERRED_MODELS`,
`pick_model`, `Overrides.preferred_models`) is gone.

SDK attribute names, confirmed by the respx/mock-transport tests: Anthropic `model.created_at`
(parsed to a datetime, `int(.timestamp())` gives epoch seconds, e.g. `2025-01-01T00:00:00Z` is
1735689600); OpenAI `model.created`; Gemini `model.supported_actions` (filled from the API's
`supportedGenerationMethods`; a model with none listed is not a chat model).

Deviation from the plan: `ProviderService.active_name()` is "linked and a model chosen" and does
not also require a readable key. An unreadable stored key keeps its earlier behaviour (a
classification failure notice, `finder()`/`classifier()` return None), which existing tests cover.

## Files Changed

Source:
- `src/mealie_manager/domain/models.py`: `ModelInfo`.
- `src/mealie_manager/domain/modelchoice.py` (new): `ModelChoices`, `chat_models`, `recommend`, `choices`.
- `src/mealie_manager/clients/llm/{base,anthropic,openai,gemini}.py`: `list_models() -> list[ModelInfo]`; `pick_model` removed.
- `src/mealie_manager/services/providers.py`: `check_key`, `link`, `active_name`, `active_display_name`, `model_missing_display_name`, `NoChatModelsError`, `ApiKeyMissingError`, `StoredKeyUnreadableError`; lazy model pick and `preferred_models` removed.
- `src/mealie_manager/services/{classification,suggestion}.py`: guards use `active_name()`.
- `src/mealie_manager/config.py`, `main.py`, `web/deps.py`: `PREFERRED_MODELS`, `Overrides.preferred_models`, `app.state.preferred_models` removed; `set_ai_enabled` sets `ai_model_missing_name`.
- `src/mealie_manager/messages.py`: `PROVIDER_KEY_ACCEPTED`, `NO_CHAT_MODELS`, `MODEL_NOT_LISTED`, `MODEL_NOTICE` added; `PROVIDER_VALID`, `NONE_AVAILABLE`, `MODEL_PICKED_LATER` removed.
- `src/mealie_manager/web/routes/{settings,pages}.py`: Check key route, `model` form field, `error-model`, model options, `model-notice`.
- `src/mealie_manager/web/templates/partials/{provider_add_form,provider_status,provider_card,plan_grid}.html`.

Tests:
- New: `tests/unit/test_modelchoice.py`. Rewritten: `tests/integration/test_provider_service.py`.
- Updated: the three `test_llm_*` adapter tests, `test_provider_routes.py`, `test_classification_service.py`, `test_suggestion_service.py`, `test_plan_discovery_routes.py`, `test_llm_registry.py` (no-model-names-in-source test), `test_smoke_layout.py`, `tests/browser/test_settings_cards.py`, `test_suggestions.py`, `tests/smoke/test_llm_providers.py`, `tests/conftest.py`, `tests/fakes/fake_llm.py` (`models`), `tests/acceptance/helpers.py` (`link_provider` checks then saves the selected model).
- Deleted: `tests/unit/test_pick_model.py` (its error-text case is covered in the adapter tests); the six superseded acceptance tests (`test_f02_valid_key_shows_valid`, `test_f18_provider_valid_key_keeps_the_typed_values`, and the four in `test_f21_model_choice.py`, whose docstring now notes AT-022 is superseded).
- `factory/backlog/acceptance.toml`: AT-029 and AT-030 `enabled = true`.

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint PASS (ruff check, 206 files formatted), typecheck PASS (mypy strict, 201 source files), test PASS: 1467 passed, 31 skipped (13 pending F30-F32 acceptance, 18 contract without `MEALIE_TEST_URL`), 9 deselected (smoke).
- Earlier rounds in this pass failed on lint (unused import, long line), typecheck (stale `TEST_PREFERRED_MODELS` in `test_suggestion_service.py`) and one unit test (`test_smoke_layout.py` allow-list); all fixed. Three rounds or fewer.
- `grep` of `src/` for `claude-`, `gpt-`, `gemini-\d`: only the OpenAI chat-id regex in `domain/modelchoice.py`.
- `linked_name()` remains only in `ProviderService` and the card/remove-prompt route; no AI guard uses it.

## Acceptance Tests Enabled

- AT-029 `tests/acceptance/test_f28_model_picker.py`: all 9 tests, skip markers removed, assertions unchanged (unused `pytest` import dropped).
- AT-030 `tests/acceptance/test_f29_recommended_model.py`: all 5 tests, skip markers removed, assertions unchanged.
- Both set `enabled = true` in `factory/backlog/acceptance.toml`. `test_f30_*` (AT-031, T041) stays skipped.

## Standards Additions

- `data-testid`s: `provider-check`, `provider-model-select`, `provider-save`, `error-model`, `provider-choose-model`, `provider-change-model`, `model-notice`; `provider-model` now wraps the whole line "Model: <model>" / "Model: none chosen".
- Messages in `messages.py`: `PROVIDER_KEY_ACCEPTED`, `NO_CHAT_MODELS`, `MODEL_NOT_LISTED`, `MODEL_NOTICE`.
- Location: model family markers live only in `domain/modelchoice.py`.

## Assumptions and Follow-ups

- No screenshot test was added: the settings mockup predates the picker and the task names none. The new model area reuses `.field`, `.btn` and status styles with no new CSS; the browser test checks the Check key flow at 1280 and 375 widths (44px targets).
- Choose model / Change model link to `GET /settings/providers/<p>/model`, which T041 delivers; until then it is a 404.
- Without JavaScript, Check key re-renders the section without the typed key (the key is never echoed), so Save needs the key typed again.
- A stored model that is no longer listed keeps working until a provider 404 (T042).
- No CI changes.
