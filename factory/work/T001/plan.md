# Plan: T001 — Foundation and test harness

Run: RUN-2026-11-30-T001-PLAN

## Goal

Lay the runnable skeleton every later task builds on. That means:

- environment config that refuses to start without a good secret key;
- the `Clock` abstraction;
- an app factory `create_app(settings, overrides=...)`;
- the SQLAlchemy engine and session, plus Alembic with a first revision for the M1 tables;
- `base.html` and vendored HTMX;
- `/health` renamed to `/healthz`;
- the shared test harness: `FakeMealie`, `FakeUrlFinder`, and the fixtures named in
  `tests/acceptance/helpers.py`.

No feature behaviour and no auth are added. Every acceptance test stays skipped.

## Acceptance Criteria

Refined from the task, each one observable:

- [ ] `Settings()` and `create_app()` raise `ConfigError` when `MEALIE_MANAGER_SECRET_KEY` is
      unset, empty or shorter than 32 characters. The message names the variable, says why (it
      encrypts stored API keys and signs sessions) and states the 32-character minimum. A valid
      key does not raise.
- [ ] `create_app(settings)` runs `alembic upgrade head` on `<data_dir>/mealie-manager.db`, creating
      `data_dir` if missing. The tables `app_settings`, `plans`, `plan_slots` and `recipe_cache`
      exist, with the ADR-004 columns plus `app_settings.password_version`. Every `PRAGMA
      foreign_key_check` is clean, and `PRAGMA foreign_keys` is `1` and `journal_mode` is `wal` on
      a session connection.
- [ ] Upgrading an empty SQLite file to head with Alembic alone gives the same schema, and
      Alembic autogenerate finds no diff against `Base.metadata`.
- [ ] `GET /healthz` returns 200 `{"status":"ok"}`. `GET /health` returns 404, so `/healthz` is
      the only health route.
- [ ] `base.html` renders the nav links Plan (`/`), Settings (`/settings`) and a Log out form
      (`POST /logout`). `GET /static/htmx.min.js` serves the vendored HTMX 2 file.
- [ ] `FakeMealie` and `FakeUrlFinder` import cleanly. Unit tests cover:
  - `add_recipe`, `add_mealplan` and `fail_mealplan_on`;
  - `requests` and `writes` bookkeeping;
  - a foreign host raising `httpx.ConnectError`;
  - a wrong API key giving 401;
  - an unknown endpoint raising `UnexpectedRequestError`;
  - `FakeUrlFinder` call recording and `rejected_keys`.
- [ ] `FixedClock` and `SystemClock` satisfy the `Clock` protocol. `FixedClock.today()` is
      2026-11-30 and `now()` is timezone-aware UTC.
- [ ] `fake_mealie`, `fake_finder`, `clock`, `secret_key`, `app` and `client` fixtures exist
      with the semantics in `helpers.py`. `authed_client` and `logged_in_client` are not added.
- [ ] `pytest tests/acceptance` collects every file and reports every test skipped, with none
      passed, failed or xfailed.
- [ ] `factory/validate all` passes (lint, mypy strict, tests).

PRD acceptance tests this task turns on: none (AT-001 to AT-013 stay pending).

## Design

Only the design kinds that apply: HTTP route surface and data model. There is no UI beyond
`base.html`, and no Mealie or LLM contract change.

### HTTP routes

| Route | Result |
|---|---|
| `GET /healthz` | 200 `{"status":"ok"}`, public |
| `/static/*` | `StaticFiles` mount of `web/static/`, public |

`GET /health` is removed. The `require_login` dependency is T002's. Until then every route is open.
Routers are mounted through one list in `main.py`, so T002 can add the dependency at that point.

### Data model

One Alembic revision, `0001_initial`, creates the M1 tables from ADR-004:

- `app_settings`: single row `id=1`, constrained by `CHECK (id = 1)`. Columns:
  - `admin_password_hash` (nullable);
  - `password_version` (int, default 1; ADR-008 puts it in this table);
  - `mealie_base_url` (nullable);
  - `mealie_api_key_enc` (nullable);
  - `active_provider` (nullable);
  - `no_repeat_days` (int, default 14);
  - `suggestion_count` (int, default 3);
  - `staples` (JSON, default `["salt","pepper","black pepper","olive oil","vegetable oil","water"]`).
  The migration also inserts the `id=1` row.
- `plans`: as ADR-004. `meals` is JSON, `status` default `draft`.
- `plan_slots`: as ADR-004, with FK `plan_id` to `plans` `ON DELETE CASCADE`, a self FK
  `leftover_of_slot_id` `ON DELETE SET NULL`, `save_status` default `pending`, and a unique
  constraint on (`plan_id`, `date`, `meal`).
- `recipe_cache`: as ADR-004.

Not created here: `llm_providers`, `site_rules`, `denied_urls` and `suggestions`. The tasks that
need them add them in new revisions. `active_provider` stays a plain nullable string with no FK,
as in ADR-004.

### Configuration surface

`config.Settings` (pydantic-settings, prefix `MEALIE_MANAGER_`):

- `secret_key: str`, required, at least 32 characters;
- `data_dir: Path`, default `/data`.

### Overrides

`create_app(settings: Settings | None = None, overrides: Overrides | None = None)`.
`Overrides` is a frozen dataclass in `main.py`. For now it has two optional fields, `clock` and
`mealie_transport` (an `httpx.BaseTransport` that the future `MealieClient` factory will use).
Later tasks add `url_finder` and similar fields. The values are stored on `app.state`.
`settings=None` loads `Settings()` from the environment.

## Approach

Follow ADR-002 and ADR-004 literally, and keep each piece the smallest thing that satisfies the
criteria.

New or changed files under `src/mealie_manager/`:

- `config.py`: `Settings`, `ConfigError`, `load_settings()`. It wraps pydantic's `ValidationError`
  into `ConfigError` with a readable message. Pydantic-settings is already a dependency.
- `clock.py`: `Clock` Protocol with `today() -> date` and `now() -> datetime`. `SystemClock` uses
  `datetime.now(UTC)`, and `today()` is `now().date()`. `FixedClock(day: date =
  date(2026, 11, 30))` returns midnight UTC for `now()`. It is deliberately in `src/`, because
  the app code and the tests both inject it.
- `db/base.py`: `Base(DeclarativeBase)`.
- `db/models.py`: `AppSettings`, `Plan`, `PlanSlot` and `RecipeCache` ORM classes, using `Mapped[...]`
  and `mapped_column`. Enum-valued columns are `str` columns. The `StrEnum`s (`Meal`,
  `LeftoverMode`, `SlotKind`, `PlanStatus`, `SaveStatus`) go in `domain/models.py`, standard
  library only, with values matching the stored strings. The ORM does not import them for
  validation yet. Services will do that.
- `db/session.py`:
  - `make_engine(db_path)` registers a `connect` event listener that sets `PRAGMA foreign_keys=ON`
    and `PRAGMA journal_mode=WAL`.
  - `make_session_factory(engine)` returns `sessionmaker(expire_on_commit=False)`.
  - `run_migrations(db_path)` runs Alembic programmatically.
- `db/migrations/`: `env.py`, `script.py.mako` and `versions/0001_initial.py`. The `Config` is
  built in code, not read from `alembic.ini`, so it works from the installed package. `env.py`
  takes the URL from `config.attributes`/`set_main_option`. The root `alembic.ini` points at the
  same script location, for the `uv run alembic revision --autogenerate` command in AGENTS.md.
  The first revision is generated by autogenerate and then reviewed by hand. The `id=1` seed row
  and the `CHECK` constraint are added by hand.
- `web/routes/health.py`: `APIRouter` with `GET /healthz`.
- `web/deps.py`: `get_db` (yields a session from `app.state.session_factory`), `get_clock`, and
  `get_templates`. The `Request`-based providers read from `app.state`.
- `web/templates/base.html`: nav (Plan, Settings, Log out as a `<form method="post"
  action="/logout">` with a button), `{% block content %}`, an `htmx.min.js` script tag and the
  `app.css` link. Autoescape on. `web/templates/pages/` and `partials/` are created with a
  `.gitkeep`.
- `web/static/htmx.min.js`: vendored HTMX 2.x (see Risks) with a one-line version header
  comment kept in the file. `web/static/app.css`: minimal mobile-first base styles, one column
  under 640 px.
- `main.py`: `Overrides`, `create_app`, and a module-level `app_factory`. It does this in order:
  1. resolve settings (raises `ConfigError`);
  2. `mkdir` `data_dir`;
  3. run migrations;
  4. build the engine and session factory, store them with the clock on `app.state`;
  5. mount static files;
  6. include the health router.
  The `uvicorn` command uses `--factory mealie_manager.main:create_app`, which works because both
  arguments default to `None`. The existing Dockerfile and compose file are left alone unless
  they reference `/health`.
- Update any reference to `/health` in `Dockerfile`, `docker-compose.yml` or CI to `/healthz`
  (Build greps for it).
- Packaging: confirm `hatchling` includes `db/migrations` and `web/static/` and `web/templates/`
  in the wheel. Everything under `src/mealie_manager` is included by default, and Build verifies
  this by listing the wheel.

Tests and harness under `tests/`:

- `tests/fakes/__init__.py`.
- `tests/fakes/fake_mealie.py`:
  - Dataclasses `FakeRecipe` (`id`, `slug`, `name`, `ingredients`, `servings`, `org_url`,
    `date_updated`), `FakeMealplan` (`id`, `date`, `entry_type`, `title`, `recipe_id`),
    `FakeShoppingList` (`id`, `name`, `recipe_ids`) and `ScrapeResult` (`name`, `ingredients`,
    `servings`, `url`).
  - `FakeMealie(base_url="https://mealie.example.com", api_key="test-api-key", version="v2.8.0")`.
    It holds the `recipes`, `mealplans`, `shopping_lists`, `requests`, `writes` and `pages`
    state.
  - `transport` is an `httpx.MockTransport` wrapping one `handle(request)` method that does this
    in order:
    1. If the host differs from `base_url`, raise `httpx.ConnectError`.
    2. Record the request in `requests`. If it mutates Mealie (a non-GET that is not
       `test-scrape-url`), also record it in `writes`.
    3. If `Authorization` is not `Bearer <api_key>`, return 401.
    4. Look up (method, path) in a route table, a dict of handler methods. Only `GET
       /api/app/about` (returns `{"version": ...}`) is registered in T001, because it proves
       the mechanism and T003 needs it. Anything else raises `UnexpectedRequestError`, a
       subclass of `AssertionError`.
  - Helpers: `add_recipe` (returns the `FakeRecipe`; generates a UUID-like id and slug from the
    name, deterministic per counter), `add_mealplan(day, recipe=None, title=None,
    entry_type="dinner")` and `fail_mealplan_on(day, meal)` (stored in a set, consulted by the
    later `POST /api/households/mealplans` handler).
  - Handlers for recipes, mealplans, lists and scrape are added by T003 onwards, along with their
    contract tests.
- `tests/fakes/fake_llm.py`: `FakeUrlFinder(urls=None, reply_text=None)` with `calls` (a list of
  `FinderCall(provider, model, excluded_domains)` records) and `rejected_keys: set[str]`. The
  method shape follows `RecipeUrlFinder` in ADR-007. That protocol does not exist yet (it belongs
  to a later task), so Build reads ADR-007 for the signature and keeps the fake structurally
  compatible. The fake does not import `clients.llm`.
- `tests/conftest.py`:
  - `secret_key` (autouse; `monkeypatch.setenv` with a fixed 40-character value);
  - `fake_mealie`;
  - `fake_finder`;
  - `clock` (`FixedClock(date(2026, 11, 30))`);
  - `app` (`create_app(Settings(secret_key=..., data_dir=tmp_path / "data"),
    Overrides(clock=clock, mealie_transport=fake_mealie.transport))`);
  - `client` (`TestClient(app)`).
  `tests/__init__.py` already exists, so `tests.fakes.fake_mealie` is importable as `helpers.py`
  expects.
- Update `tests/integration/test_health.py` to use `/healthz` and to assert `/health` is 404.
- `pyproject.toml` and `uv.lock`: `uv add --dev respx`. Nothing else is added.

## Slices

1. Config and clock. `config.py` and `clock.py`, with unit tests: secret key missing, short and
   valid; `FixedClock` and `SystemClock`.
2. Database. `domain/models.py` enums, `db/base.py`, `db/models.py`, `db/session.py`,
   `alembic.ini`, the migration environment, and `0001_initial` (autogenerate, then hand-review).
   Integration test: `tests/integration/test_migrations.py`.
3. App factory and web shell. `create_app`, `Overrides`, `web/deps.py`, the health router, the
   static mount, `base.html`, vendored HTMX and `app.css`. Rename the health test and update any
   `/health` references (Dockerfile, compose, CI).
4. Fakes. `tests/fakes/fake_mealie.py` and `fake_llm.py`, with their unit tests.
5. Fixtures and final check. `tests/conftest.py`, `uv add --dev respx`, a conftest smoke
   integration test (`app`, `client` and `/healthz`), and a check that every acceptance test is
   still skipped. Then `factory/validate all`.

Each slice leaves lint, mypy and tests green.

## Test Plan

| Criterion | Test |
|---|---|
| Secret key required and at least 32 characters | `tests/unit/test_config.py`: unset, empty, 31 characters, 32 characters, from env. `tests/integration/test_app_factory.py`: `create_app()` with a bad key raises `ConfigError` and the message names `MEALIE_MANAGER_SECRET_KEY` |
| Migration creates the schema | `tests/integration/test_migrations.py`: upgrade an empty file to head and compare the table and column names. It also asserts the single `app_settings` row with its defaults, and that the `CHECK (id = 1)` rejects `id=2`. A second test asserts the autogenerate diff is empty (`alembic.autogenerate.compare_metadata`). A third asserts the unique constraint on (`plan_id`, `date`, `meal`) and that deleting a plan cascades to its slots |
| `create_app` migrates and sets pragmas | `tests/integration/test_app_factory.py`: after `create_app(settings)`, the db file exists under `data_dir`, and a session connection reports `foreign_keys=1` and `journal_mode=wal` |
| `/healthz` is the only health route | `tests/integration/test_health.py`: `/healthz` gives 200 and the JSON body, `/health` gives 404 |
| Base template and static | `tests/integration/test_web_shell.py` renders `base.html` through the Jinja environment and checks the three nav entries. `GET /static/htmx.min.js` gives 200 |
| Clock | `tests/unit/test_clock.py` |
| Fakes | `tests/unit/test_fake_mealie.py` and `tests/unit/test_fake_llm.py`, covering every behaviour listed in the criteria. These use `httpx.Client(transport=fake.transport)` and no network |
| Acceptance still skipped | Build runs `uv run pytest tests/acceptance -rs`. It expects zero passes and no collection errors. No new test is needed, because collection errors already fail the suite |
| Everything | `factory/validate all` |

Unit tests under `tests/unit/` need no app or database. Each integration test gets its own
`tmp_path` database.

## Risks

- **Vendoring HTMX.** The file must be fetched from a pinned release (2.x, for example from the
  official GitHub release or npm tarball). Build records the exact version in the file header and
  checks the file is non-empty and minified JS. If it can't be fetched, Build stops and reports
  rather than hand-writing a stand-in.
- **Programmatic Alembic from an installed package.** Script location must resolve inside the
  package (`script_location` via `importlib.resources`/`Path(__file__)`), not relative to the
  working directory. The migration tests run from `tmp_path`, which catches this.
- **SQLite and autogenerate.** The JSON server default and the `CHECK` constraint are easy to
  get wrong. The empty-diff test guards it. Alembic's `render_as_batch=True` is set in `env.py`
  so later `ALTER`s work on SQLite.
- **Alembic logging.** `fileConfig` in `env.py` can disable the app's existing loggers. Build
  must not call `fileConfig` in the programmatic path (or pass `disable_existing_loggers=False`).
- **Fakes drifting from the acceptance contract.** `helpers.py` is the contract. A Build
  self-check reads each name used in `helpers.py` and in the acceptance tests (`.id`, `.name`,
  `.org_url`, `.date`, `.entry_type`, `.title`, `.recipe_id`, `.recipe_ids`, `calls`,
  `rejected_keys`) and confirms the fakes expose it. Note that `FakeMealie` also needs a
  `date` attribute on mealplans, and recipes need `org_url`.
- **Wrapped test and mypy coverage.** `mypy` covers `tests/`, with `disallow_untyped_defs`
  off there. The pending acceptance files must still type check. They are already committed, so
  this is a check and not new work.
- **Mutable defaults and module state.** `Settings` must not be cached globally. Tests set the
  environment per test, and `create_app` takes explicit settings, so no module-level singletons
  are created.

## Decisions

Recorded in `factory/decisions.md`.

- Create only the M1 tables in `0001_initial` (`app_settings`, `plans`, `plan_slots`,
  `recipe_cache`). The later tables come with the tasks that use them, as new revisions. This is
  the task's own scope line.
- `password_version` is a column of `app_settings` in the first revision, because ADR-008 puts it
  there and T002 should not need a migration just to add it. ADR-004's column list is "may be
  added to".
- `ConfigError` wraps the pydantic validation error. `create_app` fails at startup with one clear
  message, instead of a raw traceback. The check lives in `Settings`, so the same rule applies
  everywhere.
- `Overrides` is a typed dataclass with `clock` and `mealie_transport` only for now, instead of an
  untyped dict. mypy strict forbids a bare `Any`, and later tasks can add fields without
  breaking callers.
- `FakeMealie` registers only `GET /api/app/about` in T001. Handlers are added by the task that
  adds the matching `MealieClient` method plus its contract test, as the testing standard
  requires.
- `FixedClock` lives in `src/mealie_manager/clock.py`, as the task's scope names it, and not in
  the tests.
- `bs4` is not added. The acceptance helpers use a stdlib parser, and nothing in T001 needs it.
  Only `respx` is added.
- `/healthz` stays unauthenticated and `/health` is removed with no redirect. The task says it
  must be the only health route.
- The `Overrides.mealie_transport` is held on `app.state` but is not used until `MealieClient`
  exists, in T003. The fixture wiring is in place now so the acceptance fixtures need no later
  rework.
