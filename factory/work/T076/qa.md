# QA Review — T076: Docker builds pass the version

Task: T076
Run: RUN-2026-12-09-T076-QA

## Verdict

Pass With Minor Issues

## Acceptance Criteria Review

- AT-067 enabled with only the four skip markers removed (plus the now-unused `pytest` import), and passing. `factory/validate all` reproduced: lint, typecheck, test all pass (2041 passed, 32 skipped). `factory/backlog/acceptance.toml` marks AT-067 enabled.
- Tagged checkout prints `+ docker build --build-arg APP_VERSION=0.2.0 -t mealie-manager:local <root>`, no pull, one `docker run` with `-p 9000:8000`: `test_f66_dry_run_build_passes_the_tagged_version`. Pass.
- Dev version after the tag, and 0.0.0 with no `.git` (exit 0): the other two f66 tests. Pass.
- Helper missing or failing gives 0.0.0 and exit 0: `test_build_without_the_version_helper_uses_version_zero` (deploy.sh at `deploy/docker/deploy.sh:191-193`, `|| version=""` plus `${version:-0.0.0}`). Pass.
- Lookup is not wrapped in `run`, so a dry run shows the real version. Pass.
- No `--build`: output unchanged, covered by `test_f66_without_build_nothing_changes`. Pass.
- AT-061 build-line test removed; the integration assertion is updated. Pass.
- `docker-compose.yml` has `build.context: .` and `args.APP_VERSION: ${APP_VERSION:-0.0.0}`, checked by `tests/integration/test_compose_version.py`. Pass.
- Mode 100755: the diff shows `index 5bc7468..2f2d1d4 100755`, so the mode is unchanged. The shellcheck test is part of the suite and passed. I could not run shellcheck directly, and it does not skip unless the binary cannot start.

No CI workflow changes. No mockup is named by the task, so no screen check applies.

## Correctness Pass Findings

1. `deploy.sh:192`, the silent 0.0.0 fallback. Rejected as a defect. The plan decided this ("never fails the script, and the lookup prints nothing of its own"), and the acceptance criteria require it. A warning is a spec question and non-blocking. Recorded in the decision log.
2. The deleted `test_f60_dry_run_build_builds_this_checkout`. Rejected. The test was superseded by AT-067, and the plan lists its removal. `_deploy` in the f66 file asserts `list(work.iterdir()) == []`, and the tagged test asserts `-p 9000:8000` and the image on the run line. Nothing it covered is lost.
3. The compose default of 0.0.0. A spec question, non-blocking. The plan accepts it in Risks, and T078 documents setting `APP_VERSION`. Recorded in the decision log.
4. The compose test matches raw text. Confirmed as a brittleness nit, non-blocking. The plan chose text over adding a YAML dependency. The test would fail loudly on a reformat, not pass silently.

## Issues

No blocking issues.

1. Low, non-blocking: `tests/integration/test_compose_version.py` is sensitive to indentation and key order (finding 4). It fails loudly and does not hide a defect.
2. Low, non-blocking: nothing warns the user when the version lookup falls back to 0.0.0 (finding 1), and plain `docker compose up --build` stamps 0.0.0 (finding 3). Both are as designed.

## Test Coverage Review

- Every criterion has a test that fails without the change: the four f66 acceptance tests, the updated build-line assertion, the helper-missing test and the compose test.
- No new acceptance test defines its own stand-in of an internal interface. They use `FakeHost` and the shared helpers.
- Contract of earlier tests: the only earlier acceptance change is the deleted AT-061 test, which AT-067 supersedes. No active assertion was weakened.

## Follow-ups

Candidate follow-up task (optional): parse `docker-compose.yml` with a YAML loader in `test_compose_version.py`, and print a stderr note when `deploy.sh --build` falls back to 0.0.0. Neither is needed now.
