# Task Plan — T041: Change model on the provider card

Task: T041
Run: RUN-2026-12-02-T041-PLAN
Date: 2026-12-02

## Goal

A linked provider's card lets the user change the model it uses (PRD C2, ADR-014). **Change model**
(**Choose model** when none is stored) re-fetches the key's list with the stored key and shows the
same dropdown as Check key, with the stored model selected. **Save** stores only the new model,
**Cancel** changes nothing, and a stored key the provider now rejects leaves the card unchanged with
"<Provider> rejected the API key". The next web search and classification use the saved model.

## Acceptance Criteria

- [ ] AT-031 (`tests/acceptance/test_f30_change_model.py`, 7 tests) is enabled: the seven
      `@pytest.mark.skip(reason="pending: F30 change model")` lines are removed, nothing else
      changed, and all pass.
- [ ] `GET /settings/providers/{provider}/model` for the linked provider fetches the key's list with
      the stored key and renders `provider-model-select` (options newest first, the recommended one
      labelled "<id> (recommended)"), the stored model selected when still listed, otherwise the
      default selection, plus `provider-model-save` and `provider-model-cancel`. It writes nothing.
- [ ] A rejected stored key (`LlmAuthError`), an unreadable stored key or an empty chat list
      re-renders the card unchanged (no `provider-model-select`, stored model and `••••` + last 4 still
      shown) with the error in `provider-<name>-status`; for a rejected key the text is exactly
      "Anthropic rejected the API key".
- [ ] `POST /settings/providers/{provider}/model` with `model` revalidates against a fresh list. A
      listed model updates `chosen_model` only (key untouched) and returns the card showing
      "Model: <model>". An unlisted or empty model returns 422, shows `error-model` "Choose a model
      from the list" with the dropdown still open, and the stored model stays.
- [ ] After a successful Save the next plan's web search and classification use the new model
      (`fake_finder.calls[-1].model`).
- [ ] Cancel (`GET /settings/providers`) shows the card unchanged and no `provider-model-select`.
- [ ] A provider with no model shows `provider-choose-model`; choosing a model through that flow
      makes the plan page drop `model-notice` and turns AI on.
- [ ] The key is never rendered or echoed; only `••••` plus the last 4.
- [ ] Unauthenticated requests to both new routes redirect to login; an unknown provider is 404.
- [ ] The Settings AI section matches the mockup's card layout, components and states at desktop
      and phone width (it reuses the existing `summary-card`, `field`, `btn` styles; no new colours).
- [ ] `factory/validate all` passes.

PRD acceptance tests turned on: AT-031 (feature C2).

## Design

### UI

Existing card (`partials/provider_card.html`) already renders `provider-model`,
`provider-change-model` / `provider-choose-model` as plain links to
`/settings/providers/{name}/model`, which currently has no route. The mockup
(`factory/design/screens/settings.png`) pre-dates the picker, so layout follows the existing card
and the Check key dropdown (ADR-014, design standard).

States of the AI section's card:

- **Resting**: name, `Key ••••1234`, `Model: <model>` or `Model: none chosen`, actions Change model /
  Choose model and Remove, status line. Unchanged except that Change model and Choose model gain
  `hx-get`, `hx-target="#ai-providers"`, `hx-swap="outerHTML"` (same as Remove), so HTMX swaps the
  section and the plain link still works without JS.
- **Editing** (card rendered with `entry.options` present): name, key mask and `provider-model` stay
  visible. The actions area is replaced by a `<form method="post"
  action="/settings/providers/{name}/model" hx-post=... hx-target="#ai-providers"
  hx-swap="outerHTML">` containing the shared model field (label "Model", `<select name="model"
  data-testid="provider-model-select">`, `error-model` when invalid), a Save button
  (`provider-model-save`, type submit) and a Cancel link (`provider-model-cancel`, `href` and `hx-get`
  `/settings/providers`). Remove is not shown while editing. Status line `provider-<name>-status`
  carries "Key accepted — choose a model"-style text only on errors in this flow; on a plain open it
  stays the card's usual "Key saved".
- **Rejected key / error**: resting card plus `provider-<name>-status` with `data-status="error"` and
  the error text.
- **After Save**: resting card showing the new model; status "Saved" with `data-status="success"`.

No new test ids: `provider-model-select`, `provider-model-save`, `provider-model-cancel`,
`provider-change-model`, `provider-choose-model`, `error-model` are in the vocabulary already.

The dropdown markup moves into one shared partial `partials/provider_model_field.html` (label,
select, options, `error-model`), included by `provider_status.html` (Check key) and by the new
editing form, so both render identical markup (coding standard: partials shared).

### API contract

| Route | Behaviour |
|---|---|
| `GET /settings/providers/{provider}/model` | 404 unknown provider. Provider not linked: the section unchanged (200). Otherwise `choices_for_stored`; success renders the section with the editing card (200); `LlmError` renders the resting card with the error status (200, no 4xx, so HTMX swaps it). HTMX: the section partial; otherwise the full settings page. |
| `POST /settings/providers/{provider}/model` (`model` form field, default `""`) | 404 unknown provider. `change_model`: saved renders the resting card with "Saved" (200); model not listed renders the editing card with `error-model` (422); `LlmError` renders the resting card with the error (200). |
| `GET /settings/providers` | Cancel, unchanged. |

### Service surface (`services/providers.py`)

- `choices_for_stored(provider: str) -> ModelChoices`: raises `ApiKeyMissingError` (nothing linked),
  `StoredKeyUnreadableError`, `LlmAuthError`, `NoChatModelsError` and the other `LlmError`s. Uses
  `check_key(provider, "")` (blank key resolves to the stored one, which already does exactly this),
  then if the stored `chosen_model` is in the list returns `dataclasses.replace(found,
  selected=stored)`, else `found` (default selection).
- `change_model(provider: str, model: str) -> ProviderResult`: needs a linked row for `provider`
  (otherwise `ProviderResult(False, ApiKeyMissingError message, key_missing=True)`); fetches fresh
  choices via `check_key(provider, "")`; `LlmError` becomes `ProviderResult(False, exc.user_message)`;
  a model not in the list gives `ProviderResult(False, "", model_invalid=True, choices=found)`;
  otherwise `LlmProviderRepository.set_model(name, model)` and commit, returning
  `ProviderResult(True, PROVIDER_SAVED, saved=True, model=model)`.
- `LlmProviderRepository.set_model(name, chosen_model) -> bool` in `db/repositories.py` updates
  `chosen_model` on the existing row only (never `merge`, so the encrypted key is not rewritten).

## Approach

Add the two service methods and one repository method; add two thin routes in
`web/routes/settings.py` that call the service once and render the existing `PROVIDERS_PARTIAL` via
`_settings_context(..., provider_acted=provider, provider_choices=..., provider_status=...)`. The
context builder `_provider_entry` already turns choices into `entry.options` and
`_model_options` already marks the selected one, so the routes need no new option logic. Because the
add form is only rendered when no card exists, `ai_providers.html` needs no change; the card partial
decides resting versus editing by `entry.options`.

Routes mapping:

- GET success: `provider_status=None` (card keeps its "Key saved"), `provider_choices=found`.
- GET/POST `LlmError`: `provider_status=exc.user_message`, `status_state="error"`, no choices.
  `ProviderService.views()` supplies the stored model, so the card is "unchanged" by construction.
- POST saved: `provider_status=PROVIDER_SAVED`, `status_state="success"`.
- POST invalid: 422, `provider_choices=result.choices`, `provider_errors={"model": MODEL_NOT_LISTED}`
  (reuses the existing constant and the same pattern as `_provider_response`'s `model_invalid`
  branch; that helper can be called directly with a `ProviderResult` for the POST outcomes, and GET
  builds its context inline).

Cancel needs nothing new. "Next search uses the new model" holds because `finder()` and
`classifier()` read `chosen_model` from the row on every call (`_resolve`).

Files:

- `src/mealie_manager/services/providers.py` (two methods)
- `src/mealie_manager/db/repositories.py` (`set_model`)
- `src/mealie_manager/web/routes/settings.py` (two routes, small reuse of `_provider_response`)
- `src/mealie_manager/web/templates/partials/provider_card.html` (editing state, hx attributes)
- `src/mealie_manager/web/templates/partials/provider_model_field.html` (new, shared)
- `src/mealie_manager/web/templates/partials/provider_status.html` (include the shared field)
- `src/mealie_manager/web/static/app.css` (only if the editing form needs layout; tokens only)
- `tests/acceptance/test_f30_change_model.py` (remove skip markers)
- `tests/integration/test_providers_service.py` and a route test file (add tests; use the existing
  file names if present)

No `FakeUrlFinder` or `FakeMealie` changes are required: `rejected_keys` and `models` exist, and
no new `MealieClient` method is added.

## Slices

1. Repository `set_model` and `ProviderService.choices_for_stored` / `change_model`, with service
   integration tests (listed model saves and leaves the key blob byte-identical; unlisted refuses;
   rejected key raises/returns error and changes nothing; stored model missing from list falls back
   to default selection; nothing linked).
2. Extract `provider_model_field.html` and include it from `provider_status.html`; the Check key
   tests (AT-029) must still pass unchanged.
3. Card editing state and `hx-get` on Change model / Choose model; the two routes; route
   integration tests (success, 422, rejected key, unlinked, unknown provider 404, unauthenticated
   redirect, key never in the body).
4. Enable the seven AT-031 tests by deleting the skip lines only; run them.
5. Styling check at desktop and phone width (the editing form stacks field then actions with the
   existing `field` and `actions` classes); add CSS only if needed, tokens only. Then
   `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| Card shows model and Change model | AT-031 `test_f30_the_card_shows_the_model_and_a_change_model_button` |
| GET shows list, current selected, Save, Cancel | AT-031 `..._shows_the_list_with_the_current_model_selected`; integration: stored model no longer listed gives the default selection |
| Save updates card; next search uses it; key unchanged | AT-031 `..._saving_a_new_model_updates_the_card_and_the_next_search_uses_it`; integration: encrypted key column unchanged after `change_model` |
| Cancel changes nothing | AT-031 `test_f30_cancel_changes_nothing` |
| Rejected stored key | AT-031 `..._a_rejected_stored_key_shows_the_error_and_changes_nothing`; integration for POST with a rejected key (stored model unchanged) |
| Unlisted model 422, `error-model` | AT-031 `..._a_model_the_key_does_not_list_is_refused`; integration asserts `error-model` text "Choose a model from the list" and the dropdown re-rendered |
| Choose model clears `model-notice` | AT-031 `..._a_provider_with_no_model_can_choose_one`; integration: card with no model shows `provider-choose-model` and not `provider-change-model` |
| Key never shown | integration: GET and POST bodies contain `••••1234` and not `sk-test-1234` |
| Auth and unknown provider | integration: unauthenticated GET/POST redirect to login; unknown provider 404 |
| HTMX path | integration: with `HX-Request`, the response is the `#ai-providers` section only |
| Layout | manual check against the mockup's card at desktop and phone width; the browser flow for the picker is T044's |

Existing AT-029 and the T040 route tests guard the shared dropdown partial.

## Risks

- Extracting the shared dropdown partial could change Check key markup. Mitigation: AT-029 and the
  T040 tests run in slice 2 before the new state is added.
- `_provider_response`'s `model_invalid` branch is reached from `save_provider`; with the card
  editing state keyed on `entry.options`, an invalid direct POST to `/settings/providers/{p}` on an
  already linked provider now shows the editing card (select, `error-model`) rather than the add
  form. The 422 and `error-model` are unchanged, so existing tests still hold; verified by running
  them.
- Opening the dropdown makes a provider network call on a GET. It writes nothing, and a failure
  is shown as the card's status, so it is safe.
- The mockup does not show the model picker; the layout is inferred from the existing card.

## Decisions

- Both routes render errors as 200 with the resting card (except an unlisted model, 422) — the task
  and AT-031 want the card shown unchanged, and HTMX does not swap 4xx responses by default.
- Cancel and a rejected key keep the stored model without any server state: the editing state exists
  only in one response, so nothing needs undoing.
- `choices_for_stored` reuses `check_key(provider, "")` (blank key means the stored key) instead of
  duplicating key resolution and the no-chat-models handling.
- `change_model` updates `chosen_model` only via a new `set_model` repository method, not `upsert`,
  so the encrypted key is not rewritten (C2: "the key is unchanged").
- Change model on a provider that is not linked renders the section unchanged (200) and
  `change_model` refuses, rather than creating a row — the route must not link a provider.
- The dropdown moves into one shared partial used by Check key and Change model — one markup, one
  place to style.
- A stored model that is no longer listed is not preselected; the default selection is used — as
  the task states, so Save cannot silently re-store a retired model.
