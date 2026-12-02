# T040 — Model list, recommendation and Check key
Epic: E13
Milestone: M5
Depends on: None
Size: L
Priority: 10
Acceptance tests: AT-029, AT-030

## Summary

"Test" becomes "Check key". A good key lists its own chat models in a Model dropdown, newest first,
with a recommended light model (chosen by family) selected, and Save stores the provider, key and
chosen model. The fixed preference list and the lazy model pick are removed, so a provider with no
model has AI off. (ADR-014; PRD C1, N1 and the Compatibility section.)

Design: factory/design/screens/settings.png

## Scope

In scope:
- Remove `PREFERRED_MODELS`, `pick_model`, `Overrides.preferred_models` and the provider service's
  `preferred_models` argument everywhere (`config.py`, `main.py`, `web/deps.py`,
  `clients/llm/base.py`, `services/providers.py`, `tests/conftest.py`, `tests/fakes/fake_llm.py`,
  the smoke test). No model names remain in `src/`.
- `ModelInfo(id, created, generates_content)` in `domain/models.py`. `list_models()` on the port and
  the three adapters returns `list[ModelInfo]` (Anthropic `created_at`, OpenAI `created`, as epoch
  seconds; Gemini has none and sets `generates_content` from `supportedGenerationMethods`).
  `check_key` stays on top of it with its errors.
- Pure `domain/modelchoice.py`: `chat_models(provider, models)` (the N1 filter, newest first, by
  `(created, id)` when every model has `created`, else by id as text) and `recommend(provider,
  chat)`. Default selection is the recommended id, else the first model.
- `services/providers.py`: `check_key(provider, key) -> ModelChoices`, `NoChatModelsError` ("This
  <Provider> key can't use any chat models"), and `link(provider, key, model | None)`: it always
  checks the key first (a rejected key stores nothing). A `model` not in the key's chat list is a
  422 with `error-model`. No `model` saves `chosen_model = NULL`. The lazy pick for `NULL` is gone.
- An adapter factory returns no provider for `chosen_model IS NULL`, so suggestion and
  classification make no calls. The plan page shows `model-notice` "Choose a model for <Provider> in
  Settings to find recipes on the web" in place of `ai-disabled-notice`.
- Routes and templates: `POST /settings/providers/{p}/test` returns the status "Key accepted —
  choose a model" plus the `provider-model-select` dropdown (option for the recommended model reads
  "<id> (recommended)") and an enabled `provider-save`. A rejected key or an empty list returns the
  status only, with Save rendered `disabled`. The add form has the `provider-check` button, no
  model field before a check, and Save `disabled` (server-rendered). The HTMX response replaces
  only the status and model area and never echoes the key. The card shows `provider-model` as
  "Model: <model>" or "Model: none chosen", and **Choose model** (`provider-choose-model`) when
  none (its action is T041).
- Test support: `FakeUrlFinder.models` (list of `ModelInfo`). Its default is a few models with no
  "recommended family" name and decreasing `created`, so the first is selected and the existing
  `model == "m1"` style assertions stay as they are (default models `m1` newest, then `m2`; give
  OpenAI and Gemini equivalents). `link_provider` in `tests/acceptance/helpers.py` checks, then
  saves with the selected model; update its docstring. Update the unit and integration tests the
  removal changes (setup only). Respx tests for each adapter's list shape and created dates; unit
  tests for `modelchoice` with the PRD N1 examples.
- In `test_f02_llm_providers.py` remove `test_f02_valid_key_shows_valid`; in
  `test_f18_input_retention.py` remove `test_f18_provider_valid_key_keeps_the_typed_values`; in
  `test_f21_model_choice.py` remove all four tests (leave the module docstring noting AT-022 is
  superseded). AT-029 replaces them. Do not touch their other tests.

Out of scope: Change model and Choose model's action (T041), the 404 and 400 messages (T042), the
tag re-read (T043), the live smoke test (T044).

## Acceptance Criteria

- [ ] AT-029 and AT-030 are enabled (`skip` markers removed, nothing else changed) and pass.
- [ ] The unchanged tests of AT-009, AT-019, AT-021, AT-027 and the other enabled acceptance tests
      pass. Only the six tests named above are removed.
- [ ] The add form has no model field and a disabled Save before a check. After a good check the
      Model dropdown is shown newest first with the recommended model selected and "(recommended)"
      on it, and Save is enabled.
- [ ] A bad key, and a key with no chat models, show their messages with no dropdown and Save
      disabled. Typed values stay in the browser and the key is not echoed.
- [ ] A save with no model checks the key, stores a good key with `chosen_model` NULL ("Model: none
      chosen"), shows `model-notice` on the plan page, and makes no AI calls. A rejected key is not
      stored.
- [ ] No `PREFERRED_MODELS`, `pick_model` or model-name constants remain in `src/`.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes

Existing providers keep their stored model, shown on the card unchanged. No data migration.
