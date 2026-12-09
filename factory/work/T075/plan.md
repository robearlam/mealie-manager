# Task Plan — T075: Publish a version with a manual Release workflow

Task: T075
Run: RUN-2026-12-09-T075-PLAN
Date: 2026-12-09

## Goal

Add `.github/workflows/release.yml`, a workflow that runs only by hand. It works out the next
version with `deploy/release/version.py`, builds and pushes the multi-arch image, then creates the
`vX.Y.Z` tag and GitHub Release. `image.yml` is deleted in the same change, so merging to `main`
publishes nothing (PRD 012 feature 3 and change 2, ADR-027).

## Acceptance Criteria

- AT-066 (`tests/acceptance/test_f65_release_workflow.py`, 10 tests) is enabled by removing each
  `@pytest.mark.skip(reason="pending: F65 release workflow")` line, and passes. The assertions are
  unchanged. The only other edit is removing `import pytest`, which nothing uses once the markers
  are gone (ruff F401).
- `.github/workflows/image.yml` and `tests/acceptance/test_f59_image_workflow.py` are deleted. No
  other test reads `image.yml` (checked: only `test_f59_*` and the `test_f65` "is gone" test name it).
  `factory/validate all` passes.
- `release.yml` triggers on `workflow_dispatch` only, with inputs `bump` (choice `minor`, `patch`,
  `major`; default `minor`) and `dry_run` (boolean; default `false`).
- Permissions are exactly `contents: write`, `packages: write`, `checks: read`. Concurrency is
  `{group: release, cancel-in-progress: false}`. There is one job.
- Step 1 fails with `Releases are made from main only.` unless `github.ref` is `refs/heads/main`,
  and comes before checkout. Checkout uses `fetch-depth: 0`.
- The check-run step uses `gh api` on the commit's `check-runs`, paginated and taking the latest run
  per name. It requires `validate` and `docker` to be `success`, and otherwise fails with
  `CI has not passed on <sha>; release refused.` It comes before the version step.
- The version step runs `python3 deploy/release/version.py next --bump "$BUMP"`. `BUMP` is set
  through `env:` from `inputs.bump`. The version goes to a step output and to `$GITHUB_STEP_SUMMARY`
  with the commits (PRs) since the previous tag. A non-zero exit fails the job.
- The image is built for `linux/amd64,linux/arm64` with `build-args: APP_VERSION=X.Y.Z`. It is tagged
  through `docker/metadata-action` with three explicit `type=raw` rules (`X.Y.Z`, `X.Y`, `latest`),
  `flavor: latest=false`, and `org.opencontainers.image.version=X.Y.Z` in `labels:`. It is pushed only
  when `${{ !inputs.dry_run }}`. Login to `ghcr.io` uses `GITHUB_TOKEN` and is skipped on a dry run.
- Unless `dry_run`, in this order after the image push: `git tag -a vX.Y.Z -m "vX.Y.Z"`,
  `git push origin vX.Y.Z`, then `gh release create vX.Y.Z --verify-tag --generate-notes --title "vX.Y.Z"`.
- On a dry run the last step writes `Dry run: would release vX.Y.Z.` to `$GITHUB_STEP_SUMMARY`.
- Every `uses:` is pinned to a major version (`@vN`). No `${{ inputs.* }}` appears in a `run:`
  script. The only secret referenced is `GITHUB_TOKEN`.
- No file in `.github/workflows/` has a `push` trigger with `tags` or `tags-ignore`. `ci.yml` is unchanged.

## Design

Only the workflow file is designed here. There is no UI, route, data model or CLI change.

`release.yml` (name `Release`), one job `release` on `ubuntu-latest`. Steps in order:

1. `Refuse off main`: `if [ "$GITHUB_REF" != "refs/heads/main" ]; then echo "Releases are made from main only." >&2; exit 1; fi`.
   Use the env var, not an interpolated expression.
2. `actions/checkout@v4` with `fetch-depth: 0`.
3. `Require green CI` (`env: GH_TOKEN: ${{ github.token }}`, `SHA: ${{ github.sha }}`,
   `REPO: ${{ github.repository }}`):
   - Run `gh api --paginate "repos/$REPO/commits/$SHA/check-runs?per_page=100" --jq '.check_runs[] | [.name, (.conclusion // "none"), .started_at] | @tsv'`.
   - Sort the output by name then `started_at`, and keep the last line per name (a re-run replaces
     the earlier run).
   - For each of `validate` and `docker`, fail unless the kept conclusion is `success`. A missing
     run counts as failed.
   - On failure, print `CI has not passed on $SHA; release refused.` to stderr and `exit 1`.
   - Do not mention `version.py` in this step's text (the test orders steps by that string).
4. `Work out the version` (`id: version`; `env: BUMP: ${{ inputs.bump }}`):
   - `version=$(python3 deploy/release/version.py next --bump "$BUMP")` runs under the default
     `bash -e`, so a helper failure fails the job.
   - Write `version=$version` and `minor=${version%.*}` to `$GITHUB_OUTPUT`.
   - Write a summary with `## Release v$version` and the commits since the previous release tag.
     The previous tag comes from `git describe --tags --abbrev=0 --match 'v[0-9]*.[0-9]*.[0-9]*'`
     (it may not exist). The list is `git log --format='- %s' "$prev"..HEAD` (squash-merge subjects
     carry `(#N)`), or all commits when there is no previous tag.
5. `docker/setup-qemu-action@v3`, `docker/setup-buildx-action@v3`.
6. `docker/login-action@v3` with `if: ${{ !inputs.dry_run }}`, `registry: ghcr.io`,
   `username: ${{ github.actor }}`, `password: ${{ secrets.GITHUB_TOKEN }}`.
7. `docker/metadata-action@v5` (`id: meta`):
   - `images: ghcr.io/robearlam/mealie-manager`
   - `flavor: latest=false`
   - `tags:` as three `type=raw,value=...` lines: `${{ steps.version.outputs.version }}`,
     `${{ steps.version.outputs.minor }}`, `latest`
   - `labels: org.opencontainers.image.version=${{ steps.version.outputs.version }}`
8. `docker/build-push-action@v6` with `context: .`, `platforms: linux/amd64,linux/arm64`,
   `build-args: APP_VERSION=${{ steps.version.outputs.version }}`, `push: ${{ !inputs.dry_run }}`,
   `tags: ${{ steps.meta.outputs.tags }}`, `labels: ${{ steps.meta.outputs.labels }}`.
9. `Tag the commit` (`if: ${{ !inputs.dry_run }}`; env `VERSION`): set a bot `user.name` and
   `user.email`, run `git tag -a "v$VERSION" -m "v$VERSION"`, then `git push origin "v$VERSION"`.
10. `Create the GitHub Release` (`if: ${{ !inputs.dry_run }}`; env `VERSION`, `GH_TOKEN`):
    `gh release create "v$VERSION" --verify-tag --generate-notes --title "v$VERSION"`.
11. `Dry run summary` (`if: ${{ inputs.dry_run }}`; env `VERSION`): `echo "Dry run: would release v$VERSION." >> "$GITHUB_STEP_SUMMARY"`.
    It is the last step.

Constraints the existing AT-066 tests impose:
- No workflow contains the literal `push: true` (the push is an expression).
- The three `type=raw` values are two non-`latest` values plus `latest`.
- The `tags` and `labels` of the build step reference `steps.<id>.outputs.tags` and `.labels`.
- `git tag -a` and `git push origin` may share a step, but the release must be a later step.

## Approach

Write one new workflow file and delete the superseded one with its test. The version logic stays in
`deploy/release/version.py` (T073 and T074), which the workflow only calls. Inputs reach shell only
through `env:` (script injection guard, ADR-027). `with:` and `if:` expressions may read `inputs.*`
directly, because they are not shell. The push-before-tag order means a failed image push never
leaves a tag without an image. Everything the workflow needs comes from the default token, so no new
secret is added. Nothing here can be run before merge, so the first real check is a dry run by the
human.

Files affected:
- add `.github/workflows/release.yml`
- delete `.github/workflows/image.yml`
- delete `tests/acceptance/test_f59_image_workflow.py`
- edit `tests/acceptance/test_f65_release_workflow.py` (remove skip markers and the unused import)

`ci.yml`, the README (T078), the Dockerfile and the scripts (T076 and T077) are untouched. The
Dockerfile already takes `APP_VERSION` (T072). `factory/standards/testing-standard.md` still names
`image.yml` in its deployment-files line. It is a standard that is not Build's to edit, so it is
left, and Risks notes it.

## Slices

1. Write `release.yml` with all eleven steps, and delete `image.yml`.
2. Delete `test_f59_image_workflow.py`. Remove the ten skip markers and `import pytest` from
   `test_f65_release_workflow.py`.
3. Run `uv run pytest tests/acceptance/test_f65_release_workflow.py`, then `factory/validate all`.
   Check that no file outside `factory/work` and the superseded note in `epics.md` still names
   `image.yml`.

## Test Plan

All checks are the existing AT-066 tests, parsing the YAML with PyYAML. Nothing runs the workflow.

| Criterion | Test |
|---|---|
| Triggers and inputs | `test_f65_runs_only_by_hand_with_bump_and_dry_run_inputs` |
| Permissions, concurrency | `test_f65_permissions_and_concurrency` |
| Main-only refusal, checkout depth | `test_f65_refuses_off_main_then_checks_out_the_full_history` |
| Check runs, message, order | `test_f65_requires_green_validate_and_docker_check_runs` |
| Helper call, env-only inputs, summary | `test_f65_works_out_the_version_with_the_helper_and_the_bump_input` |
| Platforms, build-arg, push, login | `test_f65_builds_both_platforms_with_the_version_and_pushes_unless_dry_run` |
| Tags and version label | `test_f65_tags_are_x_y_z_x_y_and_latest_with_the_version_label` |
| Push before tag before release | `test_f65_pushes_the_image_before_the_tag_and_the_release` |
| Dry-run line | `test_f65_a_dry_run_says_what_it_would_release` |
| Major-version pins | `test_f65_every_action_is_pinned_to_a_major_version` |
| `image.yml` gone, no other publisher | `test_f65_the_image_workflow_is_gone` |
| No tag triggers | `test_f65_no_workflow_triggers_on_a_pushed_tag` |

Removing `test_f59_*` is covered by `factory/validate test` still collecting cleanly. Lint and
typecheck run through `factory/validate all`.

## Risks

- The check-run logic (pagination, latest run per name, shell parsing) and the tag order are only
  proved by a real run. A dry run covers steps 1 to 8 and is the mitigation. Keep the shell small
  and `bash -e` so a mistake fails loudly.
- `gh api --jq` runs per page. The plan prints TSV lines per page and does the latest-per-name
  selection in shell after pagination, which is correct across pages.
- `started_at` is ISO-8601 UTC, so a plain string sort orders runs correctly.
- A run still in progress has a null conclusion. It is mapped to `none` and refused.
- `git push origin vX.Y.Z` with `GITHUB_TOKEN` will not start other workflows. That is wanted, since
  nothing triggers on tags.
- Concurrent releases queue because `cancel-in-progress` is false.
- `factory/standards/testing-standard.md` names `image.yml` in prose. This is stale text, not a
  test. It is flagged for a human or the factory to update.
- Removing `import pytest` is a small edit beyond "markers only". It is required for lint to pass.

## Decisions

- Remove `import pytest` from `test_f65_release_workflow.py` together with the markers — it becomes
  unused and ruff F401 would fail `factory/validate lint`.
- Do the latest-run-per-name selection in shell (sort, keep the last line per name) after
  `gh api --paginate --jq` emits TSV — it avoids relying on `--slurp` support and works across pages.
- Treat a missing or null-conclusion check run as failure — the PRD requires an explicit `success`.
- Step 4 writes both `version` and `minor` (X.Y) to step outputs — the `type=raw` rules and
  `APP_VERSION` need them, and it keeps version logic in one step.
- List the commits since the previous release tag (`git log --format='- %s'`) as the summary's PR
  list — squash-merge subjects carry the PR number, and it needs no extra API calls.
- Create the tag with a bot identity set locally in the step (`git config user.name`/`user.email`) —
  an annotated tag needs a committer and the runner has none.
- Express the push as `${{ !inputs.dry_run }}` and never write `push: true` — AT-066's "no publisher"
  test searches the workflows for that literal.
- Leave `factory/standards/testing-standard.md` alone — it is a standard, outside this task's files.
