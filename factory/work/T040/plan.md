# Task Plan — T040: Model list, recommendation and Check key

Task: T040
Run: RUN-2026-12-02-T040-PLAN
Date: 2026-12-02

## Goal

"Test" becomes "Check key". A good key lists its own chat models in a Model dropdown, newest first,
with a recommended light model (by family) selected. Save stores the provider, key and the chosen
model. The fixed preference list and the lazy model pick are gone, so a provider with no model has
AI off and the plan page says so (ADR-014; PRD C1, N1, Compatibility).

## Acceptance Criteria

- AT-029 (`tests/acceptance/test_f28_model_picker.py`, all 9 tests) and AT-030
  (`tests/acceptance/test_f29_recommended_model.py`, all 5 tests) have their `@pytest.mark.skip`
  lines removed and nothing else changed, and pass. `test_f30_*` (AT-031, T041) stays skipped.
- The unchanged tests of AT-009, AT-019, AT-021, AT-027 and every other enabled acceptance test
  pass. Only these six tests are deleted: `test_f02_valid_key_shows_valid`,
  `test_f18_provider_valid_key_keeps_the_typed_values`, and the four tests in `test_f21_model_choice.py`
  (module docstring stays, noting AT-022 is superseded).
- Add form before a check: `provider-picker`, `provider-check`, no `model` input or select, and
  `provider-save` rendered `disabled`.
- Good check (`POST /settings/providers/{p}/test`): status `Key accepted — choose a model`, a
  `provider-model-select` (`name="model"`) listing the key's chat models newest first, the
  recommended option reading `<id> (recommended)`, exactly one `selected` (the recommended one, else
  the first), and an enabled `provider-save`.
- Rejected key, unreachable provider, or no chat models: status only
  (`<Provider> rejected the API key`, `This <Provider> key can't use any chat models`, etc.), no
  select, `provider-save` disabled. The HTMX response holds no `<form`, no `api_key` input, and never
  the key text.
- `POST /settings/providers/{p}` always checks the key first. A rejected key stores nothing. A
  `model` not in the key's chat list is 422 with `error-model` and stores nothing. No `model` stores
  the provider with `chosen_model = NULL`.
- A provider with `chosen_model NULL`: card shows `provider-model` = "Model: none chosen" and
  `provider-choose-model`, no `provider-change-model`; suggestion and classification make no
  calls and no cache reads; the plan page shows `model-notice` "Choose a model for <Provider> in
  Settings to find recipes on the web" instead of `ai-disabled-notice`, and no `classify-notice`.
- A provider with a stored model shows `provider-model` = "Model: <model>" and `provider-change-model`
  (its action is T041). Existing stored models are untouched; no migration.
- `PREFERRED_MODELS`, `pick_model`, `Overrides.preferred_models` and the service's
  `preferred_models` argument are gone; no model-name constants remain in `src/` (family markers
  `haiku`, `mini`, `nano`, `flash-lite`, `flash` live only in `domain/modelchoice.py`).
- The settings screen matches `factory/design/` components and tokens at desktop and phone width.
- `factory/validate all` passes.

## Design

### UI (settings, AI providers section; `partials/provider_add_form.html`, `provider_status.html`, `provider_card.html`)

Add form (no provider linked):
```
Add AI provider
Provider [provider-picker]
API key  [password, empty]            [Check key] (provider-check, btn-secondary)
#provider-test-result  (swap target, stable id)
   status  role=status  data-testid=provider-<name>-status   (empty before a check)
   [good check only]  field "Model" : select#... name=model data-testid=provider-model-select
   actions: [Save] data-testid=provider-save   (disabled unless the check just succeeded)
   error-model span when a save named an unlisted model
```
- `provider_status.html` becomes the whole result wrapper (status, optional model field, Save) so the
  HTMX response can enable Save. The wrapper is inside the `<form>`, so Save submits `api_key` and
  `model` with the form. Server-rendered `disabled` attribute, no JavaScript.
- Check key button: `hx-post=".../test" hx-target="#provider-test-result" hx-swap="outerHTML"`, with
  a plain `formaction` fallback. Label "Check key" (was "Test").
- Option text: `<id>` or `<id> (recommended)`; `value` is the bare id; `selected` on the default.
- Colour/size/radius from tokens only; status uses the existing `data-status` success/error styling;
  select reuses the existing `.field select` styling (the picker already does). Focus outline and 44px
  touch target already covered by existing `.btn`/`.field` rules; add nothing hard-coded.
- No model field exists before a check (the existing `test_f21_settings_never_show_a_model_field`
  is removed with the file's tests; AT-029's first test replaces it).

Card (`provider_card.html`): `<p class="hint" data-testid="provider-model">Model: <model></p>` or
`Model: none chosen`; with a model a `provider-change-model` link/button
(`GET /settings/providers/<p>/model`, T041's route); without, `provider-choose-model` to the same
URL. The old `model_hint` line is removed.

`plan_grid.html`: when AI is off, show `model-notice` (text from `MODEL_NOTICE` with the provider's
display name) if a provider is linked without a model, else `ai-disabled-notice`.

### HTTP surface

| Route | Change |
|---|---|
| `POST /settings/providers/{p}/test` | Check key. HTMX: result wrapper only (200; 422 when no key typed and none stored). Non-HTMX: whole AI section with the same wrapper content (key not echoed). Unknown provider 404. |
| `POST /settings/providers/{p}` | Form `api_key`, optional `model`. 200 card on success; check failures re-render the add form with status (existing codes); `error-model` is 422. |

No other route changes. The GET/POST `/settings/providers/{p}/model` routes are T041.

### Integration contract (LLM port)

- `ModelInfo(id: str, created: int | None, generates_content: bool)` in `domain/models.py`
  (frozen, slots).
- `RecipeUrlFinder.list_models() -> list[ModelInfo]`. Adapters:
  - Anthropic: `created=int(model.created_at.timestamp())` (guard None), `generates_content=True`.
  - OpenAI: `created=model.created`, `generates_content=True`.
  - Gemini: `created=None`, `generates_content = "generateContent" in (model.supported_actions or [])`;
    names lose the `models/` prefix.
  - `check_key` stays `self.list_models()` with the same error translation.
- `domain/modelchoice.py` (pure): `ModelChoices(models: tuple[ModelInfo, ...], recommended: str | None,
  selected: str)`, `chat_models(provider, models) -> list[ModelInfo]` (N1 filter, newest first by
  `(created, id)` descending when every kept model has `created`, else by `id` text descending),
  `recommend(provider, chat) -> str | None` (Anthropic first `haiku`; OpenAI first containing `mini`
  and not `nano`; Gemini first `flash-lite`, else first `flash`), `choices(provider, models)
  -> ModelChoices | None`-style helper that sets `selected` = recommended else first (None/raise path
  for empty is handled by the service). Unknown provider: no filter beyond `generates_content`.
  OpenAI filter: id starts `gpt-` or matches `^o\d`, minus ids containing `audio`, `realtime`,
  `tts`, `transcribe`, `image`, `embedding`, `search`. Gemini: `generates_content`. Anthropic: all.

### Data model

No schema change. `llm_providers.chosen_model` already nullable; `NULL` now means AI off.
`ProviderRepository.upsert(provider, key_enc, model)` already accepts `None`.

## Approach

Keep the existing structure (ports, adapters, `ProviderService`, HTMX partials) and swap the model
choice from "app picks from a list" to "user picks from the key's list".

`services/providers.py`:
- Delete `NoModelAvailableError`, `_pick`, `preferred_models`, the lazy pick in `_resolve`.
- Add `NoChatModelsError(LlmError)` ("This <Provider> key can't use any chat models"),
  `ApiKeyMissingError` (ENTER_API_KEY) and `StoredKeyUnreadableError` (STORED_KEY_UNREADABLE), both
  `LlmError` subclasses, so `check_key` can return `ModelChoices` and signal everything else by typed
  error; routes map `ApiKeyMissingError` to 422 and the others to 200 with an error status as now.
- `check_key(provider, api_key) -> ModelChoices`: resolve key (typed, else stored), call
  `finder_factory(provider, key, None).list_models()`, `chat_models`, raise `NoChatModelsError` if
  empty, else build `ModelChoices`.
- `link(provider, api_key, model) -> ProviderResult` replaces `save`: refuse a second provider
  (existing `PROVIDER_ALREADY_LINKED`), then `check_key`; on any `LlmError` return a failed result and
  store nothing; if `model` is given and not in `choices.models` return `ProviderResult(model_invalid)`
  (route: 422 + `error-model`, nothing stored); else upsert (blank typed key keeps stored one, as
  today) with `chosen_model = model or None` and commit. `ProviderResult` gains `choices:
  ModelChoices | None` and `model_invalid: bool`; its `model` field carries the stored model.
  A blank-string `model` form value is treated as no model.
- New `active_name()`: linked provider name only when `chosen_model` is set and the key is readable.
  `linked_name()` stays for the card. `finder()`/`classifier()` return `None` when no model (no
  `LlmError` any more). `classification.py` (3 call sites) and `suggestion.py` (1) switch their
  guard from `linked_name()` to `active_name()` so a model-less provider makes no calls, reads no
  cache and raises no `classify-notice`.
- `web/deps.py::set_ai_enabled`: `ai_enabled = active_name() is not None`; also sets
  `ai_model_missing_name` (display name when linked with no model). `ai_provider_name` stays the
  active provider's display name. `pages.py::_render_plan` passes `model_notice_text` (MODEL_NOTICE
  formatted) and the flag to the template.
- `web/routes/settings.py`: rename `check_provider_key`'s service call to `check_key`, build
  entries with `choices`; `_provider_entry` drops `model_hint`, gains `choices` (options list with
  `selected` and `label`), `save_enabled`, and `errors["model"]`. `save_provider` takes
  `model: Annotated[str, Form()] = ""`.
- Remove `PREFERRED_MODELS` from `config.py`, `preferred_models` from `Overrides` and
  `app.state`, and from `get_provider_service`. Messages: delete `NONE_AVAILABLE`, `PROVIDER_VALID`,
  `MODEL_PICKED_LATER`; add `PROVIDER_KEY_ACCEPTED = "Key accepted — choose a model"`,
  `NO_CHAT_MODELS = "This {name} key can't use any chat models"`, `MODEL_NOT_LISTED = "Choose a model
  from the list"`, `MODEL_NOTICE = "Choose a model for {name} in Settings to find recipes on the web"`.
- `clients/llm/base.py`: delete `pick_model` (and unused imports); change the `list_models` protocol
  signature. `FakeClassifier.list_models` follows.

Test support:
- `FakeUrlFinder`: drop `available_models` and `preferred_models`; add
  `models: list[ModelInfo] | None = None`, resolved at call time to a per-provider default (a
  `default_factory` cannot see `self.provider`). Defaults: Anthropic `m1` (created 20), `m2` (10);
  OpenAI `o1` (20), `o2` (10); Gemini ids `g1`, `g0` with `created=None` (id-descending puts `g1`
  first). No default id has a family marker, so the first is selected and `model == "m1"` style
  assertions hold. `list_models()` still calls `check_key()` first so rejected keys raise.
- `conftest.py`: remove `TEST_PREFERRED_MODELS`, the `FakeUrlFinder(preferred_models=...)` argument
  and the `Overrides` argument.
- `helpers.py::link_provider`: `check_key`, read the selected option from the response (fall back to
  none if the check failed), then `link_with_model`; update the docstring and the module docstring's
  `available_models`/preferred-list text.
- Update setup/markup assertions in `tests/integration/test_provider_service.py`,
  `test_provider_routes.py`, `test_classification_service.py`, `test_suggestion_service.py`,
  `test_plan_discovery_routes.py`, `tests/unit/test_llm_registry.py` (drop the preferred-models test),
  delete `tests/unit/test_pick_model.py` (keep its `LlmModelNotFoundError` coverage if any: move it to
  `test_llm_errors`-style unit file), `tests/browser/test_settings_cards.py` and
  `test_suggestions.py` (button "Check key", `Model: ` text, select a model then Save),
  `tests/smoke/test_llm_providers.py` (replace preferred list with `chat_models`/`recommend` over
  `list_models`; the full live check is T044, keep it minimal and importable).
- Contract note: `FakeMealie` is untouched.

## Slices

1. Domain: `ModelInfo`; `domain/modelchoice.py` with `ModelChoices`; unit tests
   `tests/unit/test_modelchoice.py` with the PRD N1 examples and edge cases (empty, no `created`,
   ties, OpenAI filter words, Gemini `generates_content`, no family match).
2. Port and adapters: `list_models() -> list[ModelInfo]` in base, Anthropic, OpenAI, Gemini; update the
   three respx tests for list shape and created dates (Anthropic datetime to epoch, OpenAI `created`,
   Gemini `supportedGenerationMethods`). Remove `pick_model`.
3. Remove the fixed list: `config.py`, `main.py`, `deps.py`, `Overrides`, messages; fix every import.
4. `FakeUrlFinder.models`, `FakeClassifier.list_models`, `conftest.py`, `helpers.py::link_provider`.
5. `ProviderService`: `check_key`, `link`, `active_name`, null-model behaviour in `finder`/
   `classifier`; classification and suggestion guards. Service integration tests (new + updated).
6. Routes and templates: Check key wrapper, add form, card, `model` form field, `error-model`,
   plan page notice. `app.css` only if a new element (the model `.field` inside the wrapper) needs
   layout, using tokens.
7. Acceptance and cleanup: remove the skip markers of `test_f28_*` and `test_f29_*`; delete the six
   named tests and the files' dead helpers/imports; update browser and smoke tests; run
   `factory/validate all`; check the screen at desktop and 375px width.

## Test Plan

| Criterion | Proof |
|---|---|
| Add form: no model field, Save disabled | `test_f28_add_form_has_no_model_field_and_save_is_disabled_before_a_check` |
| Good check: newest first, recommended selected and labelled, Save enabled | `test_f28_check_key_lists_the_models_newest_first...`; `test_f29_*` (five N1 examples); `tests/unit/test_modelchoice.py` |
| Typed values stay, key not echoed | `test_f28_check_key_keeps_the_typed_values_and_never_echoes_the_key`; browser test keeps typed key after Check key |
| Bad key / no chat models: message, no dropdown, Save disabled | `test_f28_a_rejected_key...`, `test_f28_a_key_with_no_chat_models...`; integration for unreachable (503) |
| Save stores chosen model and it is used | `test_f28_choosing_another_model_and_saving_stores_and_uses_it` |
| Unlisted model: 422 `error-model`, nothing stored | `test_f28_saving_a_model_the_key_does_not_list...`; service test |
| Save with no model checks key; rejected key not stored | `test_f28_saving_checks_the_key_first...`; service test asserting `key_checks` was appended and no row |
| No model means AI off + `model-notice`, no calls, no classify-notice | `test_f28_a_provider_saved_with_no_model...` (asserts `fake_finder.calls == []`, `fake_classifier.requests == []`); integration test that `classify-notice` is absent |
| Adapters list shape and created dates | three respx tests (`tests/integration/test_llm_*.py`) |
| Existing providers unchanged | service test: a row with a stored model keeps it through `views()` and `finder()` |
| No model names in `src/` | grep check in review (`PREFERRED_MODELS`, `pick_model`, `claude-`, `gpt-`, `gemini-` outside `modelchoice` markers) plus an updated unit test over the registry |
| Other acceptance tests unaffected | `factory/validate test` |
| Screen matches design at both widths | browser test of the settings Check key flow at desktop and 375px; manual compare to design.md components |
| All green | `factory/validate all` |

Unauthenticated redirect for the changed routes is already covered by the guarded-router test;
`/test` and `/{p}` keep it.

## Risks

- The settings mockup predates the model picker and shows no dropdown or "Check key" button; the new
  model area follows design.md components. Mitigation: reuse existing `.field`, `.btn`, status styles.
- Anthropic `created_at` and Gemini `supported_actions` attribute names come from the SDKs; Build
  must confirm against the installed versions via the respx tests (names differ across SDK versions).
- Without JavaScript, Check key re-renders the page without the typed key, so Save would need the key
  typed again. Accepted: the key must never be echoed.
- Moving Save inside the swapped wrapper means a changed key after a check leaves a stale dropdown;
  `link` re-checks the key and the model against the fresh list, so nothing stale is stored.
- Existing providers with a stored model that is no longer listed keep working until a 404 (T042).
- `active_name()` must be used by every AI guard; a missed `linked_name()` guard would show a spurious
  `classify-notice`. Build greps for remaining `linked_name()` uses in `services/`.

## Decisions

- AT-029 is `test_f28_model_picker.py` and AT-030 is `test_f29_recommended_model.py`; `test_f30` is
  AT-031 (T041) and stays pending.
- `provider-save` sits inside the swapped result wrapper with the status and the model select, so the
  Check key response can enable Save while it is `disabled` server-side before.
- `provider-model` wraps the whole line "Model: <model>" / "Model: none chosen".
- New `ProviderService.active_name()` (linked and a model chosen) replaces `linked_name()` in
  classification, discovery and the plan page AI flag.
- An unlisted model is 422 with `error-model` reading "Choose a model from the list".
- `ModelChoices` and the default-selection rule live in pure `domain/modelchoice.py`.
- Anthropic `created_at` becomes epoch seconds with `int(timestamp())`; Gemini `generates_content`
  comes from the SDK's `supported_actions`.
- Choose model and Change model render as links to T041's `GET /settings/providers/<p>/model`; T040
  adds no handler.
- The mockup shows no picker, so the model area follows design.md components.
- Old messages (`NONE_AVAILABLE`, `PROVIDER_VALID`, `MODEL_PICKED_LATER`) are deleted; new ones added
  in `messages.py`.
