# Build Record — T075: Publish a version with a manual Release workflow

Task: T075
Run: RUN-2026-12-09-T075-BUILD
Date: 2026-12-09

## Summary

Added `.github/workflows/release.yml` (manual `workflow_dispatch`, inputs `bump` and `dry_run`, one
job, eleven steps as planned). It refuses off main, checks out full history, requires the latest
`validate` and `docker` check runs to be `success`, gets the version from `deploy/release/version.py`,
builds and pushes amd64 and arm64 with three `type=raw` tags, then tags, pushes the tag and creates the
GitHub Release. Push is `${{ !inputs.dry_run }}`, never the literal `push: true`. Deleted `image.yml`
and its test `test_f59_image_workflow.py`. Enabled AT-066.

A first validate run failed on a YAML error (an unquoted `Dry run: ...` in a one-line `run:`); fixed by
using a block scalar. That was the only fix round.

## Files Changed

- added `.github/workflows/release.yml`
- deleted `.github/workflows/image.yml`
- deleted `tests/acceptance/test_f59_image_workflow.py`
- edited `tests/acceptance/test_f65_release_workflow.py` (removed the skip markers and unused `import pytest`)
- edited `factory/backlog/acceptance.toml` (AT-066 `enabled = true`)

## Validation Evidence

- `uv run pytest tests/acceptance/test_f65_release_workflow.py -q`: 12 passed.
- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (267 source files); test pass,
  2036 passed, 36 skipped, 12 deselected.

## Acceptance Tests Enabled

- AT-066 `tests/acceptance/test_f65_release_workflow.py` (12 tests; the plan said 10), enabled in
  `factory/backlog/acceptance.toml`. Assertions unchanged.

## Assumptions and Follow-ups

- Nothing runs the workflow here. The check-run shell and tag order are proved only by a real run; do a
  dry run first.
- The required check names `validate` and `docker` are taken from the plan and the PRD.
- Carry-forward: `factory/standards/testing-standard.md` still names `image.yml` in its deployment-files
  line. It is protected, so it was left alone and needs a human or milestone-review update.
- AT-060 is already marked superseded in `acceptance.toml`.

## Standards Additions

None.
