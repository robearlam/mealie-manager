# T002 QA Review: Admin password and session

Run: RUN-2026-11-30-T002-QA. Base 12e9536, Build a5c1abd. Review round 1.

## Verdict

Pass With Minor Issues

I re-ran `factory/validate all`: lint, typecheck (60 files) and test (87 passed, 66 skipped, 0 failed) all PASS. There are no blocking issues. Six non-blocking issues are recorded below.

## Acceptance Criteria Review

1. AT-007 enabled: PASS. The diff of `tests/acceptance/test_f11_admin_password.py` removes only the six `@pytest.mark.skip` lines, and no assertion changed. All six pass. `enabled = true` is set for AT-007 in `factory/backlog/acceptance.toml`.
2. `/setup` page, and `/` redirecting to `/setup` on a fresh install: PASS. `routes/auth.py:27`, `require_login` in `web/deps.py`, and `test_setup_page_has_fields` and `test_fresh_install_redirects_to_setup`.
3. `POST /setup` stores an argon2id hash, logs in and returns 303 to `/`: PASS. `set_initial_password` hashes with argon2, `_start_session` sets the session, and `test_setup_stores_argon2_hash_and_logs_in` covers it.
4. Empty or mismatched passwords give 422 with exact messages and store nothing: PASS. `SetupForm` plus `field_errors`, and the parametrised `test_setup_validation`.
5. `/setup` after setup redirects to `/login` and keeps the hash: PASS. `auth.py:29,41`, and the atomic `UPDATE ... WHERE admin_password_hash IS NULL`. `test_setup_after_setup_redirects_and_keeps_hash` and `test_first_set_wins`.
6. `/login` before setup redirects to `/setup`: PASS. `auth.py:55,64`.
7. A wrong or empty password gives 200 with `login-error` "Incorrect password" and no cookie: PASS. `test_login_failure` is parametrised over both cases.
8. Cookie attributes and content, tamper and version handling: PASS. `main.py:76-83` sets `mm_session`, 30 days, strict, and no Secure. `session_is_valid` checks `auth is True` and `v`. `test_login_success_cookie_attributes`, `test_tampered_cookie_is_no_session` and `test_password_change_revokes_old_session`.
9. Logout clears the session, 303 to `/login`: PASS. `test_logout_redirects_and_ends_session` and `test_logout_without_session`.
10. Guarded routes redirect, HTMX gets 204 with `HX-Redirect`, and a structural test exists: PASS. `_login_redirect` in `main.py` and `GUARDED_ROUTERS` included with `require_login`. `test_guarded_redirects_to_login`, `test_htmx_request_gets_hx_redirect` and `test_every_non_public_route_is_guarded`.
11. Placeholder pages and nav: PASS. `test_logged_in_pages_and_nav` and `test_setup_and_login_pages_have_no_nav`.
12. Origin/Referer same-origin check, 403 on mismatch: PASS. `web/csrf.py`, `security.origin_allowed`, and `test_cross_origin_post_refused` and `test_same_origin_and_headerless_post_allowed`.
13. Nothing logs the password or hash: PASS. I found no logging calls in the new code, and `test_password_and_hash_never_logged` covers it.
14. `authed_client` fixture: PASS. `test_authed_client_is_logged_in`.
15. `factory/validate all`: PASS (reproduced).

Plan deviations: three small ones, none of which breaks a criterion. `# noqa: N818` on `LoginRedirect`, the file-level `# ruff: noqa: S105` in `web/messages.py`, and the exception handler re-raising a foreign exception instead of using `assert`. All three are acceptable (see issue 6).

Standards: imports point downward (web, services, db), the repository is the only place that builds queries, and the secret is derived from `MEALIE_MANAGER_SECRET_KEY`. Messages use exact wording and `data-testid` hooks follow the design standard (`error-<field>`, `login-error`).

## Correctness Pass Findings

1. `auth.py:65` no login throttling: confirmed as a limitation, but not a defect against the spec. The PRD, the task and ADR-008 do not require throttling. Argon2id with default parameters slows guessing. Classified as non-blocking (issue 1).
2. `auth.py:34` open `/setup`: rejected as a defect. It is the specified behaviour: PRD F11 says first visit shows "Set admin password", and ADR-008's access rule leaves `/setup` public. The plan's atomic UPDATE handles the race. It is recorded as a spec question (issue 2) and in `factory/decisions.md`.
3. `main.py:80` no Secure flag: rejected as a defect. ADR-008 mandates `https_only` off ("self-hosted behind optional TLS"), and the plan lists it explicitly. It is recorded as a spec question (issue 3) and in `factory/decisions.md`.
4. `repositories.py:33` `replace_password_hash` does not commit and has no caller: confirmed, a nit. The plan says the method is unused by T002 routes and is tested only to prove revocation. The caller that adds a password change will own the commit (issue 4).
5. `security.py:33` HKDF counter limit: confirmed, a nit. The RFC limit is 255 blocks, and `bytes([counter])` raises `ValueError` past that. Callers only use 32 bytes (issue 5).
6. `security.py:53` `origin_allowed` compares against the raw Host: confirmed, but this is the documented design. ADR-008 and the plan's Risks accept it, and the plan sends the proxy caveat to the T010 README (issue 6).

## Issues

All issues are non-blocking.

1. Low. No login throttling or lockout. It does not block because no criterion, PRD example or ADR requires it, and Argon2id slows guesses. Any lockout design needs an ADR-008 amendment first.
2. Low (spec question). `/setup` is public with no token, so the first visitor to a fresh instance sets the password. This is the specified F11 behaviour. Resolution is in `factory/decisions.md`: the T010 README should tell deployers to set the password before exposing the instance.
3. Low (spec question). The session cookie has no `Secure` flag. ADR-008 mandates it, and the cookie is HttpOnly and SameSite=Strict. Resolution is in `factory/decisions.md`: the T010 README should recommend TLS.
4. Low. `SettingsRepository.replace_password_hash` leaves the commit to the caller and has no production caller. This is by design for now. The future password-change task must commit.
5. Low. The hand-written HKDF in `derive_key` raises `ValueError` for a length over 8160 bytes. The only use is 32 bytes, and the RFC 5869 test vector covers correctness. It does not block.
6. Low. `origin_allowed` compares the Origin/Referer host with the raw `Host` header. A Host-rewriting reverse proxy causes 403 on POSTs, and requests with neither header are allowed. ADR-008 accepts this, and the T010 README should document it.

## Test Coverage Review

Every criterion has a test that would fail without the change.

- Unit: `tests/unit/test_security.py` covers hash and verify (including a malformed hash), the RFC 5869 vector, key separation by info, and the `origin_allowed` cases. `tests/unit/test_forms.py` covers the form messages.
- Integration: `tests/integration/test_auth_routes.py` and `test_auth_service.py` cover the routes, cookie attributes, tampering, version revocation, the structural guard check, HTMX redirects, CSRF and log hygiene.
- Acceptance: AT-007, six tests enabled with unchanged assertions.
- This is the first increment of F11, so there is no earlier acceptance contract to regress.
- Nothing could not be run.

Candidate follow-up task (one task): "Auth hardening". Add optional login throttling, an optional `Secure` cookie setting, a README note on setup-first and TLS and proxy Host handling, and a commit in the password-change path. Each item that changes behaviour needs an ADR-008 amendment.

## Follow-ups

- Candidate follow-up: Auth hardening (the bundle above). T010's README note for setup-first, TLS and proxy Host handling can ride with T010 and needs no new task.
