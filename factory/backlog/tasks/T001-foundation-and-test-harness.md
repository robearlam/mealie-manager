# T001 — Foundation and test harness
Epic: E1
Milestone: M1
Depends on: None
Size: L
Priority: 100
Acceptance tests: None

## Summary

The app structure, configuration, database, migrations and the shared test harness that every
later task and every acceptance test relies on.

## Scope

In scope:
- `config.py` (settings from env; the app refuses to start without `MEALIE_MANAGER_SECRET_KEY`
  and says why), `clock.py` (`Clock`, `SystemClock`, `FixedClock`), `create_app(settings,
  overrides=...)` with the layout of AGENTS.md, Jinja2 `base.html` (nav: Plan, Settings, Log out),
  vendored HTMX under `web/static/`.
- SQLAlchemy engine/session, Alembic set up with a first revision creating the tables from ADR-004
  that M1 needs (settings, plans, plan_slots, recipe_cache, auth); one SQLite file in a data dir.
- Rename the skeleton's `GET /health` to `GET /healthz` (design standard) and update its test.
- `tests/fakes/fake_mealie.py` with the base `FakeMealie` (an `httpx.MockTransport`, state lists,
  `requests`, `writes`, `base_url`, `api_key`, `version`, `add_recipe`, `add_mealplan`,
  `fail_mealplan_on`, `pages`, `ScrapeResult`), `tests/fakes/fake_llm.py` (`FakeUrlFinder`),
  and `tests/conftest.py` with the fixtures named in `tests/acceptance/helpers.py`
  (`secret_key`, `fake_mealie`, `fake_finder`, `clock`, `app`, `client`). `authed_client` and
  `logged_in_client` are added by T002 and T003. Fake endpoints grow with the tasks that need them;
  an unexpected request raises.
- Add the dev dependencies the harness needs (`uv add --dev`, commit `uv.lock`), e.g. `respx`.

Out of scope: any feature behaviour, auth, Mealie client methods beyond what the fake needs.

## Acceptance Criteria

- [ ] `create_app` raises a clear error when `MEALIE_MANAGER_SECRET_KEY` is unset or too short.
- [ ] `alembic upgrade head` creates the schema on an empty SQLite file; an integration test
      checks it.
- [ ] `GET /healthz` returns `{"status":"ok"}` and is the only health route.
- [ ] `FakeMealie` and `FakeUrlFinder` import cleanly and have unit tests for their basics.
- [ ] `tests/acceptance/*` still collect, and every one stays skipped.
- [ ] `factory/validate all` passes.

## Notes

Read `tests/acceptance/helpers.py` first: its docstring is the contract for the fakes and fixtures.
Do not enable any acceptance test here.
