# Build Record — T068: Publish the image to GHCR from CI

Task: T068
Run: RUN-2026-12-09-T068-BUILD
Date: 2026-12-09
Commit: 172597a

## Summary

Added `.github/workflows/image.yml` with the content in the plan's Design section, as a workflow
separate from `ci.yml`. A push to `main` or a `v*` tag builds the checked-out `Dockerfile` for
`linux/amd64` and `linux/arm64` and pushes it to `ghcr.io/robearlam/mealie-manager`. Tags and labels
come from `docker/metadata-action`.

**The publish itself was not run.** The tests only parse the workflow file. Check it by hand after
the merge: the Image workflow succeeds and the image appears at
`ghcr.io/robearlam/mealie-manager:latest`.

CI change and why: one new workflow, `image.yml` (PRD 011 feature 1, ADR-026). It has no
`pull_request` trigger and is not a required check. `ci.yml` is unchanged, as are `Dockerfile` and
`docker-compose.yml`.

The write under `.github/workflows/` was not refused. Nothing was pushed, so whether the Git
credential may push workflow files is not yet known.

Assumptions: none beyond the plan. Follow-ups: the manual publish check above; the package starts
private (changing that is out of scope). Standards Additions: none.

## Files Changed

- `.github/workflows/image.yml` (new)
- `tests/acceptance/test_f59_image_workflow.py`: removed the five skip markers and the then-unused
  `import pytest`
- `factory/backlog/acceptance.toml`: `enabled = true` on AT-060

## Validation Evidence

| Command | Result |
|---|---|
| `uv run pytest tests/acceptance/test_f59_image_workflow.py` (before the workflow existed) | 5 failed, missing `image.yml`, as expected |
| `uv run pytest tests/acceptance/test_f59_image_workflow.py -q` (after) | 5 passed |
| `factory/validate all` | PASS (3/3) |

`factory/validate all` in detail:

- lint (`ruff check` and `ruff format --check`): PASS, 261 files already formatted
- typecheck (`mypy`): PASS, no issues in 256 source files
- test (`pytest`): PASS, 1931 passed, 48 skipped, 12 deselected, 11 warnings. Skips include the
  contract tests, because `MEALIE_TEST_URL` is not set.

## Acceptance Tests Enabled

- AT-060, `tests/acceptance/test_f59_image_workflow.py` (five tests), enabled and passing
