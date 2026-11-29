# T003 Build: Mealie connection settings

Run: RUN-2026-11-30-T003-BUILD-2 (fix pass). Plan: `factory/work/T003/plan.md`.

## Summary

Fix pass for the one blocking QA issue: the Mealie settings form submits via HTMX and the routes return 422 on validation failure, but htmx 2.0.4 does not swap 4xx responses by default, so with JS on the errors (blank key on first save, `ftp://` URL) were invisible.

- `base.html` now carries a `<meta name="htmx-config">` with a `responseHandling` list. It swaps 422 (`"error": false`) and keeps htmx's defaults for everything else (204 no swap, 2xx/3xx swap, other 4xx/5xx error with no swap). It needs no inline script. The routes still return 422.
- New test `test_htmx_swaps_422_validation_responses` in `tests/integration/test_web_shell.py` renders `base.html`, parses the meta config, and asserts that 422 has `swap: true` and comes before the generic `[45]..` rule.

The original nine plan slices (done in the first pass) are unchanged: `security.py` encryption and masking, `MealieClient.about`/`recipe_count`, `FakeMealie` `GET /api/recipes`, `MealieSettingsService`, `MealieForm`, the `/settings` routes and templates, and the contract harness.

## Files Changed (this pass)

- `src/mealie_manager/web/templates/base.html`
- `tests/integration/test_web_shell.py`

## Validation Evidence

- `factory/validate all`: PASS (3/3).
  - lint: PASS (ruff check and format check, 77 files).
  - typecheck: PASS (mypy strict, 73 source files).
  - test: PASS, 162 passed, 68 skipped, 0 failed. The skips are pending acceptance tests for later features and the 4 contract tests (`MEALIE_TEST_URL` is not set).
- An earlier run in this pass failed because the new test imported `bs4`, which is not installed. I switched it to the project's `Page` helper (`tests/acceptance/helpers.py`).

## Acceptance Tests Enabled

AT-001 (`tests/acceptance/test_f01_mealie_connection.py`) was enabled in the first pass, with `enabled = true` in `factory/backlog/acceptance.toml`. All three tests still pass.

## Assumptions and follow-ups

- The test checks the config in the rendered page. It does not run htmx in a browser. Browser coverage of the settings form is outside this fix's scope.
- Earlier assumptions are unchanged: `security.py` does not import `web/messages.py`, a Mealie 403 shows "(401)", and the contract harness is untested until CI has Mealie.
