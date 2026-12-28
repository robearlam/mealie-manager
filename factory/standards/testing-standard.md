---
name: testing-standard
description: Test levels, fakes, fixtures and the pending-acceptance-test rules for Mealie Manager (pytest + Playwright); use whenever writing, enabling or reviewing tests.
---

# Testing standard — Mealie Manager

Binding decision: `factory/adr/ADR-003-testing-strategy.md`.

## Command

`factory/validate test` runs `uv run --locked pytest` over `tests/`: unit, integration,
acceptance and browser tests; contract tests skip unless `MEALIE_TEST_URL` is set; smoke tests
are deselected. For a focused run: `uv run pytest tests/unit/test_planner.py -k leftovers`.

## Levels and where tests go

| Level | Path | Rule |
|---|---|---|
| unit | `tests/unit/` | pure functions in `domain/`, `security.py`, `web/forms.py`. No DB, no HTTP, no app. Each < 50 ms. |
| integration | `tests/integration/` | one service or route group with a real temp SQLite, `FakeMealie`, `FakeUrlFinder`. LLM adapters with `respx`. Migrations test. |
| acceptance | `tests/acceptance/test_fNN_<slug>.py` | PRD examples, driven through HTTP routes only. |
| browser | `tests/browser/` | `@pytest.mark.browser`; Playwright `page` fixture against `live_server`. Only the critical flows: first-run setup + login, generate and save a plan, approve/deny a suggestion. |
| contract | `tests/contract/` | `@pytest.mark.contract`; `MealieClient` against real pinned Mealie. |
| smoke | `tests/smoke/` | `@pytest.mark.smoke`; real LLM providers, run by hand. |

## What "tested" means

A change is tested when:
- every new domain function has unit tests covering its PRD examples and edge cases
  (empty input, boundaries such as `days=1`, `days=14`, `no_repeat_days=0`, `=365`);
- every new route has an integration test for success, validation failure (422 with the exact
  message) and the unauthenticated redirect;
- every new `MealieClient` method is implemented in `FakeMealie` and has a contract test;
- the acceptance tests for the delivered behaviour are enabled and pass;
- `factory/validate all` passes.

## Fixtures (`tests/conftest.py`)

- `secret_key` (autouse): sets `MEALIE_MANAGER_SECRET_KEY` to a fixed 32+ char test value.
- `fake_mealie`: fresh `FakeMealie` with helpers `add_recipe(name, ingredients, servings=None,
  org_url=None)`, `add_mealplan(date, recipe=..., title=...)`, `pages[url] = ScrapeResult(...)`.
- `fake_finder`: `FakeUrlFinder(urls=[...], reply_text=None)`; records calls.
- `clock`: `FixedClock(date(2026, 11, 30))` unless a test overrides it.
- `app`: `create_app(settings, overrides=...)` on `tmp_path` data dir, wired to the fakes.
- `client`: `TestClient(app)`; `logged_in_client`: setup + login done through the routes,
  Mealie connection saved against `fake_mealie`.
- `live_server` (browser): uvicorn in a thread on a free port with the same overrides.
- HTML assertions: `bs4.BeautifulSoup(resp.text, "html.parser")` and `data-testid` selectors.
  Never assert on CSS classes or layout.

## Pending acceptance tests

- Acceptance tests are written from the PRD before the code and committed **skipped** with
  pytest's own marker, exactly this form:
  ```python
  @pytest.mark.skip(reason="pending: F06 web suggestions")
  def test_f06_unparseable_url_is_dropped(logged_in_client, fake_mealie, fake_finder):
      """PRD F06: the mocked LLM returns https://example.com/about ... → dropped."""
  ```
- Reason always starts with `pending: FNN`. One test per PRD example; the docstring quotes it.
- To turn a test on, the delivering task deletes the `@pytest.mark.skip` line. It must not
  weaken the assertions. If the PRD example is genuinely wrong, record it in the task and ask;
  don't edit silently.
- Never use `xfail`, `skipif`, `pytest.skip()` inside the body, or commented-out tests for
  pending work. `xfail_strict = true` and `-rs` make misuse visible.
- A pending test must still import and collect cleanly: it may reference fixtures and app
  routes, and must not import modules that don't exist yet at module level (import inside the
  test body if needed).

## Determinism rules

- No real network: Mealie only through `FakeMealie` (except contract), LLM only through
  `FakeUrlFinder` or `respx` (except smoke). An unexpected request in `FakeMealie` raises.
- No real clock or randomness: inject `FixedClock`; pass `seed` to the planner and the plan
  form. Tie cases assert the set of allowed outcomes, or a specific outcome for a fixed seed.
- Each test gets its own `tmp_path` database. No test depends on another's order.
- Background plan runs (ADR-015): replace the launcher through `create_app(overrides=...)`, or hold
  a fake with a `threading.Event` to keep a step running. Never sleep to wait for a step, and let
  every run finish before the test ends.
- Mealie reply shapes the fake cannot be checked against in CI come from `tests/fakes/recorded/`
  (ADR-017). `FakeMealie`'s test-scrape sends `recipeYield` and no `recipeServings` (ADR-019).
- Time-zone tests (ADR-019): subclass `SystemClock` to fix `now()`, set `TZ` with `monkeypatch`,
  call `time.tzset()`, and restore both afterwards. Never assume local date equals the UTC date.

## Fake defaults (ADR-020, ADR-021, ADR-023)

- `FakeMealie`'s ingredient parser succeeds by default, so exact post-import messages are unchanged.
  Parse results and failures are scripted per test.
- `FakeClassifier`'s default dish name is the normalised title itself, so unrelated titles never
  match. Dish-name requests are logged in `requests` under their own kind, `"dishes"`, and can
  fail on their own (`fail_dishes`).
- `FakeUrlFinder` records the names given to `avoid_dishes` on each `FinderCall`.

## Levels and descriptions (ADR-029 to ADR-031)

The delivering task adds these to the fakes under exactly these names, all optional with today's
behaviour as the default:

- `FakeMealie.add_recipe(..., calories: str | None = None, protein: str | None = None)`, and the
  same two fields on `ScrapeResult`; detail and test-scrape send them as `nutrition.calories` and
  `nutrition.proteinContent`.
- `FakeClassifier.levels(name, calorie=None, protein=None, cost=None)` scripts the raw words; an
  unscripted level is left out of the reply.
- `FakeUrlFinder.prefer`; `FinderCall.preferences` and `FinderCall.meals`.
- Fixture `fake_describer` (`FakeDescriber`), wired through `Overrides.describer_factory`:
  `answer(settings: dict, unsupported: bool = False)`, `fail = True`, `calls` (each with
  `.description` and `.today`).

## Sandboxed browser (ADR-024)

- With `FACTORY_SANDBOX=1`, `tests/browser/conftest.py` launches a `--single-process` Chromium per
  test; otherwise one browser serves the session.
- A browser test uses one browser context only (the `page` fixture's). No fixture wider than
  function scope depends on `browser`.

## Deployment files (ADR-026, ADR-028)

- Acceptance tests for `deploy/`, `ct/` and `install/` scripts, the workflows and the README run the
  script with `subprocess` (`bash <script>`) or read the file; they need no HTTP route.
- No real Docker, Proxmox or network: a fake `docker` first on `PATH` with
  `MM_DEPLOY_HEALTH_TIMEOUT=0`. `ct/mealie-manager.sh` runs only with
  `COMMUNITY_SCRIPTS_CORE_DIR` pointing at a fake `core/build.func` under `tmp_path`. No test runs
  the install script or `update_script`; the `proxmox-install` CI job (`tests/ci/`) does.
  Files go under `tmp_path`, and no test calls `sudo`.
- A `shellcheck` test may call `pytest.skip()` only when the binary cannot start. This is the one
  runtime skip allowed, and it is never used for pending work.

## Contract tests

- Tests that create foods or units delete them afterwards, like recipes.
- `tests/contract/conftest.py` skips the module when `MEALIE_TEST_URL` is unset; if
  `MEALIE_TEST_REQUIRED=1` it fails instead. It logs in as Mealie's default admin, creates an
  API token, and cleans up created recipes, mealplans and lists after each test.
- Scrape tests use the fixture page server (`tests/contract/pages/*.html`) at
  `MEALIE_TEST_FIXTURE_BASE_URL`.
- When a contract test shows Mealie behaves differently from `FakeMealie`, fix the fake in the
  same change.

## Performance test

`tests/integration/test_planner_performance.py` builds a synthetic 500-recipe library and asserts
a 7-day, 3-meal plan completes in under 10 s (wall clock, generous margin; no web search).
