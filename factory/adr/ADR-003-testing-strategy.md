# ADR-003: Testing strategy and pending acceptance tests

## Status

Accepted (RUN-2026-11-29-PROJECT-ARCH); amended by ADR-017 (recorded Mealie scrape reply, live Make plan smoke test), ADR-024 (sandbox-safe browser in the browser tests) and ADR-025 (pytest skips .env files); and by ADR-026 (acceptance tests of the deployment files)

## Context

The PRD gives "How you'd know it works" examples for every feature. They must become
executable acceptance tests before the code exists, stay skipped until the delivering task
enables them, and run in `factory/validate test` on every machine. CI has a real pinned Mealie
v2 container but no LLM keys and no outbound web access. Agent machines may have no Docker.

## Decision

One command, `uv run --locked pytest`, runs every level below. Layout:

| Level | Path | What it exercises | External systems |
|---|---|---|---|
| unit | `tests/unit/` | `domain/`, `security.py`, form models, single functions | none |
| integration | `tests/integration/` | services + db + routes via `fastapi.testclient.TestClient`; Alembic migrations; LLM adapters | `FakeMealie`, `FakeUrlFinder`, `respx` for SDK HTTP |
| acceptance | `tests/acceptance/` | one file per PRD feature, `test_fNN_<slug>.py`, through HTTP routes | `FakeMealie`, `FakeUrlFinder` |
| browser | `tests/browser/` | a few end-to-end flows in Chromium via `pytest-playwright` against a live uvicorn thread | `FakeMealie`, `FakeUrlFinder` |
| contract | `tests/contract/` | `MealieClient` against a **real** Mealie | pinned Mealie container |
| smoke | `tests/smoke/` | each LLM adapter against the real provider | real keys from env |

Shared fakes live in `tests/fakes/` (`fake_mealie.py`, `fake_llm.py`) and fixtures in
`tests/conftest.py`. `FakeMealie` is a stateful in-memory Mealie implementing the endpoints
`MealieClient` uses, exposed as an `httpx.MockTransport`; tests assert on its state
(`fake.mealplans`, `fake.shopping_lists`, `fake.recipes`, `fake.requests`).

**Pending acceptance tests.** Each PRD example becomes one test function. Until delivered it
carries pytest's own skip marker with a fixed reason format:

```python
@pytest.mark.skip(reason="pending: F04 shared ingredients")
def test_f04_two_dinners_choose_overlapping_recipes(app_client, fake_mealie): ...
```

- Only `pytest.mark.skip` is used for pending. Never `xfail`, never `skipif`, never
  commenting out, never deleting.
- The task that delivers the behaviour removes the decorator and nothing else about the test's
  intent. Changing an acceptance assertion requires a note in the task's record citing the PRD.
- `addopts` includes `-rs`, so every run lists the pending tests and their reasons.
- Tests name the feature (`test_fNN_...`) and the docstring quotes the PRD example.

**Contract and smoke gating.**
- Contract tests skip when `MEALIE_TEST_URL` is unset. CI sets `MEALIE_TEST_URL` and
  `MEALIE_TEST_REQUIRED=1`; with the latter set, `tests/contract/conftest.py` turns that skip
  into a failure. The contract conftest creates Mealie's admin login token and an API token
  through Mealie's own API. Scrape endpoints are contract-tested against a fixture HTTP server
  started by the test session serving `tests/contract/pages/*.html` (schema.org Recipe JSON-LD),
  at `MEALIE_TEST_FIXTURE_BASE_URL` (the address the Mealie container can reach the runner at).
- Smoke tests carry `@pytest.mark.smoke` and are deselected by default (`-m "not smoke"` in
  `addopts`). Run by hand: `uv run pytest -m smoke` with `ANTHROPIC_API_KEY`,
  `OPENAI_API_KEY`, `GEMINI_API_KEY`.

**Determinism.** No test touches the network (except contract/smoke), the real clock or real
randomness: `FixedClock` from `clock.py`, an explicit planner `seed`, `tmp_path` SQLite files,
and `MEALIE_MANAGER_SECRET_KEY` set by a fixture.

**pytest config** (`pyproject.toml`): `testpaths = ["tests"]`,
`addopts = "-ra -rs --strict-markers --strict-config -m 'not smoke'"`,
markers `browser`, `contract`, `smoke`, `xfail_strict = true`.

## Consequences

- `factory/validate test` runs everything that is hermetic, including browser tests; it needs
  Chromium installed.
- Real-Mealie behaviour is only proven in CI. A local run without Docker passes with contract
  tests skipped, which the `-rs` summary shows.
- The `FakeMealie` must be kept honest: when a contract test reveals a Mealie behaviour, the
  fake is updated in the same change.

## Alternatives Considered

- **Acceptance tests against real Mealie only:** needs Docker everywhere and makes every agent
  run slow and flaky.
- **`xfail` for pending tests:** an xfail test that starts passing is easy to miss; a skip with a
  reason is explicit and is the mechanism the factory expects.
- **respx for Mealie instead of a stateful fake:** respx routes are per-test stubs; the
  acceptance tests need consistent state across several calls (plan, then save, then check).
- **Separate `test-browser` / `test-contract` validate checks:** more knobs; the gating
  env vars give the same control with one command.
- **Behave/Gherkin for acceptance:** another tool and syntax for no gain over pytest functions.
