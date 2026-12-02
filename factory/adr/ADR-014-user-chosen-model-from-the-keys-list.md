# ADR-014: Model chosen from the key's own list, and a one-time tag re-read

## Status

Accepted (RUN-2026-12-02-PROJECT-ARCHREV)

Amends ADR-011 (the "Chosen model" rules: `PREFERRED_MODELS`, `pick_model`, the lazy pick for
`NULL`, and the 404 message), ADR-007 (default models; `list_models`; "Valid"), and ADR-013 (the
"no model field" form, the exact status `Valid`, the provider card). Where they conflict, this ADR
wins. Those ADRs stay Accepted for everything not named here.

## Context

PRD 004 (C1, C2, C3, N1, N2). A build-time list of model names goes stale and breaks linking. The
provider's own model list for the key is the source of truth. The user picks the model; the app only
recommends one by family. Separately, recipes cached before ADR-011 have no tags until edited in
Mealie, because the refresh only re-reads recipes whose `dateUpdated` changed.

The existing structure holds: ports, adapters, `services/providers.py`, cards and HTMX wrappers. No
new dependency or service.

## Decision

**Remove the fixed list.** Delete `PREFERRED_MODELS`, `pick_model`, `Overrides.preferred_models` and
the `preferred_models` argument of the provider service. There are no default model constants.

**Model list port.** `RecipeUrlFinder.list_models()` now returns `list[ModelInfo]`, where
`ModelInfo` (in `domain/models.py`) is `(id: str, created: int | None, generates_content: bool)`.
Adapters fill `created` (Anthropic `created_at`, OpenAI `created`, as epoch seconds; Gemini has none,
so `None`) and `generates_content` (Gemini: `supportedGenerationMethods` contains `generateContent`;
others `True`). `check_key` stays on top of `list_models`, with its errors.

**Pure recommendation logic** in new `domain/modelchoice.py` (no I/O):

- `chat_models(provider, models) -> list[ModelInfo]` applies the PRD N1 filter per provider
  (Anthropic: all; OpenAI: id starts `gpt-` or `o` + digit, minus ids containing `audio`, `realtime`,
  `tts`, `transcribe`, `image`, `embedding`, `search`; Gemini: `generates_content`) and returns them
  newest first.
- Newest first: when every model has `created`, sort by `(created, id)` descending; otherwise sort by
  `id` as text, descending. The dropdown and the recommendation share this order.
- `recommend(provider, chat) -> str | None`: Anthropic the first whose id contains `haiku`; OpenAI the
  first containing `mini` and not `nano`; Gemini the first containing `flash-lite`, else `flash`.
  `None` when nothing matches. The default selection is the recommended id, else the first model.
- Only this module knows the families; a new release needs no code change.

**Provider service** (`services/providers.py`):

- `check_key(provider, key) -> ModelChoices` (`models`, `recommended`, `selected`). Errors keep their
  messages. An empty chat list raises `NoChatModelsError`, rendered "This <Provider> key can't use any
  chat models".
- `link(provider, key, model | None)`: always checks the key first (a rejected key stores nothing,
  checkpoint decision). With a `model` it must be in the key's chat list, else a 422 with
  `error-model`. With no `model` (direct POST) the provider is saved with `chosen_model = NULL`.
- `choices_for_stored(provider) -> ModelChoices` fetches again with the stored key, with the stored
  model selected if still listed (else the default selection). A rejected stored key raises
  `LlmAuthError` and changes nothing.
- `change_model(provider, model)` revalidates against a fresh list, then updates `chosen_model` only.
- `chosen_model IS NULL` means AI features off. The lazy pick in ADR-011 is removed. The adapter
  factory returns `None` for a provider without a model, so suggestion and classification services
  treat it as "no provider" (no calls, no cache reads), and the plan page shows
  `model-notice`: "Choose a model for <Provider> in Settings to find recipes on the web", in place of
  `ai-disabled-notice`.
- The stored model is shown unchanged on existing providers. No data migration for models.

**Routes** (existing ones stay; additions marked):

| Route | Behaviour |
|---|---|
| `POST /settings/providers/{p}/test` | Check key. HTMX response is the result wrapper: status "Key accepted — choose a model" plus a `model` select and an enabled Save. Rejected key or empty list: status only, no select, Save disabled. |
| `POST /settings/providers/{p}` | Link with `api_key` and optional `model`, as above. |
| `GET /settings/providers/{p}/model` (new) | Change model: key re-fetched, select with current model, Save and Cancel (Choose model when none stored). On a rejected key the card is re-rendered unchanged with the error status. |
| `POST /settings/providers/{p}/model` (new) | Save the new model; returns the card. |
| `GET /settings/providers` | Cancel: card unchanged. |

The add form has no `model` field until a check succeeds. Save is rendered `disabled` until then (a
server-rendered attribute, not JavaScript). The key is still never echoed.

**Errors on the chosen model** (`clients/llm/base.py`):

- 404 on a request naming the model raises `LlmModelNotFoundError`, message "<Provider> no longer
  offers <model>. Choose another model in Settings."
- 400 on a web-search or classification request raises new `LlmModelRejectedError(model)` (an
  `LlmError`), message "<model> can't be used to search the web. Choose another model in Settings."
  `list_models` and `check_key` keep their existing errors for 400/404.
- Both use the existing provider-error notice path. The plan is still produced from the library.
  A classification 400 also sets `classification_failed` as for any failed batch.

**One-time tag re-read (N2).** New column `app_settings.tags_reread_done` (bool, default false), one
Alembic revision `0008_tags_reread_flag.py`. `LibraryService.refresh(full_detail: bool = False)`
re-reads every recipe's detail (tags and categories) when `full_detail` is true, regardless of
`date_updated`, and reports whether any per-recipe fetch failed. `planning` passes
`full_detail = not tags_reread_done` on the first generation. The flag is set only after a refresh
with no failures; a failed or partial refresh leaves it unset (retried next plan) and never blocks the
plan. Afterwards the normal changed-only refresh applies. A fresh install runs it once on an empty
cache, which is harmless.

**Testing.** `FakeUrlFinder` gains `models: list[ModelInfo]` (default includes recommended-family
models, so `link_provider` in `tests/acceptance/helpers.py` does check, then link with the selected
model), and per-model switches for 404 and 400 on web search and classification. `FakeMealie` counts
recipe detail GETs. Unit tests cover `domain/modelchoice.py` with the PRD N1 examples; respx adapter
tests cover each provider's list shape and created dates; a migration test covers 0008 and the
no-autogenerate-diff check. The smoke test confirms the recommended model per provider supports web
search.

## Consequences

- No model names in the code base; staleness cannot break linking again.
- A recommended model may lack web search; the user learns through the 400 message (accepted by the
  PRD).
- OpenAI filtering is string-based and may list a few non-chat models; accepted.
- Direct POSTs can store a provider with no model; the plan page handles it with `model-notice`.
- Existing tests that depend on `m1`/`m2` fixtures change their setup, not their assertions.

## Alternatives Considered

- **Keep a preference list as fallback:** the thing that went stale.
- **Resolve the recommendation in the adapters:** duplicates logic three times and hides it from
  unit tests; the pure module is shared.
- **Migrate the tag re-read in Alembic:** migrations have no Mealie access.
- **Reset `date_updated` in the cache to force a refresh:** cheaper but has no explicit completion
  state and re-reads again on a partial failure without a record.
