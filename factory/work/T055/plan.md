# Task Plan — T055: Local start date and key characters

Task: T055
Run: RUN-2026-12-03-T055-PLAN
Date: 2026-12-03

## Goal

The plan form's default start date is tomorrow by the server's local date (the container's `TZ`),
not by the UTC date. An API key containing a non-ASCII character gets a readable message instead of
an HTTP 500, and no request is sent with it (PRD 006 C6 and C7, ADR-019).

## Acceptance Criteria

PRD acceptance tests turned on: **AT-046** (`tests/acceptance/test_f45_local_start_date.py`) and
**AT-047** (`tests/acceptance/test_f46_non_ascii_keys.py`).

1. With `TZ=Australia/Sydney` at 2026-12-03 21:00 UTC, `GET /` defaults `start` to `2026-12-05`.
   With `TZ=UTC` at the same instant it defaults to `2026-12-04`.
2. `SystemClock.now()` is still timezone-aware UTC. `SystemClock.today()` is the local date of
   `self.now()`, so it can be a day before or after the UTC date. `FixedClock` is unchanged.
3. The Dockerfile installs `tzdata`. The `mealie-manager` service in `docker-compose.yml` sets
   `TZ: ${TZ:-UTC}` with a comment above it.
4. Mealie Save and Test connection with a non-ASCII key, typed or stored (blank key field), answer
   below 500 with exactly `The API key contains characters a key can't have. Paste the key again.`
   in `mealie-status`. No `MealieClient` is built and no request is sent. Nothing is written. A
   non-HTMX Save keeps the typed URL in the form. The typed key is not in the response.
5. Check key, provider Save, opening Change model (GET) and Save on Change model (POST) with a
   non-ASCII key, typed or stored, show the same message. No adapter is built through either
   factory, no dropdown is shown, Save on the add form stays disabled, and the stored row does not
   change. A typed key is not in the response.
6. A non-ASCII key already stored never causes a 500 elsewhere: `MealieSettingsService.connection()`
   returns None (the app behaves as not connected), and `ProviderService.finder()` and
   `classifier()` return None without calling a factory.
7. `factory/validate all` passes.

## Design

**UI.** No template, style or `data-testid` change. The message goes through the existing failed
check paths:

- Mealie: `ConnectionResult(False, message)` with `key_missing=False`, so status 200, the message in
  `mealie-status` with `data-status="error"`; HTMX Test returns only the status wrapper.
- Provider: `ProviderResult(False, message)`, so status 200, the message in
  `provider-<name>-status` (not a field error).

**HTTP routes, data model.** No change. No migration.

**Integration contracts.** No new Mealie or LLM call. `FakeMealie` and the other fakes need no
change.

**New names.**

- `messages.py`: `KEY_BAD_CHARACTERS = "The API key contains characters a key can't have. Paste the key again."`
  (straight ASCII apostrophe, as in the acceptance test).
- `services/providers.py`: `class KeyCharactersError(LlmError)`, built like
  `StoredKeyUnreadableError`, carrying `KEY_BAD_CHARACTERS`.

## Approach

**Clock** (`src/mealie_manager/clock.py`):

```python
def today(self) -> date:
    return self.now().astimezone().date()
```

`astimezone()` with no argument converts to the process's local zone (`TZ`). Deriving from
`self.now()` is required: the acceptance test overrides only `now()`. Update the `SystemClock`
docstring (it says "in UTC"). The only `today()` caller is `web/routes/pages.py`, which needs no
change.

**Mealie key** (`src/mealie_manager/services/settings.py`):

- `_resolve_key`: obtain the key (typed, else decrypted stored) and then, for either source, raise
  `_KeyProblemError(ConnectionResult(False, KEY_BAD_CHARACTERS))` if `not key.isascii()`. `_check`
  already turns this into a result before `MealieClient` is built, and `save` writes nothing.
- `connection()`: after decrypting, return None if `not key.isascii()`. This covers
  `web/deps.get_mealie_client` and `services/plan_run.py`, which build clients from it. Extend its
  docstring.

**Provider key** (`src/mealie_manager/services/providers.py`):

- `_resolve_key`: after obtaining the key (stripped typed, else decrypted stored), raise
  `KeyCharactersError` if `not key.isascii()`. `check_key` resolves before calling
  `_finder_factory`, so `link`, `change_model`, `choices_for_stored` and the routes are all covered;
  their `except LlmError` handlers already show `user_message`.
- `_resolve()` (used by `finder()` and `classifier()`): return None if the decrypted key is not
  ASCII, as for an unreadable key.

No change in `web/`: `routes/settings.py` already handles both result types. The check is
`str.isascii()` only; do not catch `UnicodeEncodeError` (rejected in ADR-019).

**Packaging.**

- `Dockerfile`, before `WORKDIR /app`:
  `RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*`.
  It runs as root, before `USER app`. The first line stays `FROM python:3.12-slim`.
- `docker-compose.yml`, under `mealie-manager.environment` only:
  a comment such as `# Time zone for "today" (the default start date), e.g. Australia/Sydney.`
  followed by `TZ: ${TZ:-UTC}`.

## Slices

1. **Clock.** Change `clock.py`, update `tests/unit/test_clock.py`, remove the skip marker in
   `test_f45_local_start_date.py`.
2. **Packaging.** Dockerfile, `docker-compose.yml`, and the new test in
   `tests/unit/test_packaging.py`.
3. **Mealie key.** Message constant, `services/settings.py` (both places), integration tests.
4. **Provider key.** `KeyCharactersError`, `services/providers.py` (both places), integration
   tests, remove the three skip markers in `test_f46_non_ascii_keys.py`.
5. Run `factory/validate all`.

In both acceptance files remove only the `@pytest.mark.skip` lines.

## Test Plan

| Criterion | Tests |
|---|---|
| 1 | `test_f45_default_start_follows_the_local_date` (Sydney and UTC) |
| 2 | `tests/unit/test_clock.py` |
| 3 | `tests/unit/test_packaging.py` |
| 4 | `test_f46_mealie_key_is_refused_before_any_request` (both routes); integration |
| 5 | `test_f46_provider_key_is_refused_before_any_request`, `test_f46_change_model_refuses_a_stored_non_ascii_key`; integration |
| 6 | integration |
| 7 | `factory/validate all` |

**Unit, clock.** In `test_system_clock_is_aware_utc`, drop the assumption that `today()` is never
before the UTC date: allow the UTC date minus one, the same, or plus one, taking `now()` before and
reading `today()` after. Add a parametrised test with a `SystemClock` subclass whose `now()` is
fixed at 2026-12-03 21:00 UTC (`Australia/Sydney` gives 12-04; `UTC` gives 12-03), plus an instant
at 2026-12-03 03:00 UTC with `America/Los_Angeles` giving 12-02. Also assert `now()` is unchanged.
Set `TZ` with `monkeypatch`, call `time.tzset()`, and restore both afterwards (same shape as the
`set_tz` fixture in the f45 test: `tzset()` after the monkeypatch context exits).

**Unit, packaging.** One test: the Dockerfile has an `apt-get install` line naming `tzdata`, placed
before `USER app`; `docker-compose.yml` contains `TZ: ${TZ:-UTC}` with a `#` comment line directly
above it.

**Integration, Mealie** (`tests/integration/test_settings_routes.py`). Build the bad key with
`chr(0x201D)` so the source stays unambiguous. Store it with
`SettingsRepository.set_mealie_connection(fake_mealie.base_url, encrypt(secret_key, bad))` and
commit. Compare `len(fake_mealie.requests)` before and after.

- Save (URL, blank key) with the stored bad key: message, no request, stored ciphertext unchanged.
- Test connection with a blank key and the stored bad key, both as the card's empty-body HTMX post
  and with a URL: message, no request.
- Typed bad key on Save over a good saved connection: stored ciphertext unchanged, key not echoed.
  Typed bad key on HTMX Test returns the status wrapper only.
- Unauthenticated redirects for these routes are already covered; no new route.
- Criterion 6: with the stored bad key, `connection()` is None and `POST /plans` with valid fields
  answers below 500 with no Mealie request.

**Integration, providers** (`test_provider_service.py`, `test_provider_routes.py`).

- `check_key` with a typed and with a stored bad key raises `KeyCharactersError`; the factory
  records no call.
- `link` with a typed bad key, and with a blank key over a stored bad key, writes nothing.
- Save on Change model (`POST /settings/providers/{provider}/model`) with a stored bad key: message,
  status below 500, `chosen_model` unchanged, no new key check.
- `finder()` and `classifier()` return None for a stored bad key with a chosen model, with no
  factory call.

## Risks

- A time zone left changed would affect later tests; every test that sets `TZ` must call
  `time.tzset()` again after restoring the environment.
- `docker build` is not run by `factory/validate`; CI's docker job is what proves the `apt-get`
  line builds.
- The provider card still shows the mask of a stored bad key (last 4 characters), which may include
  the bad character. This is the normal masked display, not an echo of the key.
- `isascii()` allows ASCII control characters. PRD C7 covers non-ASCII only; not handled here.

## Decisions

- A stored non-ASCII Mealie key makes `connection()` return None — the plan pages and the run thread
  build clients from it, and treating it like an unreadable key avoids a 500 there.
- A stored non-ASCII provider key makes `finder()` and `classifier()` return None — same treatment
  as an unreadable key; Check key and Change model show the message.
- The message is shown in the status line, not as an `api_key` field error, with status 200 —
  ADR-019 calls it an ordinary failed check and the acceptance tests read the status line.
- The settings page's initial status for a stored non-ASCII key is unchanged — the PRD asks for the
  message when the key is checked or used from Settings, not on page load.
