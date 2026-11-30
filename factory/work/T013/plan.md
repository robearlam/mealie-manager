# T013 Plan: Provider settings

Run: RUN-2026-11-30-T013-PLAN. Task: `factory/backlog/tasks/T013-provider-settings.md` (Epic E5, Milestone M2, depends on T012).

## Goal

Let the admin link, test, edit, delete and choose among LLM providers on the Settings page (PRD F02), and give the app and the tests one seam for building a finder. The pieces are an `llm_providers` table, a `ProviderService` (save, test, delete, set active, `active_finder()`), the provider routes and partials, `Overrides.finder_factory` in `main.py`, and a `fake_finder` wired through that seam in `tests/conftest.py`. Calling the finder from a plan and the `ai-disabled-notice` are T017's work. No AT-009 skip marker is removed.

## Acceptance Criteria

1. A saved key is never rendered in full: not in `GET /settings`, not in any provider route response (success, rejected, 422), and not in captured logs. Only `••••` plus the last 4 characters appears (`mask()`). Key inputs render with `value=""`. A key of 4 characters or fewer renders as `••••` only.
2. `POST /settings/providers/{provider}/test` makes exactly one `check_key` call and writes nothing to the database. With a typed key it checks that key. With a blank key it checks the stored key. With a blank key and nothing stored it answers 422 with `error-api_key` "Enter the API key". With an unreadable stored key it answers 200 with status "Stored key can't be read (secret key changed) — enter it again".
3. A valid key shows `provider-<name>-status` = `Valid`. A rejected key answers 200 and shows `<Display name> rejected the API key` (the text of the real `LlmAuthError`). A provider that is down answers 200 and shows the `LlmUnavailableError` text.
4. `POST /settings/providers/{provider}` stores the key (encrypted with `security.encrypt`) and the model without calling `check_key`. A blank key field with a stored key keeps the stored key and updates only the model. A blank key field with nothing stored answers 422 `error-api_key` "Enter the API key" and writes nothing. A blank model, or a model equal to the provider default, is stored as NULL ("use the default"). The model input always shows the stored model, or the default when none is stored.
5. `POST /settings/providers/active` (field `provider`) sets `app_settings.active_provider` for a linked provider. A known provider with no stored key answers 422 with `error-provider` "Link <Display name> before making it active" and changes nothing. `data-testid="active-provider"` shows the active provider's display name, or "No active provider".
6. `POST /settings/providers/{provider}/delete` removes the row, and clears `active_provider` when it was that provider. Deleting a provider that is not linked is a quiet 200.
7. An unknown provider name in any of `{provider}`, `/test`, `/delete`, or the `provider` field of `/active`, answers 404 and changes nothing.
8. Every provider route redirects an unauthenticated request (303 to `/login` or `/setup`), as every other guarded route does.
9. `ProviderService.active_finder()` returns `None` with no active provider, with an active provider that has no row, or with an unreadable stored key. Otherwise it builds the finder through the injected factory with `(provider, decrypted key, model)`, where `model` is the stored model or the provider default when the stored model is NULL.
10. `Overrides.finder_factory` replaces the factory the app uses. Without an override the app uses `registry.create_finder`. `tests/conftest.py`'s `app` fixture wires `fake_finder` through it, and the factory records provider, model and key on the fake. `tests/fakes/fake_llm.py` raises the real `LlmAuthError` with text "<Display name> rejected the API key".
11. The first three tests of `tests/acceptance/test_f02_llm_providers.py` pass with their skip markers removed locally. The markers are restored before the task ends.
12. `factory/validate all` passes.

Acceptance tests (AT-…) turned on: none. AT-009 (`test_f02_llm_providers.py`) is delivered by T017. This task only shows its first three tests pass with the markers removed locally, then puts the markers back unchanged.

## Design

Applies: UI, HTTP route surface, data model. The integration contract is unchanged; the registry and adapters are used as T011 and T012 left them.

### Data model

New Alembic revision `0006_llm_providers.py` (`down_revision = "0005"`), hand-reviewed after autogenerate:

| Table | Columns |
|---|---|
| `llm_providers` | `provider` String PK (`anthropic`, `openai` or `gemini`), `api_key_enc` String NOT NULL, `model` String NULL (NULL means the provider default) |

ORM class `LlmProvider` in `db/models.py` with `Mapped[...]` columns. `app_settings.active_provider` already exists and is reused. It is a plain string with no FK, so the service keeps it consistent (a delete clears it). Downgrade drops the table.

`db/repositories.py` gains `LlmProviderRepository(session)` with `get(name)`, `all()`, `upsert(name, api_key_enc, model)` (merge), `delete(name) -> bool`. `SettingsRepository` gains `set_active_provider(name: str | None)`. These are the only places that build the queries.

### HTTP routes

All POST, all in `web/routes/settings.py` (already guarded). The static `/settings/providers/active` route is declared before `/settings/providers/{provider}` so "active" is never read as a provider name.

| Route | Form fields | Success | Failure |
|---|---|---|---|
| `POST /settings/providers/active` | `provider` | 200 section/page, status "Active provider changed" | 404 unknown name; 422 not linked (`error-provider`) |
| `POST /settings/providers/{provider}` | `api_key`, `model` | 200, status "Saved" | 404 unknown; 422 no key (`error-api_key`) |
| `POST /settings/providers/{provider}/test` | `api_key`, `model` | 200, status "Valid" or the rejection text | 404 unknown; 422 no key |
| `POST /settings/providers/{provider}/delete` | none | 200, status "Removed" | 404 unknown |

HTMX requests get the `partials/ai_providers.html` partial and others get the full page, via the existing `_render_section`. Provider status is a result (200), as for Mealie in T003. Only a missing key or a bad input is 422.

### UI

- New `partials/ai_providers.html`: `<section id="ai-providers">` with heading "AI providers", `data-testid="active-provider"` text ("Active provider: Anthropic" or "No active provider"), a `role="status" data-testid="providers-status"` line for delete and active messages, an `error-provider` span, and one include of `partials/provider_section.html` per provider.
- New `partials/provider_section.html` (one provider, its own `<form>`, so it saves alone): `<h3>` display name; `api_key` input `type="password" autocomplete="off" value=""` (id `provider-<name>-api-key`); `model` input `type="text"` (id `provider-<name>-model`) with the stored model or the default; `data-testid="provider-<name>-key-masked"` "Saved key: ••••abcd" when linked; Save button; Test button (`formaction`/`hx-post` to `/test`); `role="status" data-testid="provider-<name>-status"`. When linked, two more small forms: "Make active" (`provider=<name>`, disabled and labelled "Active" when already active) and "Remove" (`/delete`). Every form uses `hx-target="#ai-providers"` and `hx-swap="outerHTML"`, so the whole block re-renders and the active label stays correct.
- `pages/settings.html` includes `partials/ai_providers.html` after the Mealie section.
- Initial `provider-<name>-status` text: "Not linked", "Key saved", or the unreadable-key message.
- Field errors use `data-testid="error-<field>"` (`error-api_key`, `error-provider`). The testid vocabulary only grows.

### Messages (`messages.py`, PRD wording where given)

`PROVIDER_VALID = "Valid"`, `PROVIDER_SAVED = "Saved"`, `PROVIDER_REMOVED = "Removed"`, `PROVIDER_NOT_LINKED = "Not linked"`, `PROVIDER_KEY_SAVED = "Key saved"`, `ACTIVE_PROVIDER_CHANGED = "Active provider changed"`, `ACTIVE_PROVIDER_NONE = "No active provider"`, `ACTIVE_PROVIDER_LABEL = "Active provider: {name}"`, `LINK_PROVIDER_FIRST = "Link {name} before making it active"`. The rejection text comes from `LlmAuthError`. Reused: `ENTER_API_KEY`, `STORED_KEY_UNREADABLE`.

### Service surface (`services/providers.py`)

```python
type FinderFactory = Callable[[str, str, str], RecipeUrlFinder]  # (provider, api_key, model)

@dataclass(frozen=True, slots=True)
class ProviderView:
    name: str; display_name: str; default_model: str; model: str   # model: stored or default
    masked_key: str | None; key_unreadable: bool; linked: bool; active: bool

@dataclass(frozen=True, slots=True)
class ProviderResult:
    ok: bool; message: str; key_missing: bool = False; saved: bool = False

class ProviderService:
    def __init__(self, session: Session, secret_key: str, finder_factory: FinderFactory) -> None
    def views(self) -> list[ProviderView]                  # registry order, no network
    def active_name(self) -> str | None
    def save(self, provider: str, api_key: str, model: str) -> ProviderResult
    def test(self, provider: str, api_key: str, model: str) -> ProviderResult
    def delete(self, provider: str) -> None
    def set_active(self, provider: str) -> ProviderResult   # ok=False when not linked
    def active_finder(self) -> RecipeUrlFinder | None
```

Unknown names raise `UnknownProviderError` (from the registry), which the routes turn into `HTTPException(404)`. Only `LlmError` is caught in `test`. No `except Exception`. The key never appears in a result, a log line or a `repr` (key fields use `field(repr=False)`).

### The seam

```python
@dataclass(frozen=True)
class Overrides:
    clock: Clock | None = None
    mealie_transport: httpx.BaseTransport | None = None
    finder_factory: FinderFactory | None = None
```

`create_app` sets `app.state.finder_factory = overrides.finder_factory or create_finder`. `web/deps.py` gains `get_provider_service` and `ProviderServiceDep`, reading `request.app.state.settings.secret_key` and `request.app.state.finder_factory`. `FinderFactory` lives in `services/providers.py`, which imports `clients.llm` (allowed: services → clients). `main.py` imports it from there.

## Approach

Mirror the T003 and T014 settings code. One service owns the table and the encryption, one router section, one partial family, and a repository for the queries.

1. **Model resolution.** The service resolves the model before calling the factory: `stored or spec.default_model`. The factory (the real `create_finder` or the test one) always gets a concrete string, so the fake records exactly what a real adapter would use, and "falls back to the default" is observable in tests.
2. **Save.** If `api_key` is non-blank, encrypt and store it. If it is blank and a row exists, keep the stored ciphertext (even an unreadable one, since changing the model needs no decryption). Otherwise return `key_missing`. The model is stripped; blank or equal to the default stores NULL. Save never calls `check_key`; Test is a separate button (task text and criterion 2). Save does not change the active provider.
3. **Test.** Resolve the key (typed, else stored, else `key_missing`, else unreadable message), build a finder through the factory, call `check_key()` once, map `LlmError` to `ProviderResult(False, exc.user_message)`. No commit, no write.
4. **Delete and active.** `delete` removes the row and clears `active_provider` if it matches, then commits. `set_active` needs a stored row, else `ok=False` with `LINK_PROVIDER_FIRST`.
5. **`active_finder`.** Read `active_provider`; no value, no row, or unreadable key gives `None`; else `finder_factory(name, key, model)`.
6. **Routes.** `_settings_context` gains a `providers: ProviderService` argument and returns a `providers` entry: `{"active_label", "status", "errors", "entries": [ {view fields, "status", "errors", "fields": {"model"}} ]}`. Per-provider status, errors and submitted model are filled only for the provider that was acted on. The existing handlers (`settings_page`, `_handle`, `save_planning`, `add_site`, `remove_site`) take `ProviderServiceDep` and pass it through, because a full-page render of any of them now includes this section. This is a mechanical change to signatures only. The new handlers follow the existing pattern: parse, one service call, render. The `api_key` and `model` fields are `Annotated[str, Form()] = ""`, so a missing field is not a 422 from FastAPI.
7. **Fake and fixtures.** `tests/fakes/fake_llm.py` drops `FakeLlmAuthError`, imports `LlmAuthError` and `PROVIDERS`, raises `LlmAuthError(display_name)` (falling back to the raw provider string when it is not in the registry), and records each `check_key` call in `key_checks: list[str]` (the key checked), so "exactly one" is assertable. `conftest.py`'s `app` fixture depends on `fake_finder` and passes a factory that sets `fake_finder.provider`, `.api_key` and `.model` and returns it.
8. **Default Anthropic model.** T011 QA flagged `claude-sonnet-4-5` as past end of life and said T013 or T017 should replace it before live calls. The factory has no key to confirm a replacement, T013 makes no live call (the test button runs `check_key`, a models list call that needs no model), and T020's notes track it. The constants stay unchanged. This is recorded as a follow-up in the Risks.

Files:
- new `src/mealie_manager/db/migrations/versions/0006_llm_providers.py`
- edit `src/mealie_manager/db/models.py`, `db/repositories.py`
- new `src/mealie_manager/services/providers.py`
- edit `src/mealie_manager/messages.py`, `main.py`, `web/deps.py`, `web/routes/settings.py`, `web/templates/pages/settings.html`
- new `src/mealie_manager/web/templates/partials/ai_providers.html`, `provider_section.html`
- edit `src/mealie_manager/web/static/app.css` only if the new section needs a rule (optional)
- edit `tests/fakes/fake_llm.py`, `tests/conftest.py`, `tests/unit/test_fake_llm.py`, `tests/integration/test_migrations.py`
- new `tests/integration/test_provider_service.py`, `tests/integration/test_provider_routes.py`

No new dependency.

## Slices

1. **Migration, model, repositories.** `0006`, `LlmProvider`, `LlmProviderRepository`, `set_active_provider`. Update `test_migrations.py`: `llm_providers` in `EXPECTED`, head version "0006" in the two tests that assert it, and a row-roundtrip check. This slice must pass the no-autogenerate-diff test.
2. **Fake and seam.** `fake_llm.py` raises the real error and records `key_checks`; update `test_fake_llm.py`. `Overrides.finder_factory`, `app.state.finder_factory`, `deps.get_provider_service`, `conftest.py` wiring. `ProviderService` skeleton with `FinderFactory`.
3. **Service.** `views`, `save`, `test`, `delete`, `set_active`, `active_finder` with `tests/integration/test_provider_service.py`, written first.
4. **Routes and templates.** Messages, the four routes, the two partials, the settings page include, and the thread-through of `ProviderServiceDep` into the existing handlers. `tests/integration/test_provider_routes.py`. Run the existing `test_settings_routes.py`, `test_site_rules_routes.py` and `test_plan_routes.py` to prove the signature change broke nothing.
5. **Acceptance check.** Remove the three skip markers locally, run `pytest tests/acceptance/test_f02_llm_providers.py -k "valid_key or invalid_key or saved_key"`, then restore the markers byte for byte (`git diff` on that file must be empty).
6. **Full run.** `factory/validate all`.

## Test Plan

Service tests use a real temp SQLite and a recording factory (no HTTP). Route tests use `authed_client` or `logged_in_client`, `fake_finder` and `bs4`/`Page` with `data-testid`.

| Criterion | Tests |
|---|---|
| 1 | `test_saved_key_is_masked_everywhere`: save `sk-secret-ABCD1234`, then GET `/settings` and the save, test, delete and active responses contain `••••1234` and never the full key; `caplog` at DEBUG has no key; key inputs have empty `value`; the stored column is not the plaintext and decrypts back. Short key (`abc`) renders `••••`. |
| 2 | Test with a typed key: `fake_finder.key_checks == [typed key]` and table row count unchanged. Blank key uses the stored one. Blank with nothing stored gives 422 `error-api_key` and zero `check_key` calls. Unreadable stored key (re-encrypt under another secret key via the settings service) gives the unreadable message at 200. Two Test presses give exactly two calls (one each). |
| 3 | `rejected_keys` yields "Anthropic rejected the API key" at 200 (and for `openai`: "OpenAI rejected the API key"); a fake raising `LlmUnavailableError` yields its text at 200; valid gives "Valid". |
| 4 | Save persists encrypted key and model; `gpt-x` is stored as is; blank model and a model equal to the default store NULL; GET shows the default in the model input when NULL and `gpt-x` when set; blank key keeps the stored key and updates the model; blank key with none stored gives 422 and no row; save made zero `check_key` calls; save does not change the active provider. |
| 5 | Set active for a linked provider shows the display name in `active-provider`; two providers, switch from one to the other; not linked gives 422 with `error-provider` and unchanged state; initial page says "No active provider". |
| 6 | Delete of the active provider clears `active_provider` (row and `active-provider` text); delete of an inactive provider leaves the active one; delete of an unlinked provider is 200. |
| 7 | Parametrised over `/settings/providers/nope`, `/nope/test`, `/nope/delete`, and `/active` with `provider=nope` (and an empty `provider`): 404, no row, no `check_key` call. |
| 8 | Guest POSTs to all four routes give 303 to `/login` or `/setup` and no write. |
| 9 | Service tests with the recording factory: no active gives `None`; active with stored `gpt-x` gives factory call `("openai", key, "gpt-x")`; active with NULL model gives the registry default; active name with no row gives `None`; unreadable stored key gives `None`. A deleted active provider gives `None`. |
| 10 | `test_fake_llm.py`: `check_key` and `find_recipe_urls` raise `LlmAuthError` with "Anthropic rejected the API key" for a rejected key and record nothing. An app test builds the app with and without `finder_factory`, and `app.state.finder_factory` is `create_finder` when absent. The factory records provider, model and key on the fake. HTMX partial (`HX-Request: true`) returns the partial without `<html>`; a non-HTMX request returns the full page. |
| 11 | Slice 5 run; `git diff -- tests/acceptance/test_f02_llm_providers.py` empty afterwards. |
| 12 | `factory/validate all`. |

Existing tests that must keep passing unchanged except as listed: `test_migrations.py` (EXPECTED and version asserts), `test_fake_llm.py`, and the settings, site and plan route tests.

## Risks

- **Signature churn in `routes/settings.py`.** Five existing handlers get a new dependency because every full-page render now includes the provider section. Mitigation: keyword-only `providers` argument and the slice-4 run of the existing route tests. If it gets unwieldy, bundling the services in one dependency object is the follow-up, not part of this task.
- **Shared `fake_finder` instance.** The factory mutates one fake per test, so a test that tests two providers sees only the last values. T017 needs call history, which `calls` already records with provider and model at call time, so the shape is sufficient. The test for two providers asserts on `calls`, not on the fake's last attributes.
- **No auto-activation.** A user who saves a key must press "Make active". It follows the task's separate "set active" and the `link_provider` helper (which activates explicitly). The cost is one click; the section label "Not active" and the Make-active button make it visible. If the product owner wants auto-activation of the first provider, it is a one-line change in `save`.
- **Stored default model.** Storing NULL when the submitted model equals the default means a future default bump flows to users who never chose a model. A user who deliberately picks the current default also follows later bumps. This is the intended meaning of "use the default".
- **`check_key` cost.** Anthropic's `check_key` may make a call that costs tokens (T011 decides). Not changed here; the Test button is user-initiated only, and Save never calls it.
- **Default Anthropic model past end of life** (T011 QA). Left for T017 or the T020 live run; the Test button does not use the model, so linking a key still works.
- **`active_provider` has no FK.** A manual DB edit could leave a dangling name; `active_finder` and `views` treat a missing row as "no active provider".
- **HTMX swap target.** All provider forms swap `#ai-providers`. A full-page fallback (no JS) works because the same context renders the page.

## Decisions

- One `ai_providers.html` section holding one `provider_section.html` per provider, all swapping `#ai-providers` — the task asks for a section per provider that saves alone, and the active label must update across all of them on change.
- Save does not call `check_key`; Test is a separate action — the task says testing writes nothing unless Save is pressed, and a provider outage must not block storing a key.
- A blank key on Save keeps the stored key and updates only the model — the key input is always empty on render, so editing the model alone would otherwise force re-entering the key.
- A blank model, or one equal to the provider default, is stored as NULL — it means "use the default", and the editable field shows the default, so the unchanged form must not freeze it.
- The service resolves the model before calling the factory, so the factory takes `(provider, api_key, model: str)` with a concrete model — the fake then records what a real adapter would use, and the default fallback is testable.
- Saving a key does not make the provider active; a separate "Make active" action does, and setting a provider with no key active is a 422 — matches the task's separate set-active action and the `link_provider` helper.
- A failed key check (rejected or unavailable) answers 200 with the message in the status element; only a missing key is 422 — as for Mealie in T003.
- Unknown provider names, including in the `provider` form field of `/active`, answer 404 — the task says so, and the registry already raises a typed error.
- Deleting an unlinked provider is a quiet 200 — deletion is idempotent, as for site rules (T014).
- `/settings/providers/active` is declared before `/settings/providers/{provider}` — otherwise the path variable swallows "active".
- `FakeLlmAuthError` is removed and the fake raises the real `LlmAuthError` with the registry display name — the task requires the real error, so the status text matches the PRD wording in tests.
- Added a `key_checks` list to `FakeUrlFinder` — "exactly one `check_key` call" needs a count, and `calls` records only `find_recipe_urls`.
- `active_finder()` returns `None` for an unreadable stored key or a missing row, without raising — T017 treats "no finder" as discovery off, and the settings page already tells the admin about the unreadable key.
- Default model constants stay unchanged — no key is available to confirm a replacement, and T020 owns the confirmation.
