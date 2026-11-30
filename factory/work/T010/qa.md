# T010 QA Review: Packaging and browser flows

Run: RUN-2026-11-30-T010-QA

## Verdict

Pass With Minor Issues

No blocking defect in what was delivered. `factory/validate all` reproduced: lint, typecheck and test pass (548 passed, 36 skipped; contract tests skip without `MEALIE_TEST_URL`). The CI half of the task (criteria 1 in part, 6 in part, 7) is not delivered. Build could not edit `.github/` (guarded), so I treat it as a spec/environment gap needing a human or factory follow-up, not as a reason to send work back to Build (see Issues 1). Milestone 1 should not be called fully proven until that follow-up lands and CI has run against real Mealie.

## Acceptance Criteria Review

1. Docker build and run, `/healthz`, README commands, CI `docker` job: PARTIAL. Dockerfile has `python:3.12-slim`, non-root `USER app` (uid 10001), `VOLUME /data`, `EXPOSE 8000`, a single-worker `--factory` uvicorn CMD and a urllib `HEALTHCHECK` on `/healthz`. `/healthz` exists at `src/mealie_manager/web/routes/health.py`. README gives the build, run and curl commands. The CI `docker` job is absent and `docker build` was never run (no Docker for agents). Unverified.
2. Missing secret key: MET statically. Compose uses `${MEALIE_MANAGER_SECRET_KEY:?Set ...}`. The app's own refusal is covered by the existing config tests (not re-read this round).
3. Browser test 1: MET. `tests/browser/test_setup_and_login.py` covers setup, logout, wrong password (`login-error`), right password (`plan-form`). Passed in the full run.
4. Browser test 2: MET. `tests/browser/test_plan_and_save.py` connects Mealie, makes a 2-day plan, clears a slot, saves, asserts `save-status`, `save-result-...`, then the fake's one entry and one list with the en-dash name and the recipe id. Fake state is read after the UI assertions.
5. Browser marker, localhost only, under 30 s: MET. Both are marked through the directory hook and run in the normal `factory/validate test`. The build reports about 2 s together.
6. `test_packaging.py`: PARTIAL. Dockerfile, healthcheck, compose and README checks exist and pass. The compose/CI Mealie tag-equality check is missing because CI was not edited.
7. CI pinned Mealie service, wait step, `MEALIE_TEST_URL`, `MEALIE_TEST_REQUIRED=1`: NOT MET. `.github/workflows/ci.yml` is unchanged (single job, Chromium install only). The corresponding test is also not written.
8. README sections: MET. Covers what it is, requirements, environment variables, compose, tests and contract tests, and backup. Test asserts the key phrases.
9. M1 acceptance tests enabled: MET. `tests/unit/test_acceptance_enabled.py` checks every M1 entry is enabled and its file has no `pytest.mark.skip`. No earlier acceptance test file was touched (the diff shows only new files and the `tests/conftest.py` addition), so there is no contract regression.
10. `factory/validate all`: MET (reproduced).

`.env.example` (plan Design) was not created; the README generates `.env` with a one-line command instead. This is not an acceptance criterion.

## Correctness Pass Findings

1. `Dockerfile:3` uv from `ghcr.io/astral-sh/uv:latest`, unpinned: confirmed, non-blocking. Builds are not reproducible. The plan itself said only `ghcr.io/astral-sh/uv`. Low.
2. `Dockerfile:21` bind-mounted `/data` is root-owned so the non-root user cannot write; README silent: confirmed as a documentation gap. Compose uses a named volume, which takes ownership from the image, and the plan notes this. A user bind-mounting `/data` would hit a permissions error. Low, non-blocking.
3. `docker-compose.yml:21` `depends_on` without healthcheck: confirmed but harmless. The manager only contacts Mealie when the user saves a connection, never at start-up. Rejected as a defect; Low cleanup at most.
4. `tests/browser/test_plan_and_save.py:24` `networkidle` for HTMX waits: confirmed, non-blocking. Playwright discourages it, and the build notes say it is needed because the form re-renders on change. The tests passed in two full runs. A web-first wait on the swapped element would be sturdier. Low.
5. `tests/conftest.py:62` `live_server` swallows thread startup exceptions: partly rejected. If the server fails to start, `assert server.started` fails after 5 s with a clear message, so the test cannot pass falsely. The thread's own traceback is only printed as a warning. Low.
6. `tests/browser/conftest.py:10` global `pytest_collection_modifyitems` marks by nodeid substring: rejected as a defect. A conftest hook sees the whole session, but the `tests/browser` substring check restricts the marker to that directory, which is the same pattern as `tests/contract/conftest.py`. Low.

## Issues

1. Non-blocking (spec question, Medium): CI is not updated. Missing: pinned Mealie service, wait step, `MEALIE_TEST_URL`, `MEALIE_TEST_REQUIRED=1`, the `docker` job, and the compose/CI tag-equality test (criteria 1 part, 6 part, 7). This is not a defect in the delivered code, and Build is blocked from `.github/` by the factory guard, so another Build round cannot fix it. It does leave three things unproven: the Docker image builds, tag `v2.8.0` exists, and the T009 add-recipe-to-list path works against real Mealie. A human or the factory must apply the change. Recorded in `factory/decisions.md`.
2. Non-blocking (Low): README does not say a bind-mounted `/data` must be writable by uid 10001.
3. Non-blocking (Low): uv image unpinned.
4. Non-blocking (Low): `networkidle` waits in browser test 2.
5. Non-blocking (Low): no `.env.example`; README covers it by command.

## Test Coverage Review

- Browser flows: both would fail without the feature, and the assertions check UI state and then fake state.
- Packaging: static text checks only. They would catch removal of `USER`, `VOLUME`, `EXPOSE`, the CMD flags, the healthcheck and the compose key requirement. They cannot catch a broken build. Not run: `docker build`, container health, real-Mealie contract tests (36 skipped). Criteria 1 and 7 depend on those.
- Acceptance-enabled check is sound and fails loudly if a marker returns.
- No earlier acceptance assertions were weakened.

## Follow-ups

Candidate follow-up task, "T010b CI for packaging and contract tests" (a human or the factory, since agents are guarded from `.github/`):

- Edit `.github/workflows/ci.yml`: add a `mealie` service pinned to the same tag as compose, a wait step, and `MEALIE_TEST_URL` and `MEALIE_TEST_REQUIRED: "1"` on the validate step. Add a `docker` job that builds the image, polls `/healthz`, and checks that it refuses to start without the key.
- Add `test_ci_pins_the_same_mealie_image_and_requires_contract_tests` (tag equality and the required env).
- Fix anything the first real-Mealie contract run exposes, including the T009 save path.
- Pin the uv image, document bind-mount ownership, add `.env.example`, replace `networkidle` with element waits.
