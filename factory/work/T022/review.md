# T022 QA Review

Run: RUN-2026-12-01-T022-QA-REV2. Base: af0b3c9. Head: ebfbfed.

## Verdict

Pass With Minor Issues

No blocking issues. `factory/validate all` reproduced: lint, typecheck and test pass (1039 passed, 17 contract skipped, 3 smoke deselected). Non-blocking items are listed under Issues.

## Acceptance Criteria Review

1. **CI runs `factory/validate all` with `MEALIE_TEST_URL` and `MEALIE_TEST_REQUIRED: "1"` against a mealie service.** Pre-existing from PR #11. The task made no `.github/` change (diff stat lists none). The check that the validate job carries both variables is static (the test in criterion 2); the real run is the PR's CI. Not run locally, so this is unproven here.
2. **`test_ci_pins_the_same_mealie_image_and_requires_contract_tests`.** Met. `tests/unit/test_packaging.py:44-56` checks exactly one image tag per file, that the two tags are equal, that the tag matches `vN.N.N`, and that `MEALIE_TEST_URL:` and `MEALIE_TEST_REQUIRED: "1"` are in the validate job. It passes.
3. **No `networkidle` under `tests/browser/`.** Met. `test_browser_tests_do_not_wait_for_networkidle` greps the directory. `test_plan_and_save.py` uses `commit_plan_field`, which waits on elements. Browser tests pass in the full run.
4. **Dockerfile pins uv.** Met. `Dockerfile:4` has `ghcr.io/astral-sh/uv:0.13.10`, and `test_dockerfile_pins_the_uv_image` requires exactly one line with an `x.y.z` tag. The version comes from `human-input.md`, which says it was checked with `docker manifest inspect`. `docker build` was not run here (the CI docker job covers it).
5. **README bind-mount section.** Met. README lines 48-59 give uid 10001, `chown 10001:10001`, that a named volume needs nothing, and a bind-mount `docker run` example. The `10001` matches `useradd --uid 10001` in the Dockerfile.
6. **`.env.example`.** Met. The file is in the diff stat, and `.env` is git-ignored (`.gitignore:13`). Policy denied my read of the file, so I rely on `human-input.md` and the passing test: the key is `change-me` (9 characters, under 32) and the data-dir line is commented out. The README tells the reader to copy it.
7. **ADR-005 and FakeMealie agree.** Met. I spot-checked the ADR-005 table paths (lines 22-32) against the `FakeMealie` routes and the `MealieClient` docstrings and found no mismatch. This is a read-through only. It is not a real-Mealie run, and the existing contract tests are the proof in CI.
8. **`factory/validate all` passes.** Met, reproduced.

Not checked: the contract tests (skip without `MEALIE_TEST_URL`), the CI `docker` job, and the criterion 1 CI run. Criteria 1 and 4 depend on the PR's CI.

## Correctness Pass Findings

1. `tests/browser/conftest.py:35`, a same-value commit would time out. **Confirmed, Low.** If the typed value equals the current value, no `change` event fires, so the marker is never cleared. Both current call sites use values that differ from the defaults. The failure is loud (a timeout), not a silent pass.
2. `tests/browser/conftest.py:29`, the helper handles only date and number-like inputs. **Confirmed, Low.** Selects and checkboxes would misbehave. The helper is documented as for plan-form text, date and number fields, and no caller needs more.
3. `tests/unit/test_packaging.py:54`, the job slice uses `index('  validate:')` and `index('  docker:')`. **Confirmed, Low.** Reordering jobs or renaming `docker` gives a bare `ValueError`, and the slice would be wrong if `docker` came first. The plan accepted this ("a job rename fails the test, which is what the test is for"). Making it fail with a clearer message is optional.
4. `tests/unit/test_packaging.py:62`, the uv pin is not tied to what built `uv.lock`. **Rejected as a defect.** `uv.lock` does not record the uv version, so there is nothing to compare. The plan and the acceptance criterion require only a pinned `x.y.z`, with `latest` rejected, and the test does that.
5. `README.md:27`, `cp .env.example .env` leaves a placeholder that the app rejects. **Confirmed behaviour, non-blocking, and a spec question rather than a defect.** The behaviour is the intended design: the acceptance criterion and the recorded decision (plan Decisions, `factory/decisions.md`) require the placeholder to be under 32 characters so it cannot be used unchanged. No PRD or plan text requires the old one-liner. The README does say what to edit: it names `MEALIE_MANAGER_SECRET_KEY`, the 32+ character rule, and a generator command. It does not show the error text a skipped edit produces. I appended the resolution to `factory/decisions.md`.
6. `tests/unit/test_packaging.py:87`, the README test checks substrings only. **Confirmed, Low.** It checks `10001`, `chown` and `.env.example`, and does not tie the uid to the Dockerfile's `useradd --uid`. The values match today, and the criterion asks only for the documentation to exist.

## Issues

No blocking issues.

Non-blocking:

- **Low.** `commit_plan_field` hangs on a same-value commit and handles only date and number inputs (findings 1 and 2). It does not block because the two call sites work and a failure is a visible timeout.
- **Low.** The CI job slice in the packaging test raises a bare `ValueError` on a rename or reorder (finding 3). It does not block because the test still fails, which is the intent.
- **Low.** The README does not describe the start-up error seen when the placeholder key is left in place (finding 5). It does not block because the README already says what to edit, and rejecting the placeholder is the specified design.
- **Low.** The README test does not tie uid 10001 to the Dockerfile (finding 6). It does not block because the values agree now.
- **Low.** The Dockerfile pin and the uv tag's existence are known only from the human's note and the CI docker job. No local check is possible. It does not block because CI runs the build.

### Follow-ups

One candidate follow-up, small and optional: harden the test helpers and docs. Make `commit_plan_field` skip the wait when the value is unchanged (or assert on it) and say it handles only date and number inputs. Give the CI-job slice a clear failure message. Add a README sentence quoting the secret-key error. Assert in the README test that the uid matches the Dockerfile's `useradd --uid`.

## Test Coverage Review

- CI tag pin and `MEALIE_TEST_REQUIRED`: covered by `test_ci_pins_the_same_mealie_image_and_requires_contract_tests`. It fails if the tags differ or the variables are removed.
- uv pin: covered by `test_dockerfile_pins_the_uv_image`. It fails on `latest`.
- `.env.example`: covered by `test_env_example_has_a_placeholder_key_and_no_real_secret`. It fails if the key is missing or 32+ characters.
- README bind-mount docs: covered by a substring test (weak but adequate, see finding 6).
- `networkidle` removal: covered by a grep test. The replacement helper is exercised by the browser test, which passed in the full run and in Build's repeated runs (three passes, a small sample for flakiness).
- ADR-005 and FakeMealie agreement: read-through only, no new test. The contract tests would check it in CI against real Mealie, but they skipped locally.
- No earlier acceptance test file was touched. The only edit to an existing test is the browser flow replacing `networkidle` with the helper, and its assertions are unchanged.
