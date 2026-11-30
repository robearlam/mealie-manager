# T015 Plan: Mealie scrape preview and import

Run: RUN-2026-11-30-T015-PLAN. Task: `factory/backlog/tasks/T015-mealie-scrape-and-import.md` (Epic E6, Milestone M2, depends on T010). Base commit `fc3e8c10d19def39ee31859471d1d9e5e7c6c723`.

## Goal

Add the two Mealie calls web suggestions need (PRD F06, F07, F09; ADR-005): `MealieClient.test_scrape(url)`, a preview that writes nothing, and `MealieClient.create_from_url(url)`, which imports the page as a recipe and returns its slug. `FakeMealie` gets a handler for each endpoint, and the contract suite gets tests for both, backed by a fixture page server. Nothing decides when to call them; that is T017, T018 and T019.

## Acceptance Criteria

1. `test_scrape(url)` posts `{"url": url, "useOpenAI": false}` to `api/recipes/test-scrape-url` with a 30 s timeout and returns `ScrapePreview(name, ingredients, servings, url)`. `url` is the string passed in. `ingredients` are `IngredientLine`s with empty ones dropped. `servings` follows `_servings`.
2. `test_scrape` raises a `MealieError` subclass for each of these:
   - Mealie returns 401 or 403 (`MealieAuthError`).
   - Mealie returns another non-2xx status (`MealieApiError(status)`).
   - A transport error (`MealieUnreachableError`).
   - A body that is not JSON, or not an object (`MealieApiError`).
   - A reply with a missing or blank `name` (`MealieApiError(200, ...)`).
   - A reply with no usable ingredient line (`MealieApiError(200, ...)`).
3. `create_from_url(url)` posts `{"url": url, "includeTags": false}` to `api/recipes/create/url` with a 30 s timeout, once. It returns the slug from Mealie's JSON-string reply. A duplicate (409), a scrape failure (400), a 401/403, a 5xx, a transport error, or a reply that is not a non-empty string raises the matching `MealieError` subclass.
4. Neither call is retried, including on a connect error or 502/503/504.
5. `test_scrape` leaves `fake_mealie.writes` empty. `create_from_url` adds exactly one write. Both are recorded in `fake_mealie.requests`.
6. After `create_from_url(url)` against the fake, `get_recipe(slug).org_url == url`. This is what AT-013 relies on later.
7. Errors reuse the existing `MealieError` classes and their `user_message`s. No new error class, and no new user-facing string.
8. Mealie's camelCase names (`recipeIngredient`, `recipeServings`, `useOpenAI`, `includeTags`) appear only in `clients/mealie.py`. The fake and tests may use them as Mealie's wire format.
9. `FakeMealie`:
   - Unknown URL: `test-scrape-url` and `create/url` answer 400.
   - Wrong key: both answer 401.
   - A page with an empty name or empty ingredients: `test-scrape-url` returns 200 with that content.
   - A URL already imported (same `org_url`): `create/url` answers 409.
10. Contract tests cover both methods against the pinned Mealie and the fixture page server. They skip without `MEALIE_TEST_URL`, and without `MEALIE_TEST_FIXTURE_BASE_URL` too, unless `MEALIE_TEST_REQUIRED=1`, which fails instead. They leave no created recipe behind.
11. `factory/validate all` passes.

PRD acceptance tests this task turns on: none (the task says None). The F06 to F09 web tests, including AT-013, stay pending with their skip markers untouched until T017 and T018.

## Design

### API contract (Mealie, inside `clients/mealie.py`)

| Call | Request | Success | Failure mapping |
|---|---|---|---|
| `test_scrape(url) -> ScrapePreview` | `POST api/recipes/test-scrape-url`, JSON `{"url", "useOpenAI": false}`, timeout 30 s | 200 JSON object: `name`, `recipeIngredient` (list), `recipeServings` | 401/403 -> `MealieAuthError`; other non-2xx -> `MealieApiError(status, text[:200])`; transport error -> `MealieUnreachableError`; non-JSON or non-object -> `MealieApiError(status, ...)`; blank name or no ingredient lines -> `MealieApiError(200, "page has no recipe name" / "page has no ingredients")` |
| `create_from_url(url) -> str` | `POST api/recipes/create/url`, JSON `{"url", "includeTags": false}`, timeout 30 s | 201 with a JSON string (the slug) | same mapping; 409 (duplicate) and 400 (scrape failed) are `MealieApiError`; a reply that is not a non-empty string -> `MealieApiError(status, "missing slug")` |

Real Mealie sometimes reports a failed scrape as 200 with an empty recipe. The blank-name and no-ingredients checks cover that case.

### Data model (domain, in `domain/models.py`)

```python
@dataclass(frozen=True, slots=True)
class ScrapePreview:
    """What Mealie's test-scrape found at a URL; nothing was written."""
    name: str
    ingredients: tuple[IngredientLine, ...]
    servings: int | None
    url: str
```

An ingredient line counts as usable when `food_name` or `text` is non-empty. `_ingredient_line` already maps `food.name`, then `note`, `display`, `originalText`.

### Fake surface (`tests/fakes/fake_mealie.py`)

- Routes: `("POST", "/api/recipes/test-scrape-url")` and `("POST", "/api/recipes/create/url")`. `handle` already treats the first as non-writing and records the second in `writes`.
- Test-scrape body: `{"url"}` is required, otherwise `UnexpectedRequestError`. Unknown URL: 400 `{"detail": {"message": "Recipe scraping failed", "error": true}}`. Known URL: 200 with `name`, `slug`, `recipeServings` (float or 0.0), `orgURL`, and `recipeIngredient` rows shaped like `_get_recipe`'s (`note`, `display`, `originalText`, `food` null).
- Create body: unknown URL gives 400. An existing recipe with `org_url == url` gives 409 `{"detail": {"message": "Recipe already exists"}}`. Otherwise it appends a `FakeRecipe` through `add_recipe(name, ingredients, servings, org_url=url)`. If the slug is taken it appends `-1`, `-2` ... as Mealie does. It answers 201 with `json=<slug>`.
- A page with an empty name imports as a failure: `create/url` answers 400, since Mealie cannot make a nameless recipe.
- Update the module docstring to list both endpoints.

## Approach

`clients/mealie.py`:
- Add `SCRAPE_TIMEOUT = httpx.Timeout(30.0)`.
- Split `_post_json` into `_post(path, payload, timeout=None) -> httpx.Response`, which holds the transport-error and 401/403/non-2xx mapping, and a thin `_post_json` that parses with the existing "empty dict on bad JSON" behaviour. Existing callers' behaviour is unchanged and their tests keep passing.
- `test_scrape` calls `_post(..., SCRAPE_TIMEOUT)`, then parses the body itself. It must not use `_post_json`, because a non-JSON body there becomes `{}` and Mealie's answer would be silently accepted. Parse failures raise `MealieApiError`. Helper `_scrape_preview(body, url)` does the mapping and the two emptiness checks, keeping each function under about 40 lines.
- `create_from_url` calls `_post(..., SCRAPE_TIMEOUT)`, parses JSON, and requires a non-empty `str`.

`domain/models.py` adds `ScrapePreview`. No other production file changes. No migration, route, template or dependency.

Tests and fakes:
- `tests/fakes/fake_mealie.py`: handlers as designed.
- `tests/unit/test_mealie_client_scrape.py` (new): client tests with the `_scripted` pattern of `test_mealie_client_writes.py`, plus tests against `FakeMealie`.
- `tests/unit/test_fake_mealie.py`: fake behaviour tests, in this file or a sibling.
- `tests/contract/conftest.py`: the `fixture_base_url` session fixture and an HTTP server over `tests/contract/pages/`.
- `tests/contract/pages/` (new): `lentil-soup.html` and `no-recipe.html`.
- `tests/contract/test_mealie_scrape.py` (new).

## Slices

1. Domain type. Add `ScrapePreview` to `domain/models.py`.
2. Client. Add `SCRAPE_TIMEOUT`, refactor `_post_json` onto `_post`, and add `test_scrape`, `_scrape_preview` and `create_from_url`. Run the existing client tests to prove the refactor is neutral.
3. Fake. Add both handlers and update the docstring.
4. Unit tests. Client behaviour with scripted transports, then end to end against the fake: writes, `org_url`, 400/401/409, empty pages.
5. Contract harness. Add the fixture page server and the two pages to `tests/contract/`.
6. Contract tests. Add `tests/contract/test_mealie_scrape.py`. They cannot run in the factory, so Build checks only that they collect and skip.
7. Run `factory/validate all`.

## Test Plan

Unit tests in `tests/unit/test_mealie_client_scrape.py`:

| Criterion | Test |
|---|---|
| 1 | `test_scrape_posts_url_with_30s_timeout_and_returns_preview`: checks the method, path, body, `request.extensions["timeout"]`, and that `ScrapePreview` fields, the echoed URL, servings (`3.0` gives 3, `0` gives None) and dropped empty lines are right |
| 2 | One test each: 401, 403, 500, `httpx.ConnectError` and `ReadTimeout` (`MealieUnreachableError`), non-JSON body, JSON list body, blank name, `recipeIngredient: []`, and only blank lines. Each asserts the exception class and `user_message` |
| 3 | `test_create_from_url_posts_body_and_returns_slug`, and one failure test each for 409, 400, 401, 500, unreachable, a non-string reply and an empty string |
| 4 | `test_scrape_calls_are_not_retried`: a scripted 503 then a 200 raises on the first answer, with exactly one call recorded. The same test covers `ConnectError` |
| 5 | Against `FakeMealie`: `test_scrape_writes_nothing` asserts `writes == []` and one entry in `requests`. `test_create_from_url_is_one_write` asserts `len(writes) == 1` |
| 6 | `test_imported_recipe_has_org_url`: `create_from_url`, then `get_recipe(slug).org_url == url` and the ingredient lines survive |
| 7, 8 | Mapping tests above assert `user_message`. A text check asserts `useOpenAI`, `includeTags` and `recipeIngredient` do not appear in any `src/` file other than `clients/mealie.py` |
| 9 | Fake tests: unknown URL (400 on both), wrong key (401), empty-ingredient page (200 on test-scrape and rejected by the client), duplicate import (409 and no second recipe), slug collision gets a suffix |

The existing `test_mealie_client_writes.py` and `test_fake_mealie.py` suites must pass unchanged. The fake's "unknown endpoint" test in `test_fake_mealie.py` must use a path that still has no handler.

Contract tests in `tests/contract/test_mealie_scrape.py` (criterion 10):
- `test_test_scrape_reads_the_fixture_recipe_and_writes_nothing`: the preview name, ingredients and URL are right, and the recipe count in `mealie_http` is unchanged.
- `test_test_scrape_of_a_page_without_a_recipe_raises_mealie_error`.
- `test_create_from_url_imports_and_sets_org_url`: slug returned, `GET /api/recipes/{slug}` has `orgURL` equal to the URL and the ingredients. The `mealie_http` fixture deletes the recipe afterwards.
- `test_create_from_url_twice_raises_mealie_error`.

Harness: a session fixture starts a stdlib `ThreadingHTTPServer` serving `tests/contract/pages/` on `0.0.0.0` at the port parsed from `MEALIE_TEST_FIXTURE_BASE_URL`, and returns that base URL. It skips if the variable is unset, or fails when `MEALIE_TEST_REQUIRED=1`. If the pinned Mealie rejects private addresses, the happy-path tests assert the error path instead (ADR-005 consequence) and the plan's Decisions note it. The first real run (T022) may expose differences, such as the status of a failed scrape or a duplicate. The fake is fixed in the same change.

## Risks

- **Real Mealie's wire shape differs from the plan.** Examples are the failed-scrape status, whether `recipeServings` is present in the test-scrape reply, and the duplicate status. Mitigation: the client treats a failure as any non-2xx or an empty 200. The contract tests and T022 confirm it, and the fake is fixed if it differs.
- **`_post_json` refactor regresses the save writes.** Mitigation: the existing write tests run first in slice 2, and the refactor moves code without changing any branch.
- **A private-address block in Mealie stops the scrape happy path in CI.** Mitigation: ADR-005 allows falling back to the error-path assertions. Record it in the build notes if it happens.
- **The fixture server's port must be reachable from the Mealie container.** The bind address and `MEALIE_TEST_FIXTURE_BASE_URL` come from the environment, and CI wiring is T022's.
- **The contract tests cannot run here.** They are unproven until T022. They must at least pass collection and mypy.

## Decisions

Appended to `factory/decisions.md` under "T015 Plan (RUN-2026-11-30-T015-PLAN)":

- `test_scrape` returns a new `ScrapePreview` that reuses `IngredientLine`, so T017 can derive keys with the existing code.
- A page with no name or no ingredients raises the existing `MealieApiError(200, ...)`. No new error class, per the task's "existing messages" criterion.
- `test_scrape` echoes the caller's URL, not Mealie's.
- `create_from_url` returns the slug from Mealie's JSON-string reply, and anything else is an error.
- Both calls POST once with a 30 s timeout, never retried (ADR-005).
- `FakeMealie` answers 409 for a duplicate `org_url` and 400 for an unknown page, to be confirmed by the contract test.
- The contract fixture page server is built here as a stdlib `http.server` session fixture, since ADR-003 specifies it and no pages exist yet.
- Fix pass (RUN-2026-11-30-T015-BUILD-3): real Mealie v2.8.0 answers 500 for `test-scrape-url` and `create/url` on a local address (SSRF protection, `InvalidDomainError`), so the scrape contract tests against the fixture server assert `MealieApiError` status 500 and that the recipe count is unchanged, for both the recipe page and the no-recipe page. `FakeMealie.mark_local(host)` makes the fake answer 500 for that host on both calls; the happy paths stay covered by unit tests against the fake using a public-looking URL. This is the error-path fallback the plan's Harness section anticipated.
