# QA Review — T078: Say how to release in the README

Task: T078
Run: RUN-2026-12-10-T078-QA
Date: 2026-12-10

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test all pass (2052 passed, 21 skipped, 12 deselected). The remaining issues are all non-blocking.

## Acceptance Criteria Review

- AT-069 enabled by deleting the four skip markers and nothing else: met. The diff removes the four markers and the unused `import pytest` that ruff forces. The four tests pass. `factory/backlog/acceptance.toml` also flips `enabled = true`, which is expected.
- `## Releases` sits immediately after `## Deploying`, before `## Allow-listed sites`, and holds every required token: met. `Release`, `minor`, `patch`, `major`, `/healthz`, `latest`, `X.Y.Z`, `X.Y`, `vX.Y.Z` and `footer` are all present. The pin command is on one line, exactly `deploy/docker/deploy.sh --image ghcr.io/robearlam/mealie-manager:0.2.0`.
- The section content: met.
  - Tags are `vX.Y.Z`, with `minor`, `patch` and `major` explained.
  - How to run it is given: Actions, Release, Run workflow, `bump` (default `minor`) and optional `dry_run`.
  - The dry-run summary text matches `release.yml` line 138.
  - It runs from `main` only, and it is refused unless `validate` and `docker` passed, as in the "Refuse off main" and "Require green CI" steps.
  - The tags `X.Y.Z`, `X.Y` and `latest` match the metadata step.
  - The footer reads "Mealie Manager <version>" (`base.html:35`), and `/healthz` returns the version (`web/routes/health.py`).
  - The first release with no tags makes `v0.1.0`, and until then `latest` is "the stale increment 11 image".
- `### Published image`: met. It says images are published only by a release. The CI-publishes and `latest`-is-`main` claims are removed. `latest`, `sha-`, `docker login ghcr.io` and `read:packages` all remain. The AT-063 tests in `test_f62_readme_deploying.py` pass.
- Every other section is unchanged, and the Deploying subsection order is kept: met. The README diff touches only the Published image intro and tag list and the inserted section.
- Commands, inputs and tags match `release.yml`: met. The inputs are `bump` and `dry_run`, and the tags are `version`, `minor` and `latest`.
- `factory/validate all` passes: met, reproduced.
- Workflow changes: none in `.github/`.
- Design and standards: documentation only, with no code, workflow or script change. This matches the plan.

## Correctness Pass Findings

1. `tests/acceptance/test_f68_readme_releases.py:37`, weak tag assertions. Confirmed as a non-blocking Low. `"X.Y" in body` is a substring of `X.Y.Z`, and `"footer"` and `"Release"` can match incidental prose. Deleting the `X.Y` bullet would leave the tests passing. This test file was written from the PRD before the build, and the plan says to enable it without weakening or editing it. Tightening it is a follow-up.
2. `README.md:180`, "the stale increment 11 image". Confirmed as a spec question, non-blocking. The phrase is factory jargon and goes stale once v0.1.0 ships. The plan's acceptance criteria require it, so Build did what was asked. Resolution is in the decision log, and the wording change goes in the follow-up.
3. `README.md:71`, `X.Y` in Published image. Confirmed as a non-blocking Low. The bullet "`X.Y.Z` and `X.Y`: that release" can read as if `X.Y` is fixed. The Releases section says correctly that `X.Y` is the newest patch of that minor version. No acceptance criterion is broken.
4. `README.md:177`, CI must have finished. Rejected. "Refused unless the `validate` and `docker` CI checks passed" already covers in-progress and missing checks, because they have not passed. The workflow requires `conclusion == success` for both, so the README is accurate.

## Issues

No blocking issues.

Non-blocking:

- Low: the AT-069 tag assertions cannot fail on the `X.Y` bullet (finding 1). It doesn't block because the test is the pre-written PRD contract and the content is correct today.
- Low: "stale increment 11 image" is internal jargon and goes stale (finding 2). It doesn't block because the plan requires the phrase, so it is a spec question.
- Low: the Published image `X.Y` bullet is ambiguous about moving (finding 3). It doesn't block because the Releases section is accurate and no criterion is broken.

## Test Coverage Review

- Each AT-069 test checks a README fact that fails without the change: the `Releases` heading and its position, the pin command and tag words, the Published image wording, and the other sections' presence.
- The fakes rule (D-044) is not relevant: the tests read the README file only and define no stand-ins of internal interfaces.
- Weak spots: `X.Y` and `footer` are loose substring checks (finding 1). "Other sections stay" checks titles only, not their content. Both are covered by the diff review above, which showed no other section changed.
- No earlier acceptance test was touched apart from the T078 test file itself, so there are no weakened assertions of active tests.
- Nothing could not be run. The Chromium browser tests ran inside `factory/validate all`.

## Follow-ups

Candidate task: tighten the README release docs and their test.

- Assert `X.Y` as its own bullet (for example a regex for a line starting with "- `X.Y`:").
- Assert `footer` in context.
- After v0.1.0 ships, replace "the stale increment 11 image" with plain wording or drop it.
- Say in Published image that `X.Y` moves with patch releases.
