# T002 — Admin password and session
Epic: E1
Milestone: M1
Depends on: T001
Size: M
Priority: 90
Acceptance tests: AT-007

## Summary

First-run admin password, login, logout and a session guard on every route except the public
ones (PRD feature 11).

## Scope

In scope:
- `security.py`: argon2 (or bcrypt) hash and verify, signed HttpOnly session cookie with a key
  derived from the secret key (ADR-004, ADR-008).
- `GET/POST /setup`, `GET/POST /login`, `POST /logout`; `require_login` dependency; public:
  `/setup`, `/login`, `/static/*`, `/healthz`. Before a password exists every guarded request
  redirects to `/setup`; after, to `/login`.
- Page text "Set admin password"; error "Incorrect password" in `data-testid="login-error"`.
  Setup form fields `password` and `password_confirm`; login field `password`.
- `base.html` nav, a placeholder `GET /` and `GET /settings` that render for a logged-in user
  (later tasks fill them in), and a `GET /plans/{id}` guard.
- Fixture `authed_client` in `tests/conftest.py` (setup and login through the routes).
- Unit tests for hashing and cookie signing; integration tests for each route, including 422 on
  mismatched or empty passwords.

Out of scope: password change or reset, rate limiting.

## Acceptance Criteria

- [ ] AT-007: the `@pytest.mark.skip` markers in `test_f11_admin_password.py` are removed and all
      its tests pass.
- [ ] The password is stored only as a slow hash; nothing logs it.
- [ ] Every non-public route redirects to `/login` without a session.
- [ ] `factory/validate all` passes.

## Notes

Remove only the skip markers; do not weaken assertions.
