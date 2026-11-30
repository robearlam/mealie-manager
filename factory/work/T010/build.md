# T010 Build: Packaging and browser flows

Run: RUN-2026-11-30-T010-BUILD

## Summary

Added the `live_server` fixture and two Playwright browser tests (first-run setup and login;
connect Mealie, generate, clear a slot, save), the Dockerfile, `.dockerignore`, compose file with a
pinned Mealie, a README, and static packaging and acceptance-enabled tests. Commit 3286ca8.

Not done, blocked by the factory guard or permissions:

- `.github/workflows/ci.yml` (plan criterion 7, the Mealie service, wait step,
  `MEALIE_TEST_REQUIRED=1`, and the `docker` job): Bash and edit access to `.github/` is denied to
  Build. The CI test `test_ci_pins_the_same_mealie_image_and_requires_contract_tests` was therefore
  not written. A human or the orchestrator must make that change.
- `.env.example` (Write denied by a deny rule). The README generates `.env` with a one-line
  command instead.
- Docker is not available to agents, so `docker build` and the health check were not run. Only the
  static packaging tests cover the Dockerfile until CI gains the `docker` job.

## Files Changed

- `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `README.md` (new)
- `tests/conftest.py` (`live_server` fixture, `LiveServer`)
- `tests/browser/{__init__,conftest,test_setup_and_login,test_plan_and_save}.py` (new)
- `tests/unit/test_packaging.py`, `tests/unit/test_acceptance_enabled.py` (new)

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (108 source files); test pass:
  548 passed, 36 skipped (contract tests skip without `MEALIE_TEST_URL`), 2 of the passed are the
  browser tests, about 2 s together.
- `uv run --locked playwright install chromium` was needed once (Chromium was missing locally).
- `factory-verify headings build.md` reports Summary, Files Changed, Validation Evidence,
  Acceptance Tests Enabled; the plan's headings (Goal, Acceptance Criteria, ...) match the
  planner's own list, not the plan template. Noted as carried forward.

## Acceptance Tests Enabled

None newly. AT-001 to AT-008 were already enabled; `tests/unit/test_acceptance_enabled.py` asserts
every M1 entry is enabled and its file has no `pytest.mark.skip`.

## Assumptions and follow-ups

- Mealie tag `v2.8.0` is unverified; compose is the only place it appears until CI is edited, and
  CI must use the same tag (the planned equality test needs the CI edit).
- The T009 add-recipe-to-list path has still never run against real Mealie; first CI run with
  `MEALIE_TEST_REQUIRED=1` will show it.
- Browser test 2 waits for `networkidle` after each plan-form field change because the form
  re-renders over HTMX on change and otherwise races with the next fill.
