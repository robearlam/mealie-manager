# ADR-008: Authentication, sessions and web UI conventions

## Status

Accepted (RUN-2026-11-29-PROJECT-ARCH); settings UI amended by ADR-013 (RUN-2026-12-01-PROJECT-ARCHREV); "Long operations ... no background jobs" no longer holds for Make plan and Regenerate (ADR-015, RUN-2026-12-02-PROJECT-ARCHREV)

## Context

Feature 11: a single admin password set on first run; every page and route except login needs
a session. The UI is server-rendered Jinja2 + HTMX with no JS build, must work in current
desktop and mobile Chrome, Firefox and Safari, and must be testable from pytest and Playwright.

## Decision

**Sessions.** Starlette `SessionMiddleware` with the HKDF-derived session key (ADR-004),
cookie `mm_session`, `HttpOnly`, `SameSite=Strict`, `https_only` off (self-hosted behind
optional TLS), `max_age` 30 days. Session content: `{"auth": true, "v": <password_version>}`;
changing the password bumps `password_version` in `app_settings`, invalidating old cookies.

**Access rule.** A router-level dependency `require_login` guards every router except:
`GET/POST /setup`, `GET/POST /login`, `/static/*`, `GET /healthz`. Behaviour:
- No password set yet → every guarded route redirects (303) to `/setup`; `/login` too.
- Password set, no session → 303 to `/login`; for HTMX requests (`HX-Request: true`) return
  204 with `HX-Redirect: /login`.
- `/setup` after a password exists → 303 to `/login`.
- Wrong password → login page re-rendered with "Incorrect password", status 200, no session.
- `POST /logout` clears the session → 303 to `/login`.

**CSRF.** `SameSite=Strict` cookie plus a check that state-changing requests' `Origin` (or
`Referer`) host equals the request host; mismatch → 403. No token plumbing.

**UI conventions.**
- Every form is a normal HTML `<form method="post">` that works without JS; HTMX attributes
  (`hx-post`, `hx-target`, `hx-swap="outerHTML"`) enhance it. Routes check `HX-Request` and
  return a partial (`templates/partials/`) or the full page (`templates/pages/`).
- Validation errors re-render the form with status 422 and the PRD's exact message next to the
  field.
- Stable test hooks: elements the tests read carry `data-testid` (see design standard).
- Long operations (generate plan, web suggestions, save) are a single POST with an
  `hx-indicator` spinner; no background jobs or websockets.

## Consequences

- No user table, no username; one password.
- Tests log in via a `logged_in_client` fixture that runs setup and login through the routes.
- Without JS the app still works, just with full-page reloads.

## Alternatives Considered

- **HTTP Basic auth:** no logout, browsers cache credentials, poor UX.
- **JWT bearer tokens:** no API clients exist; a cookie session is simpler.
- **Server-side session table:** unnecessary for one user; signed cookie plus password version
  gives revocation.
- **CSRF tokens in every form:** more template plumbing; SameSite=Strict + Origin check covers
  a single-origin, self-hosted app.
