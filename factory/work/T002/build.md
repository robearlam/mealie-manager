# T002 Build: Admin password and session

Run: RUN-2026-11-30-T002-BUILD. Commit: a5c1abd (branch task/T002-admin-password-and-session).

## Summary

Implemented the plan's seven slices. A first-run `/setup` stores an argon2id hash with an atomic
`UPDATE ... WHERE admin_password_hash IS NULL` and logs the user in. `/login` and `/logout` are
public. Every other route is guarded by default: `GUARDED_ROUTERS` are included with
`require_login`, which raises `LoginRedirect` (303, or 204 plus `HX-Redirect` for HTMX). The session
is a Starlette `SessionMiddleware` cookie `mm_session` (HttpOnly, SameSite=Strict, 30 days, no
Secure), keyed by HKDF-SHA256 from the secret key and carrying the `password_version`. An
Origin/Referer same-origin middleware returns 403 on mismatch. Placeholder `/`, `/settings` and
`/plans/{id}` (404) exist for later tasks to replace. Added `authed_client` fixture.

Assumptions and follow-ups:
- Lint forced two small deviations: `LoginRedirect` keeps the plan's name with `# noqa: N818`, and
  `web/messages.py` has a file-level `# ruff: noqa: S105` because the UI strings mention passwords.
  The exception handler re-raises when given another exception type instead of using `assert`.
- The tampered-cookie test clears the client's cookie jar first. Otherwise TestClient sends the
  valid and the tampered cookie together.
- The plan's logger test checks `caplog` text and records. Nothing in the app logs these values.
- T010's README should mention that a reverse proxy rewriting `Host` makes POSTs fail with 403.

## Files Changed

- `pyproject.toml`, `uv.lock`: added `argon2-cffi`, `itsdangerous`.
- `src/mealie_manager/security.py`, `db/repositories.py`, `services/__init__.py`, `services/auth.py`
- `src/mealie_manager/web/`: `forms.py`, `messages.py`, `rendering.py`, `csrf.py`, `deps.py`,
  `routes/auth.py`, `routes/pages.py`, `templates/base.html` (nav block),
  `templates/pages/{setup,login,plan_new,settings}.html`
- `src/mealie_manager/main.py`: middleware, exception handler, public and guarded routers.
- `tests/conftest.py` (`authed_client`), `tests/acceptance/test_f11_admin_password.py` (skip markers
  removed), `tests/unit/test_security.py`, `tests/unit/test_forms.py`,
  `tests/integration/test_auth_routes.py`, `tests/integration/test_auth_service.py`
- `factory/backlog/acceptance.toml`: AT-007 `enabled = true`.

## Validation Evidence

- `uv add argon2-cffi itsdangerous`: installed argon2-cffi 25.1.0, itsdangerous 2.2.0.
- `factory/validate all` round 1: lint FAIL (S101, N818, S105), typecheck PASS, test FAIL (1 failed,
  tampered cookie test).
- `factory/validate all` round 2: tampered-cookie test still failed (cookie jar duplicate).
- `factory/validate all` round 3 (final): lint PASS, typecheck PASS (60 source files), test PASS
  (87 passed, 66 skipped, 0 failed). RESULT: PASS (3/3).

## Acceptance Tests Enabled

- AT-007: `tests/acceptance/test_f11_admin_password.py`, the skip markers on all six tests removed and
  `enabled = true` in `factory/backlog/acceptance.toml`. All six pass.
