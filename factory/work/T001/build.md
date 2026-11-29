# Build: T001 — Foundation and test harness

Run: RUN-2026-11-30-T001-BUILD-REV2

## Summary

Implemented all five plan slices.

- Config: `Settings` requires `MEALIE_MANAGER_SECRET_KEY` of at least 32 characters. Otherwise
  it raises `ConfigError`, whose message names the variable, says why, and states the minimum.
- `Clock`, `SystemClock` and `FixedClock` (2026-11-30).
- Database: SQLAlchemy engine with `foreign_keys=ON` and WAL, ORM models, and Alembic revision
  `0001` creating `app_settings` (seeded `id=1` row, `CHECK (id = 1)`, `password_version`),
  `plans`, `plan_slots` and `recipe_cache`. Migrations run programmatically from the package.
- `create_app(settings=None, overrides=None)` with a frozen `Overrides(clock, mealie_transport)`.
  It creates `data_dir`, migrates, and mounts `/static` and the routers.
- `/health` is replaced by `/healthz`. `base.html` has the nav (Plan, Settings, Log out form).
- Vendored HTMX **2.0.4** is used as supplied, unmodified (the file's own header comment gives
  the unpkg source and sha256).
- Test harness: `FakeMealie` (only `GET /api/app/about` registered), `FakeUrlFinder`, and the
  `secret_key`, `fake_mealie`, `fake_finder`, `clock`, `app` and `client` fixtures.
  `respx` added as a dev dependency.

## Files Changed

- `src/mealie_manager/`: `config.py`, `clock.py`, `main.py`, `domain/{__init__,models}.py`,
  `db/{__init__,base,models,session}.py`, `db/migrations/{env.py,script.py.mako,versions/0001_initial.py}`,
  `web/{__init__,deps}.py`, `web/routes/{__init__,health}.py`,
  `web/templates/base.html` (plus `pages/` and `partials/` `.gitkeep`),
  `web/static/{htmx.min.js,app.css}`
- `alembic.ini`, `pyproject.toml`, `uv.lock` (respx)
- `tests/conftest.py`, `tests/fakes/{__init__,fake_mealie,fake_llm}.py`
- `tests/unit/`: `test_config`, `test_clock`, `test_fake_mealie`, `test_fake_llm`
- `tests/integration/`: `test_migrations`, `test_app_factory`, `test_web_shell`, `test_health` (updated)

## Validation Evidence

- `factory/validate all` (round 1): lint failed (unused `noqa`, `assert` in `env.py`) and
  typecheck failed (`Settings.__init__` kwargs typing).
  Fixed, using one validate-fix round.
- `factory/validate all` (round 2): PASS (3/3).
  - lint: PASS, `ruff check` and `ruff format --check`, 50 files.
  - typecheck: PASS, mypy strict, 46 source files.
  - test: PASS, 35 passed, 74 skipped (the pending acceptance tests), 0 failed.
- `uv run pytest tests/acceptance -q`: 74 skipped, none passed, failed or xfailed, no collection
  errors.
- HTMX version: 2.0.4 (served by `GET /static/htmx.min.js`, asserted by `test_htmx_is_served`).
- Wheel contents were not listed: `uv build` was denied in this session. Hatchling includes the
  whole `src/mealie_manager` tree by default, and the migration script location is resolved
  from `Path(__file__)`. Follow-up: confirm this when the packaging task (T010) builds the image.

## Acceptance Tests Enabled

None. T001 turns on no PRD acceptance tests (AT-001 to AT-013 stay pending), and
`factory/backlog/acceptance.toml` is unchanged.

## Assumptions and follow-ups

- There is no `Dockerfile`, `docker-compose.yml` or CI reference to `/health`. The grep hit only
  `factory/skeleton.md`, which is historical. T010 should use `/healthz` for the Docker healthcheck.
- `Settings.__init__` is overridden with `**values: Any` to wrap pydantic's `ValidationError`
  into `ConfigError`.
- `FakeUrlFinder` raises a local `FakeLlmAuthError` until `clients/llm` exists.
- `FakeMealie` also has `should_fail_mealplan(day, meal)` for the future mealplan handler.
- `Overrides.mealie_transport` is held on `app.state` and unused until T003.
- The `0001` revision was written by hand, not by autogenerate. `test_no_autogenerate_diff`
  confirms it matches `Base.metadata`.
