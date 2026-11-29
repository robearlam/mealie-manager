# QA: T001 — Foundation and test harness

Run: RUN-2026-11-30-T001-QA-REV2
Base: 343c98e7a01d5e93ca73b4ed563906ec3587ac5e, HEAD: 71260bd
Inputs: task file, `factory/work/T001/plan.md`, `factory/work/T001/build.md`, `git diff base..HEAD`,
ADR-001/004/006/008, `tests/acceptance/helpers.py`, the testing and design standards.

## Verdict

**Pass With Minor Issues**

Every task and plan acceptance criterion is met and has a test, and I reproduced
`factory/validate all` (PASS 3/3: lint, mypy strict over 46 files, pytest with 35 passed and
74 skipped). No blocking issue was found. The non-blocking issues are:

- `SystemClock.today()` uses the UTC date. This contradicts ADR-006, but nothing consumes it yet.
- `created_at` reloads from SQLite as a naive datetime. This is latent, because nothing reads it yet.
- Three Low items.

All of them are grouped into one follow-up task, which must land before or with T004.

## Acceptance Criteria Review

Task criteria first, then the plan's refinements.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| T1 | `create_app` raises a clear error when the secret key is unset or too short | Met | `config.py:17-41`: `Field(min_length=32)`, and `ValidationError` is wrapped into `ConfigError` with a message that names `MEALIE_MANAGER_SECRET_KEY`, says it "encrypts stored API keys and signs sessions", and gives 32 as the minimum. Tests: `test_config.py` (unset, empty, 31, 32, env), `test_app_factory.py::test_create_app_without_key_raises_config_error` and `::test_create_app_with_short_key_raises` |
| T2 | `alembic upgrade head` creates the schema on an empty SQLite file, checked by an integration test | Met | `versions/0001_initial.py` creates the 4 M1 tables, using the ADR-004 columns plus `password_version`, seeds `id=1`, and has `CHECK (id = 1)`, the unique constraint on (`plan_id`, `date`, `meal`), `ON DELETE CASCADE` and a self FK with `SET NULL`. `test_migrations.py` checks the tables and columns, the defaults row, that the CHECK rejects `id=2`, an empty `compare_metadata`, the unique constraint, the cascade and `foreign_key_check` |
| T3 | `GET /healthz` returns `{"status":"ok"}` and is the only health route | Met | `web/routes/health.py`, and the old `/health` handler is removed from `main.py`. `test_health.py` asserts 200 with the body, and 404 on `/health`. `git grep` finds no other `/health` reference except `factory/skeleton.md` (see I5) |
| T4 | `FakeMealie` and `FakeUrlFinder` import cleanly and have unit tests | Met | `tests/fakes/fake_mealie.py` and `fake_llm.py`. `test_fake_mealie.py` covers `add_recipe`, `add_mealplan`, `fail_mealplan_on`, `requests`/`writes` (including the test-scrape exclusion), a foreign host raising `ConnectError`, 401 on a wrong key, and `UnexpectedRequestError` being an `AssertionError`. `test_fake_llm.py` covers call recording and `rejected_keys`. Every fake attribute used across `tests/acceptance/*` exists with a compatible signature (grep check) |
| T5 | `tests/acceptance/*` still collect and all stay skipped | Met | validate output: 74 skipped, 0 failed or xfailed, no collection errors. `git diff base..HEAD -- tests/acceptance factory/backlog/acceptance.toml` is empty |
| T6 | `factory/validate all` passes | Met | Reproduced: `RESULT: PASS (3/3 passed)` |
| P1 | `Settings()` and `create_app()` reject a missing, empty or under-32-character key with the full message, and a valid key does not raise | Met | As in T1. `test_missing_secret_key_raises` asserts the variable name, "32" and "encrypts" |
| P2 | `create_app` creates `data_dir`, migrates, and a session connection has `foreign_keys=1` and `journal_mode=wal` | Met | `main.py:35-37`, `session.py:21-26`. `test_create_app_migrates_and_sets_pragmas` uses a nested missing directory |
| P3 | An empty file at head has the same schema, and autogenerate shows no diff | Met | `test_no_autogenerate_diff`. Autogenerate does not compare server defaults or CHECK constraints, but `test_app_settings_single_row_with_defaults` covers both directly |
| P4 | `/healthz` is the only health route | Met | As in T3 |
| P5 | `base.html` has the Plan, Settings and Log out (`POST /logout`) nav, and `/static/htmx.min.js` is served | Met | `test_web_shell.py`: the links, a single POST `/logout` form, the htmx 2.0.4 header and a size above 10 KB |
| P6 | The fakes' behaviours are listed in the plan | Met | As in T4 |
| P7 | `FixedClock` and `SystemClock` satisfy `Clock`, `FixedClock.today()` is 2026-11-30, and `now()` is aware UTC | Met | `test_clock.py`, plus mypy's check of the `list[Clock]` annotation. The `SystemClock.today()` semantics are wrong against ADR-006 (I1), but the criterion does not cover that |
| P8 | The `secret_key`, `fake_mealie`, `fake_finder`, `clock`, `app` and `client` fixtures exist, and `authed_client` and `logged_in_client` do not | Met | `tests/conftest.py`. `secret_key` is autouse, and `app` wires `FixedClock` and `fake_mealie.transport` through `Overrides` (`test_fixture_app_holds_overrides`) |
| P9 | Acceptance collects, all skipped | Met | As in T5 |
| P10 | `factory/validate all` | Met | As in T6 |

Design conformance:

- **Followed:** the ADR-004 table names and columns, the pragmas, `expire_on_commit=False`, and programmatic Alembic with the script location taken from `Path(__file__)` and no `fileConfig`. Also `render_as_batch=True`, a typed frozen `Overrides`, one `ROUTERS` list, StrEnums in `domain/models.py` (stdlib only), the factory signature that works with `uvicorn --factory`, and imports that only point downward.
- **Auth storage:** the task scope's "auth" is satisfied by `app_settings.admin_password_hash` and `password_version`, per ADR-008, which specifies no user or session table.
- **Minor plan deviation:** the plan mentions a module-level `app_factory`, which was not added. It isn't needed, because `--factory mealie_manager.main:create_app` works as is, and no criterion depends on it.

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | `clock.py` (`SystemClock.today()`, line 22): UTC date, not local | **Confirmed defect, Medium, non-blocking (I1).** Intake line 38 and ADR-006 (binding) say calendar dates are in the server's local timezone. The plan's "`today()` is `now().date()`" conflicts with the ADR, and the ADR wins (resolution recorded in `factory/decisions.md`). It doesn't block because no T001 criterion or code path uses `SystemClock.today()`: tests inject `FixedClock`, and the first consumer is T004's default start date |
| 2 | `db/models.py:46`: `DateTime(timezone=True)` comes back naive from SQLite | **Confirmed latent defect, Medium, non-blocking (I2).** SQLAlchemy's SQLite `DATETIME` stores a string without an offset and returns a naive `datetime`, so `clock.now() - plan.created_at` would raise `TypeError`. I confirmed this by reading the code, not by running it (QA may run only `validate`). It doesn't block because nothing in T001 writes or reads `created_at`. The fix is a small `UtcDateTime` `TypeDecorator`, with no schema change |
| 3 | `db/session.py`: `run_migrations` has no busy timeout or coordination, so concurrent workers race | **Rejected.** ADR-001 runs a single uvicorn worker and ADR-004 says one process, so concurrent workers are outside the design (recorded in decisions) |
| 4 | `alembic.ini`: the URL is relative (`sqlite:///data/mealie-manager.db`) | **Confirmed, Low, non-blocking (I3).** At runtime the URL is set in code (`session.py:35-40`), so production and tests are unaffected. Only the developer CLI targets `./data`, which is not tracked, and SQLite will not create the directory. That means `uv run alembic revision --autogenerate` from AGENTS.md needs `mkdir data` and `alembic upgrade head` first. Fix it in the dev workflow, either by documenting those steps or by having `env.py` honour `MEALIE_MANAGER_DATA_DIR` |
| 5 | `config.py:33-41`: `_describe` hides other field errors when the secret key fails | **Confirmed, Low, non-blocking (I4).** With two invalid fields, only the secret-key message is shown, and the fallback message lists field names without the reasons. The criterion (a clear secret-key error) is still met |
| 6 | `base.html`: unconditional nav, and the logout form has no CSRF token | **Spec question, non-blocking (I6), not a T001 defect.** The design standard says every page extends `base.html` with this nav. ADR-008 chose `SameSite=Strict` plus an `Origin` check instead of form tokens, and `/logout`, the check and the unauthenticated pages all belong to T002. Resolution recorded in `factory/decisions.md` |
| 7 | `factory/skeleton.md` still documents `/health` | **Confirmed, Low, non-blocking (I5).** It is a historical bootstrap document, not code, and is already tracked as a T010 follow-up in `notes.md` |

## Issues

No blocking issues.

| ID | Severity | Issue | Why it doesn't block |
|---|---|---|---|
| I1 | Medium | `src/mealie_manager/clock.py:21-22`: `SystemClock.today()` returns `datetime.now(UTC).date()`. ADR-006 requires the server's local date (for example `datetime.now().astimezone().date()`), and `now()` should stay UTC. `test_clock.py::test_system_clock_is_aware_utc` encodes the UTC behaviour and would need updating | No T001 criterion or code path uses it. It must be fixed before T004 relies on `clock.today()` for the default start and the no-repeat window |
| I2 | Medium | `src/mealie_manager/db/models.py:46` (`Plan.created_at`): the value comes back naive from SQLite, so arithmetic with the aware `clock.now()` raises `TypeError`. ADR-004 says "timestamps as UTC" | It is latent: nothing writes or reads the column in T001 |
| I3 | Low | `alembic.ini:3`: the relative dev URL needs `./data` to exist and be at head before `alembic revision --autogenerate` works | It affects only the developer CLI. The runtime and tests build the URL in code |
| I4 | Low | `src/mealie_manager/config.py:33-41`: a secret-key failure masks other invalid fields, and the fallback message gives no reasons | It is an edge case. The secret-key message itself is correct |
| I5 | Low | `factory/skeleton.md` still says `/health` | It is documentation only and is already a T010 follow-up |
| I6 | Spec question | Hiding the nav on unauthenticated pages, and CSRF for `POST /logout` | Resolved in `factory/decisions.md`, and owned by T002 under ADR-008 |

### Follow-ups

**Candidate follow-up task: "Clock and timestamp correctness (before T004)"**

- I1: make `SystemClock.today()` return the server-local date while `now()` stays aware UTC, and update `test_system_clock_is_aware_utc` to match.
- I2: add a `UtcDateTime` `TypeDecorator` (UTC-aware on load, converted to UTC on bind) for `Plan.created_at` and later timestamp columns such as `denied_urls.denied_at`. Add a round-trip test through a session. No migration is needed, because the storage type is unchanged.
- I3: make the dev Alembic CLI usable from a fresh clone, by documenting `mkdir data` plus `uv run alembic upgrade head` in AGENTS.md or by having `env.py` derive the URL from `MEALIE_MANAGER_DATA_DIR`.
- I4: report every invalid field in `ConfigError`, with the secret-key text first.

Already tracked for T010, not repeated here: wheel contents (migrations, templates, static), the `/healthz` Docker healthcheck, and `skeleton.md` (I5).

## Test Coverage Review

- **Each criterion has a test that fails without the change:**
  - config: tests for unset, empty, 31 and 32 characters, and the message content;
  - factory: tests for a bad key, migration plus the pragmas, and the environment data dir;
  - migrations: tests for the schema, the defaults and the CHECK, the empty diff, the unique constraint and cascade, and the FK check;
  - health: tests for 200 and the 404;
  - web shell: tests for the nav, htmx and the CSS;
  - clock, and each listed fake behaviour.
- **Exception:** the "acceptance still skipped" criterion has no dedicated test, as the plan intended. It relies on the suite's collection and the `-rs` skip report, which I reproduced.
- **Weak assertions (non-blocking):**
  - `test_clocks_satisfy_protocol` checks only return types at runtime, and the protocol conformance comes from mypy.
  - `test_system_clock_is_aware_utc` accepts today or tomorrow for `today()`, and it encodes the UTC behaviour that I1 changes.
- **Contract check:** this is the first increment, and no active acceptance test file was changed (empty diff on `tests/acceptance/`).
- **Determinism:** no real network, clock or randomness is used. The fakes use an `httpx.MockTransport` and `FixedClock`, and every test uses `tmp_path`.

### Checks not run

- **Wheel contents** (`uv build`): not run by Build or QA, because QA may run only `validate` and git. No T001 acceptance criterion depends on it. The plan's packaging step ("Build verifies by listing the wheel") is unverified and tracked for T010. Hatchling's default `src` layout should include the files.
- **The 2 pytest warnings** in the validate output were not inspected, because QA cannot run pytest with other flags. They don't fail the suite, and no criterion depends on them.
- **Correctness findings 2 and 4** were confirmed by reading the code against known SQLAlchemy and SQLite behaviour, not by executing them.
