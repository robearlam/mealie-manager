# QA Review — T075: Publish a version with a manual Release workflow

Task: T075
Run: RUN-2026-12-09-T075-QA
Base: bf96718ac3b262da74483523a8cfffa36b9363b9

## Verdict

Pass With Minor Issues

No blocking issues. The workflow matches the plan step for step, AT-066 (12 tests) passes, and the diff to the test file only removes the skip markers and the now-unused `import pytest`. Assertions are unchanged. The workflow itself cannot be run here, so the check-run shell and the tag order are proved only by a real dry run (a check I could not run; no criterion is counted as passed on that basis beyond what the structural tests show).

## Acceptance Criteria Review

- AT-066 enabled, assertions unchanged: met. `git diff` of `test_f65_release_workflow.py` shows only 12 marker removals and the `import pytest` removal. `uv run pytest tests/acceptance/test_f65_release_workflow.py`: 12 passed.
- `image.yml` and `test_f59_image_workflow.py` deleted: met (diff stat). `factory/validate lint` passes (reproduced). The full `factory/validate all` was started but had not returned when this review was written; the build record reports PASS 3/3 (2036 passed). The diff touches only a workflow, deleted files and one test file, so I found no route by which typecheck or other tests would change.
- Triggers and inputs (`workflow_dispatch` only; `bump` choice minor/patch/major default minor; `dry_run` boolean default false): met, release.yml lines 4-15.
- Permissions `contents: write`, `packages: write`, `checks: read`; concurrency `release`, no cancel; one job: met, lines 17-29.
- Main-only refusal before checkout with the exact message; checkout `fetch-depth: 0`: met, lines 31-40.
- Check-run gate: `gh api --paginate`, latest run per name via sort and last-line, requires `validate` and `docker` to be `success`, exact refusal message, before the version step, no `version.py` mention: met, lines 42-64. A missing or null conclusion fails, as planned.
- Version step: helper called with `BUMP` from `env:`, outputs `version` and `minor`, summary with commits since the previous tag; default `bash -e` fails the job on helper error: met, lines 66-83.
- Image: both platforms, `APP_VERSION` build-arg, three `type=raw` tags, `flavor: latest=false`, version label, push is `${{ !inputs.dry_run }}`, login skipped on dry run and uses `GITHUB_TOKEN`: met, lines 85-114.
- Tag, tag push, then `gh release create --verify-tag --generate-notes --title`, in that order after the push, skipped on dry run: met, lines 116-131.
- Dry-run summary line is the last step: met, lines 133-138.
- Actions pinned to a major; no `${{ inputs.* }}` in any `run:`; only `GITHUB_TOKEN` referenced; no tag triggers; `ci.yml` unchanged (not in the diff stat): met.
- Mockup: none named; not applicable. No pack stage; `factory/packs/` not relevant.

## Correctness Pass Findings

1. README.md:70 says CI publishes on every main push with `sha-` tags. Confirmed as a true statement of stale text, but rejected as a defect of this task. T075's own scope lists "the README (T078)" as out of scope, and T078 ("Say how to release in the README", depends on T075) explicitly rewrites `### Published image` to say only releases publish, while keeping `latest`, `sha-` and the login text so AT-063 still passes. Spec question, non-blocking. Decision logged.
2. release.yml:116, image pushed before the tag and release exist. Rejected as a defect: the PRD and plan deliberately order image, then tag, then release, so a failed push never leaves a tag without an image. The reverse failure (image without tag) is a known, accepted trade-off, and a re-run works out the same version because no tag was made. Non-blocking, noted.
3. release.yml:100, `latest` on every release regardless of version order. Rejected: the workflow always bumps from the highest tag via the helper, so the new release is the newest version. The PRD asks for `latest` on every release. No change.
4. release.yml:48, gate depends on job names `validate` and `docker`. Confirmed as coupling, but it is what the PRD specifies and the names match `ci.yml` today. The refusal text is the PRD's exact wording. Non-blocking (Low); see follow-up.
5. test_f65 line 211, the "image workflow is gone" test detects only the literal `push: true`. Confirmed as a weak test, but it is a pre-written acceptance test and weakening or editing it is not allowed here. Non-blocking (Low); the real check is that `image.yml` does not exist, which the test also asserts.
6. deploy/docker/deploy.sh:6, default `:latest` does not exist until the first release. Rejected for this task: the script is unchanged, and T078's notes already require the README to say that until the first release `latest` is the stale increment 11 image. Non-blocking.

Known and accepted: `factory/standards/testing-standard.md` still names `image.yml`. It is protected, so it is left for the milestone review.

## Issues

No blocking issues.

Non-blocking:

- Low: README still says CI publishes images on every `main` push (README.md:70). It is T078's scope and does not block this task. It is correct to leave it, but the repo is briefly inconsistent until T078 merges.
- Low: the gate in release.yml hard-codes the check names `validate` and `docker`. If a `ci.yml` job is renamed, releases are refused with the generic message. It does not break an acceptance criterion today.
- Low: the "image workflow is gone" test only searches for the literal `push: true`, so another way to publish would not be caught. The test is pre-written and the plan builds around it.
- Low: `factory/standards/testing-standard.md` names the deleted `image.yml` (known, protected).

## Test Coverage Review

Each criterion has an AT-066 test that fails without the change (the file or step would be missing), per the plan's Test Plan table. They check the workflow's structure only; nothing runs it, so the check-run parsing and tag order depend on the first real dry run, which the build record already flags. The deleted `test_f59_*` tested the file that no longer exists. No new test defines its own stand-in of an internal interface. No earlier active test was weakened.

## Follow-ups

Candidate follow-up task (non-blocking items): after the first real dry run, tidy the release workflow's CI gate so it names the required jobs in one place with a clearer refusal message, and update `factory/standards/testing-standard.md` so it no longer names `image.yml`. The README text is already covered by T078.
