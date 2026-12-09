# QA Review — T068: Publish the image to GHCR from CI

Task: T068
Run: RUN-2026-12-09-T068-QA

## Verdict

Pass With Minor Issues

No blocking issues. The three items under Issues are limits of the specified tagging design, not departures from it.

`factory/validate all` reproduced: PASS (3/3). Lint passed (261 files formatted), typecheck passed (256 source files), test 1931 passed, 48 skipped, 12 deselected. The skips shown are contract tests with `MEALIE_TEST_URL` unset.

**Not run: the workflow itself.** No image was built or pushed. These depend on the first real run after the merge:

- the push to `ghcr.io` with `GITHUB_TOKEN`
- the amd64 and arm64 builds
- the tags and OCI labels that `docker/metadata-action` actually produces (checked here against its configuration and documented behaviour only)
- whether the Git credential may push a workflow file

Check by hand that the Image workflow succeeds and `ghcr.io/robearlam/mealie-manager:latest` appears.

## Acceptance Criteria Review

Task criteria:

- AT-060 enabled and passes: met. The test diff removes the five skip markers and the unused `import pytest` only. `acceptance.toml` has `enabled = true`. No pending skip in the full run.
- Runs on a push to `main` and `v*` tags, not on pull requests: met (`image.yml:4-7`, `push` is the only trigger).
- Logs in with `GITHUB_TOKEN` only, with `contents: read` and `packages: write`: met (`image.yml:9-11`, `20-24`). No other secret is named.
- Tags and the three OCI labels from `docker/metadata-action`, `latest=false`: met in configuration (`image.yml:25-42`). `source`, `revision` and `version` are the action's default labels and are passed through `steps.meta.outputs.labels`. On `main` the version label comes from the `latest` rule, and on a version tag from the semver rule, as the PRD says.
- Publish reported as not run: met (`build.md` Summary).
- `factory/validate all` passes: met (reproduced).

Further plan criteria:

- Separate workflow (AC1) with the image name, both platforms, `push: true` and the checked-out `Dockerfile` (AC4): met. `context: .` is at `image.yml:37`.
- Six actions at the stated major versions, once each (AC6): met.
- `ci.yml`, `Dockerfile`, `docker-compose.yml` unchanged (AC7): met. The diff touches only `image.yml`, `acceptance.toml` and the F59 test.

Plan, ADR-026 and standards: `image.yml` matches the plan's Design block, and its `images`, `flavor` and `tags` match ADR-026.

`.github/` change: one new file, required by the task. CI is not weakened: `ci.yml` is untouched, there is no `pull_request` trigger, and the only secret goes to the login step. Publishing without waiting for `ci.yml` is accepted in ADR-026. The `Dockerfile` copies named files and `src` only, so the checkout's `.git` directory and its credential do not enter the published image.

No mockup is named, so there is no screen comparison. No earlier increment's acceptance test was touched.

## Correctness Pass Findings

All three were judged by reading. None was run.

1. `image.yml:32`, no concurrency group, so `latest` can end on an older commit: **confirmed behaviour, spec question** (Issue 1). The T068 plan decided to omit the group and lists this risk.
2. `image.yml:33`, the `sha-` tag can be overwritten by a later version tag on the same commit: **confirmed behaviour, spec question** (Issue 2). PRD 011 F1 requires the `sha-` tag on both pushes.
3. `image.yml:7`, a non-version `v*` tag runs green and publishes only the `sha-` tag: **accepted as described, spec question** (Issue 3). The PRD and AT-060 fix the `v*` trigger.

## Issues

1. Non-blocking, Medium, spec question: two pushes to `main` whose builds finish out of order, or a re-run of an old `main` run, leave `latest` on the older commit with both runs green. Does not block: it contradicts a recorded Plan decision, it needs overlapping or manually re-run builds, and re-running the newest run repairs it.
2. Non-blocking, Low, spec question: pushing `vX.Y.Z` on a commit already built from `main` rebuilds it and moves `sha-<commit>` to the new digest and version label. Does not block: this is the tag set the PRD asks for, and nothing promises that `sha-` tags are immutable.
3. Non-blocking, Low, spec question: a tag such as `v1.x` publishes no version tag and does not fail. Does not block: tags are pushed by hand, `latest` does not move, and the plan lists it as a risk.

Each resolution is in the decision log.

## Test Coverage Review

- The five AT-060 tests parse `image.yml` and cover triggers, permissions and login, image name, platforms, push and labels, tag rules and `latest=false`, and action pins. All would fail without the file (`build.md` records 5 failures before it was written).
- `context: .` and the unchanged `ci.yml`, `Dockerfile` and `docker-compose.yml` have no test in this file. Checked by reading the file and the diff.
- The tests cannot show that the workflow runs (see Verdict).
- No fakes or stand-ins are involved, so the D-044 rule is not triggered.

## Follow-ups

Candidate task, "Keep `latest` on the newest `main` build" (Issue 1): add a workflow-level concurrency group keyed on the ref, with `cancel-in-progress: false`. Trade-off to decide first: GitHub keeps only one waiting run per group, so a commit overtaken while waiting would get no `sha-` image. It would not stop a manual re-run of an old run from moving `latest` back.
