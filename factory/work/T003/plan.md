# T003 Plan: Mealie connection settings

Run: RUN-2026-11-30-T003-PLAN. Task base commit: aa45294. Task: `factory/backlog/tasks/T003-mealie-connection-settings.md` (Epic E2, Milestone M1, depends on T002).

## Goal

The user enters the Mealie base URL and API key on the Settings page, tests the connection, and saves it only when the test succeeds (PRD feature 1). A test shows "Connected" with the Mealie version and the recipe count, "Mealie rejected the API key (401)", or "Could not reach Mealie at <url>". The API key is encrypted at rest with a key derived from `MEALIE_MANAGER_SECRET_KEY`, shown only as `••••` plus its last 4 characters, and never logged. A stored key that can no longer be decrypted shows a clear message and not a crash. This task also delivers the `MealieClient` connection methods with their `FakeMealie` handlers, the `logged_in_client` fixture, and the contract-test harness.

## Acceptance Criteria

Refined from the task. Scope is unchanged: no recipe listing and no LLM providers.

1. AT-001: the three `@pytest.mark.skip(reason="pending: F01 Mealie connection")` lines in `tests/acceptance/test_f01_mealie_connection.py` are deleted and nothing else in the file changes. All three pass.
2. `POST /settings/mealie/test` with a valid URL and key responds 200 and renders `data-testid="mealie-status"` with "Connected", the version string exactly as Mealie reports it (for example `v2.8.0`) and the recipe count (for example `Connected — Mealie v2.8.0, 2 recipes`; the version is not given a second `v`). The test writes nothing to the database.
3. A 401 or 403 from Mealie renders "Mealie rejected the API key (401)" in `mealie-status`. A connect error, DNS failure or timeout renders "Could not reach Mealie at <url>", where `<url>` is the normalised URL the user entered. A Mealie whose major version is below 2 renders "Mealie v2 or later is required (found <v>)". Any other failure renders "Mealie returned an error (<status>)". None of these paths raises a 500.
4. `POST /settings/mealie` runs the same test first. It persists `mealie_base_url` and `mealie_api_key_enc` only when the test succeeds. A failed test leaves the stored values exactly as they were, including the case where a connection was already saved.
5. After a successful save, `GET /settings` shows the saved base URL in `input[name=base_url]` and the masked key (`••••` plus the last 4 characters) in `data-testid="mealie-key-masked"`. The `api_key` input is `type="password"` and always renders empty. The full key appears in no response body, no log record, and not in the database in plaintext (the column holds a Fernet token).
6. A blank `api_key` field with a saved, readable key means "use the stored key". This lets the user change only the URL, or re-test, without retyping the key.
7. If the stored key cannot be decrypted (the secret changed), `GET /settings` and any action that needs the stored key render "Stored key can't be read (secret key changed) — enter it again" in `mealie-status`. The page returns 200 and entering a new key works.
8. Field validation responds 422 and re-renders the section with the message in `data-testid="error-base_url"` or `data-testid="error-api_key"`. A blank URL gives "Enter the Mealie URL". A URL that does not start with `http://` or `https://` gives "Enter a URL starting with http:// or https://". A blank key, when no readable key is saved, gives "Enter the API key". No request is made to Mealie in these cases.
9. Both routes are guarded by `require_login` (redirect to `/login` with no session), and they work for HTMX requests (partial) and plain form posts (full page), in both cases with status 200 after a connection result.
10. `FakeMealie` handles `GET /api/recipes` with `perPage=1` and returns Mealie's pagination envelope. `MealieClient.about()` and `recipe_count()` have unit tests against the fake and a contract test.
11. `tests/conftest.py` has `logged_in_client`: `authed_client` plus the Mealie connection saved against `fake_mealie`, saved through `POST /settings/mealie`.
12. `tests/contract/conftest.py` follows the testing standard (skip, or fail with `MEALIE_TEST_REQUIRED=1`, when `MEALIE_TEST_URL` is unset; default admin login; API token; cleanup). The contract test file for the connection methods collects cleanly and skips without `MEALIE_TEST_URL`.
13. `factory/validate all` passes.

PRD acceptance tests turned on: AT-001 (`test_f01_mealie_connection.py`, all three).

## Design

### UI

`pages/settings.html` extends `base.html`, keeps its `<h1>Settings</h1>`, and includes `partials/mealie_settings.html`. Later tasks add their own partials below it. The partial is a `<section id="mealie-settings">` holding one form and the status:

- `<form method="post" action="/settings/mealie" hx-post="/settings/mealie" hx-target="#mealie-settings" hx-swap="outerHTML">`.
- `<label for="mealie-base-url">` plus `<input id="mealie-base-url" name="base_url" type="url" value="<saved or entered url>">`.
- `<label for="mealie-api-key">` plus `<input id="mealie-api-key" name="api_key" type="password" autocomplete="off" value="">`, always empty. Under it, when a key is saved, `<p data-testid="mealie-key-masked">Saved key: ••••abcd</p>`. A key of 4 characters or fewer is shown as `••••` only, so a short key is not fully revealed.
- Two submit buttons: `<button type="submit">Save</button>`, and `<button type="submit" formaction="/settings/mealie/test" hx-post="/settings/mealie/test">Test connection</button>`.
- `<p role="status" data-testid="mealie-status">` is always rendered. Its text is the last action's result. When the page is first loaded it says "No Mealie connection saved", or "Connection saved" when a URL is stored. It never contains "Connected" on a plain GET, because the page makes no network call (the F01 test asserts a rejected key leaves no "Connected" on `GET /settings`). The text "Stored key can't be read (secret key changed) — enter it again" replaces it when the stored key is unreadable.
- Field errors: `<p role="alert" data-testid="error-base_url">` and `error-api_key`, rendered only on a 422.
- Success text after a save is "Connected — Mealie v2.8.0, 2 recipes. Saved." The test-only success text is "Connected — Mealie v2.8.0, 2 recipes".

On a failed save the form is re-rendered with the entered URL and an empty key input.

### HTTP routes

| Method and path | Access | Behaviour |
|---|---|---|
| `GET /settings` | guarded | Full page, Mealie section reflects saved state (no network call). |
| `POST /settings/mealie/test` | guarded | Validate, then test with the submitted values (blank key means stored key). Writes nothing. 200 with the status; 422 on invalid fields. |
| `POST /settings/mealie` | guarded | Validate, test, and save only on success. 200 with the status; 422 on invalid fields. |

Both POSTs respond 200 and not 303, for plain and HTMX requests alike. The acceptance tests read `mealie-status` from the POST response, and `TestClient` follows redirects, so a 303 would lose the message. An HTMX request (`HX-Request: true`) gets the partial. A plain post gets the full settings page. This is a deliberate exception to the design standard's "303 (full page)" wording, and it is recorded under Decisions.

Form fields: `base_url`, `api_key` (snake_case; fixed by the acceptance helpers).

### Data model

No schema change and no migration. `app_settings.mealie_base_url` and `mealie_api_key_enc` exist since 0001. The base URL is stored normalised: trimmed, with trailing slashes removed, and the scheme and host lower-cased by `httpx.URL`. The path is kept, to support Mealie behind a sub-path.

### Integration contract (`clients/mealie.py`)

```python
class MealieError(Exception): ...                       # base, has user_message
class MealieAuthError(MealieError)                      # 401/403 -> "Mealie rejected the API key (401)"
class MealieUnreachableError(MealieError)               # connect/DNS/timeout -> "Could not reach Mealie at <url>"
class MealieVersionError(MealieError)                   # major < 2 -> "Mealie v2 or later is required (found <v>)"
class MealieApiError(MealieError)                       # status, detail -> "Mealie returned an error (<status>)"

class MealieClient:
    def __init__(self, base_url: str, api_key: str, transport: httpx.BaseTransport | None = None) -> None
    def about(self) -> MealieAbout                      # GET /api/app/about
    def recipe_count(self) -> int                       # GET /api/recipes?perPage=1 -> "total"
    def close(self) -> None  # also context manager
```

`MealieAbout(version: str)` is a frozen, slotted dataclass in `domain/models.py`. The `domain` model holds the raw version string. A pure helper `major_version(version: str) -> int | None` (`"v2.8.0"` gives 2, `"2.8.0"` gives 2, unparseable gives `None`) lives in `domain/models.py`, or in a small `domain/versions.py`. An unparseable version is accepted, because Mealie nightly and beta builds report odd strings and the PRD wants no false rejection.

Client behaviour:

- `httpx.Client(base_url=..., headers={"Authorization": f"Bearer {key}"}, timeout=httpx.Timeout(10.0), transport=transport)`.
- Idempotent GETs retry once on `httpx.ConnectError` and on 502, 503 and 504. `httpx.TransportError` and `httpx.TimeoutException` after the retry become `MealieUnreachableError(url)` with `raise ... from exc`.
- 401 or 403 gives `MealieAuthError`. Other non-2xx gives `MealieApiError(status, detail)`. A 2xx body that is not JSON, or lacks `version` or `total`, gives `MealieApiError`.
- The camelCase and `total`/`perPage` JSON shapes stay inside this file.
- `recipe_count()` sends `GET /api/recipes?page=1&perPage=1` and reads `total`.
- The key is never put in an exception message or a log line. `httpx` error text carries no headers, and `MealieUnreachableError` carries only the URL.

### Secrets API (`security.py`)

```python
class SecretUnreadableError(Exception): ...
def encrypt(secret_key: str, plaintext: str) -> str
def decrypt(secret_key: str, token: str) -> str       # InvalidToken -> SecretUnreadableError
def mask(plaintext: str) -> str                       # "••••" + last 4; "••••" alone if len <= 4
```

The Fernet key is `base64.urlsafe_b64encode(derive_key(secret_key, FERNET_INFO))` (32 bytes, as `derive_key` already supports). `encrypt` and `decrypt` take `secret_key` explicitly so there is no module-level singleton, which the coding standard bans. This differs from ADR-004's one-argument signature in form only and is recorded under Decisions.

## Approach

Layering follows ADR-002: web → services → (clients, db). Handlers parse the form, make one service call, and render.

Dependency: `uv add cryptography`. ADR-001 lists it (Fernet + HKDF) and ADR-004 requires Fernet. HKDF stays the stdlib implementation from T002. Commit `uv.lock`.

Files:

- `src/mealie_manager/security.py`: add `SecretUnreadableError`, `encrypt`, `decrypt`, `mask`.
- `src/mealie_manager/domain/models.py`: add `MealieAbout` and `major_version`.
- `src/mealie_manager/clients/__init__.py`, `clients/mealie.py` (new): errors and `MealieClient`.
- `src/mealie_manager/db/repositories.py`: `SettingsRepository.set_mealie_connection(base_url, api_key_enc)` (an `UPDATE` on row 1). `get()` already exists, so no read-side change.
- `src/mealie_manager/services/settings.py` (new): `MealieSettingsService(session, secret_key, transport)`.
  - `view() -> MealieSettingsView`: frozen dataclass of `base_url: str`, `masked_key: str | None`, `key_unreadable: bool`. Decrypting to compute the mask is the only decrypt on a GET.
  - `test(base_url, api_key) -> ConnectionResult` and `save(base_url, api_key) -> ConnectionResult`. `ConnectionResult` has `ok: bool`, `message: str`, `saved: bool`. `save` calls the same private `_check` and calls the repository, then `session.commit()`, only when `ok`.
  - `_resolve_key(api_key)`: a non-blank submitted key is used as it is. A blank key decrypts the stored key, and raises a typed `MealieKeyMissing` or maps `SecretUnreadableError` to the unreadable message when there is none or it cannot be read.
  - It builds `MealieClient(url, key, transport)` in a `with` block. `MealieError` subclasses are converted to `ConnectionResult(ok=False, message=exc.user_message)`. The message strings are in `web/messages.py` and the exceptions' `user_message` reads from them (client-layer message text may be defined once in `clients/mealie.py` and re-exported). The one string that has no exception is the unreadable-key message, which is `STORED_KEY_UNREADABLE` in `web/messages.py` and is also the text of `SecretUnreadableError.user_message`.
- `src/mealie_manager/web/messages.py`: `MEALIE_CONNECTED`, `MEALIE_REJECTED_KEY`, `MEALIE_UNREACHABLE`, `MEALIE_VERSION_TOO_OLD`, `MEALIE_API_ERROR`, `STORED_KEY_UNREADABLE`, `ENTER_MEALIE_URL`, `URL_MUST_BE_HTTP`, `ENTER_API_KEY`, `NO_CONNECTION_SAVED`, `CONNECTION_SAVED`.
- `src/mealie_manager/web/forms.py`: `MealieForm(base_url, api_key)` Pydantic model. A validator strips the URL, rejects blank and non-http(s) schemes with the messages above, and normalises with `rstrip("/")`. `api_key` is stripped. Blank `api_key` is allowed here, because the service decides whether a stored key can stand in (criterion 6). The route maps a "blank key and no readable stored key" outcome to a 422 `error-api_key` through the service's typed result. Extend `field_errors` to map the new error types (`mealie_url_required`, `mealie_url_scheme`).
- `src/mealie_manager/web/deps.py`: `get_mealie_settings_service(db, request)` reads `request.app.state.settings.secret_key` and `request.app.state.mealie_transport`. Expose as `MealieSettingsDep`.
- `src/mealie_manager/web/routes/settings.py` (new, guarded router): `GET /settings`, `POST /settings/mealie`, `POST /settings/mealie/test`. Remove the placeholder `/settings` handler from `routes/pages.py`, and add the new router to `GUARDED_ROUTERS` in `main.py`, so there is exactly one `/settings` handler. A helper `_render_section(request, ...)` returns the partial when `HX-Request` is `true` and the full page otherwise. Later tasks will extend the settings context here, so the page context is built by one `_settings_context()` function.
- `src/mealie_manager/web/templates/pages/settings.html` and `partials/mealie_settings.html`. Minimal styles in `static/app.css` only if needed.
- `tests/fakes/fake_mealie.py`: add the `("GET", "/api/recipes")` handler. Response: `{"page": 1, "per_page": N, "total": len(recipes), "total_pages": ..., "items": [...first N as {"id","slug","name"}...]}`. Honour `perPage` and `page` for pagination. Update the module docstring.
- `tests/unit/test_fake_mealie.py`: `test_unknown_endpoint_raises_unexpected_request` currently uses `GET /api/recipes`, which is now known. Change it to another unregistered path (`/api/households/mealplans`). This is the only edit to an existing test, and it is needed because the path is no longer unknown.
- `tests/conftest.py`: add `logged_in_client`.
- `tests/contract/__init__.py`, `tests/contract/conftest.py`, `tests/contract/test_mealie_connection.py` (new).
- `tests/acceptance/test_f01_mealie_connection.py`: delete the three skip markers only.

Dependencies of the pending-test contract: the helpers' `Page.named("input", "base_url")` reads `value` attributes. The `base_url` input must therefore be rendered with `value=""` or no `value` attribute when nothing is saved, and the saved URL when one is.

## Slices

1. **Dependency and secrets.** `uv add cryptography`. Add `encrypt`, `decrypt`, `mask`, `SecretUnreadableError` to `security.py`, with unit tests.
2. **Domain and client.** `MealieAbout`, `major_version`; `clients/mealie.py` with errors and `MealieClient`. Add the `GET /api/recipes` handler to `FakeMealie` and fix the one unit test that used that path. Add `tests/unit/test_mealie_client.py` and `tests/unit/test_fake_mealie.py` cases.
3. **Persistence and service.** `SettingsRepository.set_mealie_connection`, `services/settings.py`, and `tests/integration/test_settings_service.py` on a temp SQLite.
4. **Forms and messages.** `MealieForm`, `field_errors` extension, message constants, and `tests/unit/test_forms.py` additions.
5. **Routes and templates.** `routes/settings.py`, the dependency, the settings page and partial, removal of the placeholder handler, and router registration.
6. **Fixtures and acceptance.** Add `logged_in_client`, delete the three skip markers, and run the F01 file.
7. **Integration tests** in `tests/integration/test_settings_routes.py`.
8. **Contract harness and test.** `tests/contract/conftest.py` and `test_mealie_connection.py`.
9. `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1 | `tests/acceptance/test_f01_mealie_connection.py`, all three tests enabled |
| 5 (part), 7 | `tests/unit/test_security.py`: `encrypt` then `decrypt` round-trips; the token is not the plaintext and differs per call; `decrypt` with a different secret key raises `SecretUnreadableError`; a corrupt token raises it too; `mask("abcdef1234")` is `••••1234`; `mask` of 4 or fewer characters is `••••`; `mask("")` is `••••`. |
| 2, 3, 10 | `tests/unit/test_mealie_client.py` (client wired to `FakeMealie.transport`): `about()` returns the version; `recipe_count()` returns 0 for an empty library and the count for 2 and for 150 recipes (so pagination `total` and not `len(items)` is used); a wrong key raises `MealieAuthError`; a 403 also does; a foreign host raises `MealieUnreachableError` whose message is "Could not reach Mealie at <url>"; a handler returning 500 raises `MealieApiError` with the status; a malformed body raises `MealieApiError`; a 503 followed by 200 succeeds (one retry) and 503 twice fails; a `ReadTimeout` becomes `MealieUnreachableError`; the `Authorization` header is `Bearer <key>`; a POST is never retried. `major_version` cases: `v2.8.0`, `2.8.0`, `v10.0.0`, `v1.12.0`, `nightly`, empty string. Version below 2 gives `MealieVersionError` from the service check. |
| 4, 6 | `tests/integration/test_settings_service.py`: a successful `save` stores the base URL and an encrypted token that decrypts to the key. A failed `save` (401, unreachable, old major version) leaves the previous values untouched, and leaves a fresh database with `NULL` values. `test` never writes. A blank key with a saved key re-uses it (the fake sees the stored key in the `Authorization` header). A blank key with nothing saved gives the "Enter the API key" outcome and makes no request (`fake_mealie.requests` is empty). |
| 5 | `tests/integration/test_settings_routes.py`: after a save, `GET /settings` has the saved URL in `input[name=base_url]`, `mealie-key-masked` is `Saved key: ••••` plus the last 4, `api_key` input has `type="password"` and no value, and the full fake key is in no response body. With `caplog` at DEBUG, the full key is in no log record during test, save and the page load. The raw `mealie_api_key_enc` column does not contain the key. |
| 2, 3, 4 | Same file: `POST /settings/mealie/test` success text contains `Connected`, `v2.8.0` and the count; no row changes. `POST /settings/mealie` success saves; 401 and unreachable show the exact PRD text and save nothing, including when a connection was saved before (stored URL and token unchanged). A fake with version `v1.12.0` shows "Mealie v2 or later is required (found v1.12.0)". A 500 from the fake shows "Mealie returned an error (500)". A URL with trailing slash is saved without it and the request goes to the right host. |
| 7 | Same file: save a key, then rebuild the app with a different secret key over the same data dir; `GET /settings` returns 200 with the unreadable message in `mealie-status`; `POST /settings/mealie/test` with a blank key shows the same message; a new key then saves successfully. |
| 8 | Same file: blank URL, `ftp://x`, and blank key with nothing saved each give 422 with the exact `error-base_url` or `error-api_key` text and no request in `fake_mealie.requests`. `tests/unit/test_forms.py` covers the `MealieForm` messages and the URL normalisation. |
| 9 | Same file: both POSTs without a session redirect (303) to `/login`; with `HX-Request: true` the response has no `<html>` (it is the partial, `id="mealie-settings"` present); without it the full page with the nav. The structural route test from T002 (`test_auth_routes.py`) still passes, which proves the new router is guarded. |
| 11 | `logged_in_client` is used by `test_logged_in_client_has_saved_connection` (`GET /settings` shows the fake's base URL and a masked key). |
| 12 | `tests/contract/test_mealie_connection.py` (`@pytest.mark.contract`): `about()` returns a version whose major is 2 or higher; `recipe_count()` is an int `>= 0` and equals the count after creating nothing (counts are compared before and after a fixture-created recipe if the conftest has a creator, otherwise just `>= 0`); a bad key raises `MealieAuthError`; an unroutable URL raises `MealieUnreachableError`. The harness itself: `tests/contract/conftest.py` skips or fails according to `MEALIE_TEST_REQUIRED` (unit-tested in `tests/unit/test_contract_gate.py` by calling its helper function with an env mapping, so the gate logic is verified without a real Mealie). Without `MEALIE_TEST_URL`, `factory/validate test` shows the contract tests as skipped. |
| 13 | `factory/validate all` (lint, mypy strict including tests, pytest). |

All tests use `FixedClock`, the `app` fixture, a temp DB per test and the fakes. No test makes a real network call.

## Risks

- **The F01 test for an invalid key reads `GET /settings` after a failed save.** If the page rendered a live "Connected" status, or the failed save persisted anything, the test would fail. The GET path makes no network call and the status text never says "Connected" without a fresh test.
- **`TestClient` follows redirects.** A 303 after POST would hide the status message. The POSTs respond 200 directly (criterion 9). Build must not "fix" this to match the design standard's 303 wording.
- **Changed existing test.** `test_fake_mealie.py::test_unknown_endpoint_raises_unexpected_request` used `/api/recipes` as the unknown path. QA should see this as a required edit, not a weakening.
- **Mealie's real response shapes.** The `/api/app/about` `version` field and the `/api/recipes` `total` key are taken from ADR-005 and cannot be checked here. The contract test is the proof. If the pinned Mealie differs, fix both the client and the fake in the same change.
- **Mealie permissions.** An API token that cannot list recipes would give a 403 on `recipe_count()` and be reported as "rejected the API key (401)", with the status code in the text fixed to 401 by the PRD. Accepted: the PRD wording is fixed, and a token that cannot read recipes is unusable for this app anyway.
- **Secret change test.** Building a second app over the same `data_dir` runs migrations again; this is safe because Alembic is idempotent at head.
- **`cryptography` build.** It ships wheels for Python 3.12 on the supported platforms. `uv lock` must be committed or `uv sync --locked` fails.
- **mypy strict.** `cryptography.fernet` and `httpx` are typed. The `SettingsRepository.rowcount` ignore pattern already exists and is not needed for the new `UPDATE`.
- **Contract cleanup cannot run here.** There is no pinned Mealie in this environment, so the conftest's login and cleanup code is not exercised. It is kept small and follows the endpoints in ADR-005. The first CI run with Mealie is its real test.
- **Mealie behind a sub-path or with a trailing slash.** The base URL keeps its path and loses only trailing slashes; `httpx.Client(base_url=...)` merges request paths relative to it, so the client uses paths without a leading slash issue. Build must check `https://host/mealie` produces `https://host/mealie/api/app/about` in a unit test.

## Decisions

- Connection results (success or failure) respond 200, and only invalid fields respond 422 — a failed connection is a result the user asked for, not a malformed request, and 422 on 401 would confuse HTMX swapping defaults.
- Both settings POSTs render in place (partial for HTMX, full page otherwise) and do not redirect — the acceptance tests read `mealie-status` from the POST response and `TestClient` follows redirects.
- `GET /settings` makes no call to Mealie and shows "No Mealie connection saved" or "Connection saved" — page loads stay fast and offline-safe, and the F01 test forbids a stale "Connected" there.
- A blank `api_key` means "use the stored key" when one is readable — key inputs always render empty (design standard), so otherwise the user could not change the URL or re-test without retyping.
- `encrypt` and `decrypt` take `secret_key` as the first argument — the coding standard bans module-level singletons, and ADR-004's one-argument form would need hidden global state.
- The Fernet key is `urlsafe_b64encode(derive_key(secret, FERNET_INFO))` and HKDF stays in stdlib — T002 already built `derive_key`, and `cryptography` is added only for Fernet.
- `mask` returns `••••` alone for keys of 4 characters or fewer — showing the last 4 of a 4-character key would reveal all of it.
- A Mealie whose version cannot be parsed is accepted, and only a parsed major below 2 is rejected — nightly and beta builds report unusual strings, and ADR-005 only rejects major < 2.
- The version is shown as Mealie reports it, with no added `v` — real Mealie versions already start with `v`, and the fake reports `v2.8.0`.
- Other Mealie failures show "Mealie returned an error (<status>)" — the PRD is silent, and ADR-005 requires `MealieApiError` to map to a message.
- 403 from Mealie is treated as a rejected key and shown with the fixed PRD text "(401)" — ADR-005 maps 401/403 to `MealieAuthError` and the PRD gives one string.
- Validation messages are "Enter the Mealie URL", "Enter a URL starting with http:// or https://" and "Enter the API key" — the PRD gives no wording; these are short and match the style of the T002 messages.
- The stored base URL is normalised by trimming whitespace and trailing slashes and keeping any path — supports Mealie behind a sub-path and makes "https://x/" and "https://x" the same setting.
- The contract `conftest` cleanup snapshots ids before each test and deletes only newly created recipes, meal plans and shopping lists — it never deletes pre-existing data, and later tasks reuse it unchanged.
- `tests/unit/test_fake_mealie.py` changes its "unknown endpoint" path from `/api/recipes` to `/api/households/mealplans` — `/api/recipes` is now a known endpoint, and a still-unregistered path keeps the test's intent.
- Add `cryptography` with `uv add` — ADR-001 lists it and ADR-004 requires Fernet.
