# T010 Plan: Packaging and browser flows

Run: RUN-2026-11-30-T010-PLAN

Note: no shell was available, so `factory-state status --json` and `factory-verify` were not run. The
artifact path is the one every earlier task uses (`factory/work/T010/plan.md`), and the headings
follow the Planner process list: Goal, Acceptance Criteria, Design, Approach, Slices, Test Plan,
Risks, Decisions.

## Goal

Ship the app as one Docker image with a compose example that runs it next to a pinned Mealie v2,
and prove the critical milestone-1 flows in a real browser: first-run setup and login, then connect
Mealie, generate a plan, edit one slot and save it. CI gets a pinned Mealie service so contract tests
run for real (`MEALIE_TEST_REQUIRED=1`) and Chromium is installed. The README documents setup,
environment and running with compose. No product behaviour changes. This closes milestone 1.

## Acceptance Criteria

1. `docker build .` succeeds. The container starts with `MEALIE_MANAGER_SECRET_KEY` set, runs as a
   non-root user with one uvicorn worker on port 8000, and `GET /healthz` returns
   `{"status":"ok"}`. The README gives the exact commands. A CI job (`docker`) runs them; agents
   without Docker rely on the static packaging test (criterion 6).
2. Without `MEALIE_MANAGER_SECRET_KEY` the container exits with the existing `ConfigError` message
   (the app already refuses to start), and `docker-compose.yml` fails to start with its own
   "set MEALIE_MANAGER_SECRET_KEY" message when the variable is unset (`${VAR:?msg}`).
3. Browser test 1 (`test_first_run_setup_then_login`): a fresh app shows the setup page, the admin
   password is set, the user lands logged in, logs out, sees the login page, a wrong password shows
   `login-error`, the right one logs in and reaches the plan form (`plan-form`).
4. Browser test 2 (`test_connect_mealie_generate_edit_and_save_a_plan`): logged in, the user saves
   the Mealie connection on `/settings` (`mealie-status` contains "Connected"), makes a 2-day dinner
   plan from a 3-recipe library, clears one slot (`data-kind="empty"`), clicks "Save to Mealie", and
   sees `save-status` "Saved 1 of 1 entries..." and `save-result-<date>-dinner` "Saved" on the
   remaining slot. `fake_mealie.mealplans` then holds exactly one dinner entry on that date, and
   `fake_mealie.shopping_lists` holds one list named `Mealie Manager 2026-12-01–2026-12-02` that
   contains that slot's recipe. The test only reads the fake after the UI assertion has passed.
5. Both browser tests carry `@pytest.mark.browser`, run under `factory/validate test` with no
   network beyond localhost, and each finishes in under 30 s. The approve/deny flow is not tested
   (M2).
6. `tests/unit/test_packaging.py` (no Docker needed) asserts the static facts of the packaging: the
   Dockerfile base image, non-root `USER`, `VOLUME /data`, `EXPOSE 8000`, single-worker uvicorn
   `--factory` command and a `HEALTHCHECK` on `/healthz`; the compose file requires the secret key,
   mounts a data volume and runs a Mealie image; and the Mealie image tag in compose equals the tag
   in the CI workflow (ADR-005: "exactly two places that must match").
7. `.github/workflows/ci.yml` has a pinned Mealie service, waits for it, and runs
   `factory/validate all` with `MEALIE_TEST_URL` and `MEALIE_TEST_REQUIRED=1` set, so the contract
   tests run and cannot skip. It still installs Chromium (`playwright install --with-deps chromium`).
8. The README has sections for what it is, requirements, environment variables (secret key required,
   `MEALIE_MANAGER_DATA_DIR`), running with compose, running tests and the contract tests, and
   backup (the `/data` volume).
9. All M1 acceptance tests AT-001 to AT-008 are enabled and passing. They already are in
   `acceptance.toml` and in the test files; this task changes no acceptance test and adds a
   check (criterion 10 of Test Plan) that none of them carries a pending marker.
10. `factory/validate all` passes.

PRD acceptance tests turned on: none newly (AT-001 to AT-008 are already enabled; this task verifies
it). The task file lists none.

## Design

No UI, route or data model changes. Only these surfaces:

Packaging:

- `Dockerfile` (`python:3.12-slim`, `uv` from `ghcr.io/astral-sh/uv`):
  - Copy `pyproject.toml`, `uv.lock`, `.python-version`, `README.md`, then `src/` and `alembic.ini`.
    Run `uv sync --locked --no-dev` (two-step: dependencies layer first, then the project).
  - Create user `app` (uid 10001), `/data` owned by it, `ENV MEALIE_MANAGER_DATA_DIR=/data`,
    `VOLUME /data`, `EXPOSE 8000`, `USER app`.
  - `HEALTHCHECK --interval=30s --timeout=5s --start-period=10s CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3).status == 200 else 1)"` (no curl in slim).
  - `CMD ["/app/.venv/bin/uvicorn", "--factory", "mealie_manager.main:create_app", "--host", "0.0.0.0", "--port", "8000"]` (one worker, no `--workers`).
- `.dockerignore`: `.git`, `.venv`, `factory`, `.factory`, `tests`, caches, `*.db`, `.env`.
- `docker-compose.yml`: services `mealie` (image `ghcr.io/mealie-recipes/mealie:v2.8.0`, port
  9925:9000, volume `mealie-data:/app/data`, `ALLOW_SIGNUP=false`) and `mealie-manager` (`build: .`,
  port 8000:8000, volume `manager-data:/data`, `environment: MEALIE_MANAGER_SECRET_KEY:
  ${MEALIE_MANAGER_SECRET_KEY:?Set MEALIE_MANAGER_SECRET_KEY to a random string of 32+ characters}`,
  `depends_on: [mealie]`, `restart: unless-stopped`). Inside the compose network the user enters
  `http://mealie:9000` as the Mealie URL (documented).
- `.env.example` with `MEALIE_MANAGER_SECRET_KEY=` and a comment on generating one
  (`python -c "import secrets; print(secrets.token_urlsafe(48))"`).

Test harness (`tests/conftest.py` gets the shared fixtures; `tests/browser/conftest.py` the
browser-only ones):

- `live_server` fixture (function scope, matches the per-test `app`): a small `LiveServer` dataclass
  with `url`. It binds a socket on `127.0.0.1:0`, builds `uvicorn.Config(app, log_level="warning")`,
  runs `uvicorn.Server(config).run(sockets=[sock])` in a daemon thread, waits (up to 5 s) for
  `server.started`, yields, then sets `server.should_exit = True` and joins (timeout 5 s). The app is
  the existing `app` fixture, so it is wired to `fake_mealie` and `FixedClock`.
- `tests/browser/conftest.py` marks everything in that directory `@pytest.mark.browser`
  (`pytest_collection_modifyitems`, the pattern `tests/contract/conftest.py` uses) and gives a
  `base_url`-style helper `goto(page, live_server, path)`.
- Locators use `[data-testid="..."]` only.

CI (`.github/workflows/ci.yml`):

- `validate` job gains `services: mealie:` (`image: ghcr.io/mealie-recipes/mealie:v2.8.0`,
  `ports: ["9000:9000"]`, `env: ALLOW_SIGNUP: "false"`), a step
  "Wait for Mealie" (loop on `curl -fsS http://localhost:9000/api/app/about`, up to 120 s, fail
  after), and env on the validate step: `MEALIE_TEST_URL: http://localhost:9000`,
  `MEALIE_TEST_REQUIRED: "1"`.
- New `docker` job: `docker build -t mealie-manager:ci .`, run it detached with a generated 48 char
  secret key, poll `/healthz` up to 30 s, assert the body, `docker rm -f`. Also asserts the
  container refuses to start with no secret key (exit code non-zero).

## Approach

Fit the existing code: the `app` fixture already builds `create_app(settings, Overrides(clock,
mealie_transport))`, so the live server needs only to serve that app on a real port. All Mealie
traffic in the browser tests goes through `FakeMealie`'s `MockTransport` (in-process, no network), so
the browser tests need no extra seams. The cross-origin guard (`csrf_middleware`) compares `Origin`
and `Host`; a real browser sends both for `127.0.0.1:<port>`, so no change is needed. HTMX is vendored
(`/static/htmx.min.js`), so the page works offline.

Files affected (new unless noted):

- `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `.env.example`, `README.md`.
- `.github/workflows/ci.yml` (edit).
- `tests/conftest.py` (edit: add `live_server`), `tests/browser/__init__.py`,
  `tests/browser/conftest.py`, `tests/browser/test_setup_and_login.py`,
  `tests/browser/test_plan_and_save.py`.
- `tests/unit/test_packaging.py`, `tests/unit/test_acceptance_enabled.py` (see Test Plan).
- `pyproject.toml` / `uv.lock`: no change. `pytest-playwright` and `uvicorn[standard]` are already
  dependencies. `.gitignore`: already ignores `test-results/`.

Browser test details:

- Test 1 uses the `app` fixture directly, no password set. Flow: open `/` (redirects to `/setup`),
  fill `#password` and `#password_confirm`, submit, expect the plan form; click `nav-logout`, expect
  `login-form`; submit a wrong password and expect `login-error`; submit the right one and expect
  `plan-form`. Passwords come from `tests/acceptance/helpers.PASSWORD`.
- Test 2: seed `fake_mealie` with three recipes with overlapping ingredients, e.g.
  `add_recipe("Chili", ["beans", "rice", "onion"], servings=4)`, `"Bean burritos"`,
  `"Fried rice"`. Set the password through the setup page's HTTP route is not allowed (browser
  state), so the test repeats the setup UI steps through a small helper `setup_and_login(page, url)`
  in `tests/browser/conftest.py`, shared with test 1. Then: `/settings`, fill `#mealie-base-url` with
  `fake_mealie.base_url` and `#mealie-api-key` with `fake_mealie.api_key`, click "Save", expect
  `mealie-status` to contain "Connected". Open `/`, fill `#plan-start` `2026-12-01`, `#plan-days`
  `2`, leave dinner checked, submit "Make plan", expect `plan-grid`. Click `clear-2026-12-02-dinner`
  and expect `slot-2026-12-02-dinner` `data-kind="empty"` (web-first `expect(...).to_have_attribute`,
  which waits for the HTMX swap). Click "Save to Mealie". Expect `save-status` text to contain
  "Saved 1 of 1", `save-result-2026-12-01-dinner` text "Saved". Then assert the fake's state (one
  entry, one list with the expected name and recipe).
- The test does not assert on the recipe chosen (the planner is seeded only when `seed` is posted;
  the form leaves it empty). It reads the recipe id from `data-recipe-id` on the remaining slot and
  compares it with the entry and list instead.

README: sections as in criterion 8. Mention that the contract tests need
`MEALIE_TEST_URL=http://localhost:9925` and that Playwright needs
`uv run playwright install chromium`.

## Slices

1. `tests/conftest.py` `live_server` fixture plus `tests/browser/conftest.py`, with a tiny
   `test_live_server_serves_healthz` in the browser directory is not added (keep tests few): the
   fixture is proven by browser test 1. Write test 1 and make it pass.
2. Browser test 2 (connect, generate, clear, save). Fix any flake (waits) by using Playwright
   expectations only, never `sleep`.
3. `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `.env.example`.
4. `tests/unit/test_packaging.py` and `tests/unit/test_acceptance_enabled.py`.
5. `.github/workflows/ci.yml`: Mealie service, wait step, env, `docker` job.
6. `README.md`.
7. Run `factory/validate all`. If Docker is available locally, also run the documented build and
   health commands once; otherwise record in the build notes that CI covers it.

## Test Plan

| Criterion | Test |
|---|---|
| 1 | CI `docker` job (build, run, `/healthz`); `test_packaging.py::test_dockerfile_*` for the static facts |
| 2 | `test_packaging.py::test_compose_requires_the_secret_key`; the existing `tests/unit/test_config.py` already covers the app's own refusal |
| 3 | `tests/browser/test_setup_and_login.py::test_first_run_setup_then_login` |
| 4 | `tests/browser/test_plan_and_save.py::test_connect_mealie_generate_edit_and_save_a_plan` |
| 5 | Both are collected with the `browser` marker (`pytest --collect-only -m browser` selects 2); run in `factory/validate test` |
| 6 | `test_packaging.py` (Dockerfile, compose, compose/CI tag equality) |
| 7 | `test_packaging.py::test_ci_pins_the_same_mealie_image_and_requires_contract_tests` (text checks for `MEALIE_TEST_REQUIRED: "1"`, `MEALIE_TEST_URL`, `playwright install`) |
| 8 | `test_packaging.py::test_readme_documents_the_secret_key_and_compose` (headings and the variable name present) |
| 9 | `tests/unit/test_acceptance_enabled.py`: every `[[test]]` with `milestone = "M1"` in `acceptance.toml` has `enabled = true`, and its file contains no `pytest.mark.skip` |
| 10 | `factory/validate all` |

Edge cases: the live server thread shuts down cleanly when a test fails (fixture teardown in
`finally`); each test has its own `tmp_path` database and its own port, so tests are order
independent. The contract tests, run in CI against real Mealie, are the only proof of the T009
add-recipe-to-list path (see Risks).

## Risks

- The `.../shopping/lists/{id}/recipe/{recipe_id}` path from T009 has never run against a real
  Mealie. The first CI run with `MEALIE_TEST_REQUIRED=1` may fail the T009 contract tests. Mitigation:
  fix the client, `FakeMealie` and ADR-005 text together from the pinned image's `/openapi.json`,
  inside this task if it surfaces, since the CI change is what exposes it. Agents cannot run Mealie,
  so Build records that CI is the proof.
- The pinned Mealie tag `v2.8.0` is chosen to match `FakeMealie`'s default version. If the tag does
  not exist on GHCR, compose and CI break together; the packaging test keeps the two tags equal so
  the fix is one value.
- Mealie's first-run default admin (`changeme@example.com` / `MyPassword`) and `ALLOW_SIGNUP` are
  Mealie behaviours the contract conftest depends on; a later Mealie version may change them.
- Browser tests need Chromium. `factory/validate test` fails (never skips) when it is missing; the
  README and AGENTS.md already document the install.
- Uvicorn in a thread: signal handling is skipped off the main thread, so the fixture stops the
  server with `should_exit`. A hung join is bounded by a timeout, and the thread is a daemon.
- `docker build` cannot run in agent sessions (ADR-001, ADR-003), so a Dockerfile mistake is only
  caught by CI's `docker` job and by the static test. Slice 3 keeps the Dockerfile small to lower this.
- `uv sync --locked --no-dev` with an editable project install needs `src/` present at runtime;
  the Dockerfile keeps `/app/src` in the final image rather than copying a wheel.

## Decisions

- Mealie image pinned to `v2.8.0` in compose and CI — ADR-005 says the latest stable v2 was to be
  chosen at Skeleton but no tag exists in the repo; `v2.8.0` matches the fake's version.
- The browser tests use the in-process `FakeMealie` transport through the existing `Overrides` seam,
  not a real Mealie — ADR-003 forbids network in browser tests, and the task says "with the fakes".
- `live_server` is function-scoped and reuses the `app` fixture — one app and database per test keeps
  tests order independent; start-up cost is small.
- The browser flow edits a slot with Clear, not Swap — clear is deterministic for any random plan,
  while a swap needs an allowed unused recipe and so depends on the planner's choice.
- Browser test 2 reads the recipe id from the page rather than seeding the plan — the plan form
  leaves `seed` empty, and avoiding a seed keeps the test on the real form.
- The date-range list name `Mealie Manager 2026-12-01–2026-12-02` is asserted in the browser test,
  since the start is typed in and the clock is fixed — one end-to-end check of the en dash name.
- Static packaging tests are text checks (no PyYAML dependency) — adding a dependency for one test is
  not justified, and the tests only need to see a few lines.
- A separate CI `docker` job holds the real build and health check — ADR-001 says Docker checks live
  in CI's own job and not in `factory/validate`.
- The healthcheck uses Python's `urllib` — `python:3.12-slim` has no curl or wget, and adding one
  grows the image.
- The container runs as non-root uid 10001 with a `/data` volume — ADR-001; the compose volume is
  named so Docker copies ownership from the image on first use.
- `MEALIE_MANAGER_DATA_DIR` is the one other documented variable — it is the only other field of
  `config.Settings`; the default `/data` is set in the image.
- A test that every M1 acceptance entry is enabled and unskipped is added — the task criterion "all
  M1 acceptance tests enabled and passing" then fails loudly if a marker comes back.
- If CI's contract run exposes a client or fake mismatch, it is fixed in this task together with the
  ADR text — T009 QA left this exact check to the first real-Mealie run.
