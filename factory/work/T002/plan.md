# T002 Plan: Admin password and session

Run: RUN-2026-11-30-T002-PLAN. Task base commit: 12e9536. Task: `factory/backlog/tasks/T002-admin-password-and-session.md` (Epic E1, Milestone M1, depends on T001).

## Goal

A first-run admin password, login, logout and a session guard (PRD feature 11). On a fresh install every guarded route sends the user to `/setup`. Once a password exists, every guarded route sends an unauthenticated user to `/login`. Public routes are `/setup`, `/login`, `POST /logout`, `/static/*` and `/healthz`. The password is stored only as an argon2id hash and is never logged. The session is a signed `HttpOnly` cookie whose key is derived from `MEALIE_MANAGER_SECRET_KEY`. The Origin/Referer CSRF check from ADR-008 is included, because T001 QA assigned it to this task.

## Acceptance Criteria

Refined from the task. Task scope is unchanged.

1. AT-007: the six `@pytest.mark.skip(reason="pending: F11 admin password")` lines in `tests/acceptance/test_f11_admin_password.py` are deleted and nothing else in the file changes. All six tests pass.
2. `GET /setup` on a fresh install renders the text "Set admin password" and a form with fields `password` and `password_confirm`. `GET /` on a fresh install redirects (303) to `/setup`, so a followed redirect shows that page.
3. `POST /setup` with matching, non-empty passwords stores an argon2id hash (`$argon2id$...`) in `app_settings.admin_password_hash`, never the plaintext. It also logs the user in and responds 303 to `/`.
4. `POST /setup` with an empty password or a mismatch responds 422, re-renders the form, and stores nothing. The messages are `Enter a password` in `data-testid="error-password"` and `Passwords don't match` in `data-testid="error-password_confirm"`.
5. `GET/POST /setup` once a password exists responds 303 to `/login` and never changes the stored hash.
6. `GET/POST /login` before a password exists responds 303 to `/setup`.
7. A wrong or empty password on `POST /login` responds 200 and re-renders the login page. `data-testid="login-error"` has the text `Incorrect password` and no session cookie is set. The correct password responds 303 to `/` and sets the cookie.
8. The cookie is named `mm_session` and has `HttpOnly`, `SameSite=Strict`, no `Secure`, and `Max-Age` of 30 days. Its content is `{"auth": true, "v": <password_version>}`, signed with a key from HKDF-SHA256 with info `mealie-manager/session`. A tampered cookie, or one whose `v` differs from the stored `password_version`, counts as no session.
9. `POST /logout` clears the session and responds 303 to `/login`. The next guarded request redirects to `/login`.
10. Every non-public route redirects (303) to `/login` without a session. Examples are `/`, `/settings` and `/plans/1`. For HTMX requests (`HX-Request: true`) the response is 204 with `HX-Redirect: /login`, or `/setup` before a password exists. A structural test proves that every route not on the public list carries the `require_login` dependency, so later tasks cannot forget it.
11. A logged-in user gets 200 from `GET /` and `GET /settings` (placeholder pages that extend `base.html`) and 404 from `GET /plans/{id}` (placeholder; no plans exist yet). The nav (Plan, Settings, Log out) appears on those pages and not on `setup` and `login`.
12. State-changing requests (POST, PUT, PATCH, DELETE) whose `Origin` (or, if absent, `Referer`) host differs from the request `Host` get 403. Requests with neither header are allowed.
13. Nothing logs the password or hash. A test captures logs at DEBUG during setup and login and asserts the password is absent.
14. `authed_client` exists in `tests/conftest.py`: password set and logged in through the routes, Mealie not connected.
15. `factory/validate all` passes.

PRD acceptance tests turned on: AT-007 (`test_f11_admin_password.py`, all six).

## Design

### UI

- `pages/setup.html`: `<h1>Set admin password</h1>` and a `<form method="post" action="/setup">` with `<label for>` plus `type="password"` inputs `password` and `password_confirm`. Field errors sit in `<p role="alert" data-testid="error-<field>">`. Inputs render empty, including after a 422.
- `pages/login.html`: `<h1>Log in</h1>` and a form with `password`. The error is `<p role="alert" data-testid="login-error">Incorrect password</p>`, rendered only on failure.
- `pages/plan_new.html` and `pages/settings.html` are placeholders with a heading ("Plan", "Settings"). T003 and T004 replace their bodies. Their route paths and template names stay.
- `base.html`: wrap the `<nav>` in `{% block nav %}...{% endblock %}`, with unchanged default content so `tests/integration/test_web_shell.py` still passes. `setup` and `login` override the block with nothing.

### HTTP routes

| Method and path | Access | Behaviour |
|---|---|---|
| `GET /setup` | public | Password set: 303 `/login`. Else the setup page. |
| `POST /setup` | public | Password set: 303 `/login`, no change. Invalid: 422. Valid: store hash, log in, 303 `/`. |
| `GET /login` | public | No password: 303 `/setup`. Else the login page. |
| `POST /login` | public | No password: 303 `/setup`. Wrong: 200 with `login-error`. Right: new session, 303 `/`. |
| `POST /logout` | public | Clear the session, 303 `/login`. If no password exists, `/login` itself redirects to `/setup`. |
| `GET /healthz`, `/static/*` | public | Unchanged. |
| `GET /`, `GET /settings` | guarded | Placeholder pages, 200. |
| `GET /plans/{plan_id}` | guarded | 404 when logged in (placeholder). |

`/` and `/settings` belong to T004 and T003, which replace the placeholder handlers. `GET /plans/{plan_id}` uses `plan_id: int`.

### Data model

No schema change. `app_settings.admin_password_hash` and `password_version` already exist (0001), and the single row `id=1` is seeded by the migration. No migration is added.

### Security module API (`src/mealie_manager/security.py`)

```python
def hash_password(password: str) -> str          # argon2id, PasswordHasher() defaults
def verify_password(password_hash: str, password: str) -> bool   # False on mismatch or invalid hash
def derive_key(secret_key: str, info: str, length: int = 32) -> bytes   # HKDF-SHA256, stdlib hmac, RFC 5869
FERNET_INFO = "mealie-manager/fernet"
SESSION_INFO = "mealie-manager/session"
def session_secret(secret_key: str) -> str       # derive_key(secret_key, SESSION_INFO).hex()
def origin_allowed(origin: str | None, referer: str | None, host: str | None) -> bool
```

`encrypt`, `decrypt` and `mask` belong to T003 and are not built here. T003 reuses `derive_key` with `FERNET_INFO` (`base64.urlsafe_b64encode`) and so needs no `cryptography` dependency for HKDF.

## Approach

Layering follows ADR-002: web → services → db. Handlers parse the form, make one service call, and render.

Dependencies, via `uv add`: `argon2-cffi` (ADR-004 names it) and `itsdangerous` (required by Starlette `SessionMiddleware`, which ADR-008 mandates). Commit `uv.lock`.

Files:

- `src/mealie_manager/security.py` (new): as above.
- `src/mealie_manager/db/repositories.py` (new): `SettingsRepository(session)` with `get() -> AppSettings` (row 1), `set_initial_password_hash(hash) -> bool` and `replace_password_hash(hash)`. The first is an atomic `UPDATE app_settings SET admin_password_hash=:h WHERE id=1 AND admin_password_hash IS NULL`, returning whether it changed a row. This closes the race between two simultaneous first-run setups. The second sets the hash and bumps `password_version`, unused by T002 routes but covered by a test that proves revocation.
- `src/mealie_manager/services/auth.py` (new, plus `services/__init__.py`): `AuthService(session, secret-free)` with `is_configured()`, `password_version()`, `set_initial_password(pw) -> bool`, `verify(pw) -> bool`, and `session_is_valid(session_data) -> bool` (`auth is True` and `v == password_version`). The service commits.
- `src/mealie_manager/web/forms.py` (new): Pydantic `SetupForm(password, password_confirm)` and `LoginForm(password)`. Messages are raised as `PydanticCustomError` so the text is exactly the PRD or standard text. `field_errors(ValidationError) -> dict[str, str]` is a helper. The message strings live in `web/messages.py`: `SET_PASSWORD_HEADING`, `PASSWORD_REQUIRED`, `PASSWORDS_DONT_MATCH`, `INCORRECT_PASSWORD`.
- `src/mealie_manager/web/rendering.py` (new): `render(request, template, status_code=200, **context) -> HTMLResponse` using `app.state.templates`.
- `src/mealie_manager/web/deps.py`: add `get_auth_service`, `LoginRedirect(Exception)` carrying the target path, and `require_login(request, auth)`. It sends to `/setup` if no password is configured. It raises `LoginRedirect("/login")` unless `auth.session_is_valid(request.session)`. The public routes do not use it.
- `src/mealie_manager/web/csrf.py` (new): an HTTP middleware for unsafe methods that calls `security.origin_allowed` and returns 403 with plain text `Cross-origin request refused` on mismatch.
- `src/mealie_manager/web/routes/auth.py` (new, public router): setup, login, logout. Handlers take `Annotated[str, Form()] = ""` fields and validate with the Pydantic form model by hand. Pydantic raising inside a `Form()` model dependency would give FastAPI's JSON 422 and not the re-rendered page. On login success, call `request.session.clear()` and then set `auth` and `v`.
- `src/mealie_manager/web/routes/pages.py` (new, guarded router): the placeholder `/`, `/settings`, `/plans/{plan_id}`.
- `src/mealie_manager/main.py`: add `SessionMiddleware` (`secret_key=session_secret(settings.secret_key)`, `session_cookie="mm_session"`, `max_age=30*24*3600`, `same_site="strict"`, `https_only=False`). Add the CSRF middleware. Register an exception handler for `LoginRedirect` (303 plus `Location`; HTMX gets 204 plus `HX-Redirect`). Replace `ROUTERS` with `PUBLIC_ROUTERS = [health.router, auth.router]` and `GUARDED_ROUTERS = [pages.router]`. Guarded routers are included with `dependencies=[Depends(require_login)]`, so new routers are guarded by default. The `/static` mount is outside the router tree and stays public.
- `src/mealie_manager/web/templates/`: `base.html` (nav block), `pages/setup.html`, `pages/login.html`, `pages/plan_new.html`, `pages/settings.html`. Add minimal form styles to `static/app.css` only if needed.
- `tests/conftest.py`: add `authed_client`.
- `tests/acceptance/test_f11_admin_password.py`: delete the six skip markers only.

## Slices

1. **Dependencies and security core.** `uv add argon2-cffi itsdangerous`. Build `security.py` (hash, verify, `derive_key`, `session_secret`, `origin_allowed`) with `tests/unit/test_security.py`.
2. **Persistence and service.** `db/repositories.py` and `services/auth.py` with integration tests on a temp SQLite: atomic first set, a second set refused, a version bump invalidates the session check.
3. **Forms and messages.** `web/forms.py`, `web/messages.py` and `tests/unit/test_forms.py`.
4. **Wiring.** `SessionMiddleware`, the CSRF middleware, `require_login`, the `LoginRedirect` handler, and the public/guarded router split in `main.py`. Add `rendering.py`.
5. **Routes and templates.** The auth routes, the placeholder pages, `base.html` nav block, and the setup, login and placeholder templates.
6. **Fixtures and acceptance.** Add `authed_client`, delete the six skip markers, and run the F11 file.
7. **Integration tests** in `tests/integration/test_auth_routes.py` (see the Test Plan), then `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1 | `tests/acceptance/test_f11_admin_password.py`, all six tests enabled |
| 8 (part), 13 | `tests/unit/test_security.py`: `hash_password` returns an `$argon2id$` string that does not contain the password, hashes differ per call (salt), and verify is true for the right password. Verify is false for the wrong one, and also false (no exception) for a malformed hash. `derive_key` matches RFC 5869 appendix A.3 (zero-length salt and info) for the vector truncated to 42 bytes, is deterministic, and differs for `FERNET_INFO` and `SESSION_INFO`. `origin_allowed` covers: matching Origin, mismatching Origin, `null` Origin, Referer fallback, both absent (allowed), and host with a port. |
| 4 | `tests/unit/test_forms.py`: empty password gives `Enter a password`. Mismatch gives `Passwords don't match` on `password_confirm`. A valid pair passes. A password with spaces is kept unchanged. |
| 2, 5, 6 | `tests/integration/test_auth_routes.py`: the setup page text and field names. `/` redirects to `/setup` on a fresh app. `/login` redirects to `/setup`. `/setup` after setup redirects to `/login` and the hash is unchanged after a second `POST /setup` with a different password. |
| 3 | Same file: after setup the DB hash starts with `$argon2id$` and does not equal the plaintext. The response is 303 to `/`, and `GET /settings` is 200 without a login. |
| 4 | Same file: empty and mismatched passwords give 422 with the `error-password` and `error-password_confirm` messages, and the hash stays `NULL`. |
| 7, 8 | Same file: wrong and empty passwords give 200 with `login-error` and no `mm_session` cookie. Success gives 303 to `/` and a `Set-Cookie` with `mm_session`, `HttpOnly`, `SameSite=strict` (case-insensitive) and `Max-Age=2592000`, and no `Secure`. A tampered cookie value gives a redirect to `/login`. After `SettingsRepository.replace_password_hash`, the old cookie is refused. |
| 9 | Same file: logout gives 303 to `/login` and then `/settings` redirects to `/login`. Logout with no session also gives a redirect and no error. |
| 10 | Same file: a parametrised set of guarded paths gives 303 to `/login` (and `/setup` before setup). An HTMX GET gives 204 with `HX-Redirect`. A structural test walks `app.routes` and asserts that each `APIRoute` not in the public set (`/setup`, `/login`, `/logout`, `/healthz`) has `require_login` in its dependant tree. `/static/htmx.min.js` and `/healthz` return 200 without a session. |
| 11 | Same file: logged-in `/` and `/settings` give 200 with the nav (`nav-settings`, `nav-logout`). `/plans/1` gives 404. `/login` and `/setup` pages have no `data-testid="nav"`. `tests/integration/test_web_shell.py` still passes unchanged. |
| 12 | Same file: POST `/login` with `Origin: http://evil.example` gives 403 and with `Origin: http://testserver` it proceeds. A POST with no Origin or Referer proceeds. A mismatching `Referer` alone gives 403. |
| 13 | Same file: with `caplog.set_level(DEBUG)`, set up, fail a login and log in, then assert the password and the hash are in no log record. |
| 14 | The `authed_client` fixture is used by `test_authed_client_is_logged_in` (`GET /settings` is 200). Later tasks build `logged_in_client` on it. |
| 15 | `factory/validate all` (lint, mypy strict including tests, pytest). |

All tests use `FixedClock` and the `app` fixture, with a temp DB per test and no network.

## Risks

- **Starlette session cookie vs a stale `v`.** The cookie is signed but its content is readable. This is acceptable because the content is only `auth` and a version number.
- **Placeholder routes drift.** T003 and T004 must replace the `/` and `/settings` handlers, not add duplicates. The template names `plan_new.html` and `settings.html` match the design standard, which keeps the replacement mechanical.
- **Dependency exceptions inside middleware order.** `SessionMiddleware` must wrap the app so `request.session` is available in `require_login`. `add_middleware` makes the last-added middleware the outermost, so Build adds the CSRF middleware first and `SessionMiddleware` last. A test that exercises a guarded route end to end catches a mistake here.
- **Argon2 test speed.** Default `PasswordHasher()` parameters cost roughly 50 to 100 ms per hash. The unit tests hash only a few times, and `authed_client` hashes once per test. This is acceptable, and ADR-004 binds the defaults, so tests must not weaken them.
- **mypy strict with untyped libraries.** `argon2-cffi` and `itsdangerous` ship types. If a stub gap appears, use a narrow `# type: ignore[code]` with a reason.
- **Same-origin check behind a proxy.** A reverse proxy that rewrites `Host` would produce 403 on POSTs. ADR-008 accepts this for a self-hosted single-origin app, and the README for T010 should mention it. No new configuration is added.

## Decisions

- Setup logs the user in and redirects to `/` — the tests call `set_password` and then expect `/settings` to be 200 without a separate login.
- A successful login also redirects to `/` and calls `session.clear()` first — it starts from a clean session.
- Validation messages are `Enter a password` and `Passwords don't match` — the PRD gives no wording for these 422 cases, and the messages are short and in the style of its other messages.
- No minimum password length beyond non-empty — the PRD and task specify only empty or mismatched. Password changes and policy are out of scope.
- `POST /setup` uses an atomic `UPDATE ... WHERE admin_password_hash IS NULL` — it stops a second setup request from overwriting the password.
- `POST /logout` is public and idempotent — a logged-out user pressing Log out again gets `/login` and not an error loop.
- `require_login` raises `LoginRedirect`, handled by an app exception handler — a FastAPI dependency cannot return a response, and the handler handles the HTMX variant in one place.
- Guarded routers are the default and only public routers are listed by hand — a forgotten guard becomes impossible by construction, and a structural test enforces it.
- `itsdangerous` is added with `argon2-cffi` — Starlette's `SessionMiddleware` (mandated by ADR-008) imports it, and it is not currently a dependency.
- HKDF is a stdlib `hmac` implementation in `security.py` and not `cryptography` — avoids a new dependency now. T003 may add `cryptography` for Fernet and keep the same `derive_key`.
- A request with neither `Origin` nor `Referer` is allowed — browsers send one on cross-origin POSTs, and `TestClient` and curl send none. `SameSite=Strict` covers the rest, per ADR-008.
- `GET /plans/{plan_id}` returns 404 when logged in — no plans exist until T004, and the acceptance test needs only the guard.
- The nav is hidden on `setup` and `login` through a `nav` block override — T001 QA allowed this, and the existing `test_web_shell.py` assertions stay valid.
