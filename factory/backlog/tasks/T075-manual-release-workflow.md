# T075 — Publish a version with a manual Release workflow
Epic: E30
Milestone: M15
Depends on: T073, T074
Size: M
Priority: 20
Acceptance tests: AT-066

## Summary

`.github/workflows/release.yml` runs by hand, works out the next version with the helper, and
publishes the image and the `vX.Y.Z` tag and GitHub Release. It replaces `image.yml`, so merging to
`main` publishes nothing (PRD 012 feature 3 and change 2, ADR-027).

## Scope

In scope:

- `release.yml` as ADR-027 "Release workflow" sets out: `workflow_dispatch` only with `bump` and
  `dry_run`, the permissions and `release` concurrency, the six steps in order, every action pinned
  to a major version, `${{ inputs.* }}` passed to shell steps through `env:`.
- Deleting `.github/workflows/image.yml` and `tests/acceptance/test_f59_image_workflow.py`
  (AT-060, already marked superseded by AT-066) in the same change, and any other test that reads
  `image.yml`.
- Turning on AT-066.

Out of scope: `ci.yml` (unchanged, no tag trigger); the README (T078); the scripts (T076, T077); a
real run, which is the human's first release.

## Acceptance Criteria

- [ ] AT-066 is enabled (markers removed and nothing else changed) and passes.
- [ ] `image.yml` and `test_f59_image_workflow.py` are gone, and `factory/validate all` passes with
      no remaining reference to either, apart from superseded notes in `acceptance.toml`.
- [ ] The job refuses off `main` with `Releases are made from main only.`, checks out with
      `fetch-depth: 0`, and fails with `CI has not passed on <sha>; release refused.` unless the
      `validate` and `docker` check runs concluded `success`.
- [ ] The image is built for `linux/amd64,linux/arm64` with `APP_VERSION=X.Y.Z`, tagged `X.Y.Z`,
      `X.Y` and `latest` and labelled with the version, and pushed only when not `dry_run`. The
      push comes before `git tag` and `gh release create`.
- [ ] A dry run ends with `Dry run: would release vX.Y.Z.` in `$GITHUB_STEP_SUMMARY`.
- [ ] No file in `.github/workflows/` triggers on `push` with `tags`.

## Notes

Nothing here can run the workflow; AT-066 parses the YAML (PyYAML, where `on` loads as `True`, as
ADR-026's tests do). The check-run and tag-order logic is only proved by the first real run, and a
dry run is the mitigation. In `gh api` for check runs, paginate, and take the latest run per name.
