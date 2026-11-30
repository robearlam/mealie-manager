# T015 Build: Mealie scrape preview and import

Run: RUN-2026-11-30-T015-BUILD. Base commit `fc3e8c10d19def39ee31859471d1d9e5e7c6c723`.

## Summary

Implemented the plan's slices in order.

- Added `ScrapePreview` to `domain/models.py`.
- In `clients/mealie.py`, added `SCRAPE_TIMEOUT` (30 s), a `_post` helper that holds the transport and 401/403/non-2xx mapping, and `_post_json` rebuilt on top of it with unchanged behaviour. Added `test_scrape`, `_scrape_preview` and `create_from_url`. Neither call is retried. They reuse the existing error classes, and there is no new user-facing string.
- `FakeMealie` now handles `POST /api/recipes/test-scrape-url` and `POST /api/recipes/create/url`:
  - Both answer 400 for a URL not in `pages`, and 401 for a wrong key.
  - `create/url` answers 409 for a duplicate `org_url`, 400 for a nameless page, and gives a colliding slug a `-1`, `-2` ... suffix.
  - The fake docstring is updated.
- Unit tests: `tests/unit/test_mealie_client_scrape.py`. The existing `test_non_get_is_a_write_but_test_scrape_is_not` still passes unchanged, because an empty body still raises `UnexpectedRequestError`.
- Contract harness and tests:
  - `fixture_base_url` session fixture: a stdlib `ThreadingHTTPServer` over `tests/contract/pages/`. It skips without `MEALIE_TEST_FIXTURE_BASE_URL`, or fails with `MEALIE_TEST_REQUIRED=1`.
  - Pages: `lentil-soup.html`, `no-recipe.html`.
  - Tests: `tests/contract/test_mealie_scrape.py`. They collect and skip here.
- The plan's headings matched the expected format. No change was needed.

## Files Changed

- `src/mealie_manager/domain/models.py`
- `src/mealie_manager/clients/mealie.py`
- `tests/fakes/fake_mealie.py`
- `tests/unit/test_mealie_client_scrape.py` (new)
- `tests/contract/conftest.py`
- `tests/contract/test_mealie_scrape.py` (new)
- `tests/contract/pages/lentil-soup.html` (new)
- `tests/contract/pages/no-recipe.html` (new)
- `factory/work/T015/build.md`

## Validation Evidence

- `factory/validate all`, round 1: lint FAIL (ruff SIM117 nested `with` in `tests/contract/test_mealie_scrape.py`). Fixed.
- `factory/validate all`, round 2: PASS (3/3).
  - lint: ruff check and format passed (124 files formatted).
  - typecheck: mypy strict, no issues in 119 source files.
  - test: 657 passed, 41 skipped. The skips include the 4 new contract tests (no `MEALIE_TEST_URL`) and the pending acceptance tests.
- The contract tests could not run against a real Mealie in this environment. They are unproven until T022.

## Acceptance Tests Enabled

None. The task's `Acceptance tests:` line is None. The F06 to F09 web tests, including AT-013, stay pending with their skip markers untouched, and `factory/backlog/acceptance.toml` is unchanged.

## Assumptions and follow-ups

- The wire shapes for a failed scrape (400), a duplicate (409) and `recipeServings` in the test-scrape reply are unconfirmed against real Mealie. T022 should check them and fix the fake in the same change if they differ.
- If the pinned Mealie rejects private-address fixture URLs, the contract happy-path tests will need to assert the error path instead (ADR-005).
