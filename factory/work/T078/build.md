# Build Record — T078: Say how to release in the README

Task: T078
Run: RUN-2026-12-10-T078-BUILD
Date: 2026-12-10

## Summary

Added a `## Releases` section to `README.md` right after `## Deploying`: version numbers
(`vX.Y.Z`, `minor`/`patch`/`major`), how to run the manual Release workflow (`bump`, `dry_run`,
main only, CI must be green), the first release (`v0.1.0`), the tags (`X.Y.Z`, `X.Y`, `latest`),
the pin command, and how to see the running version (page footer, `/healthz`). Rewrote
`### Published image` to say only releases publish, keeping `latest`, `sha-`, the login paragraph
and the code block. Wording was checked against `.github/workflows/release.yml` and the footer
template. Enabled AT-069.

## Files Changed

- `README.md`: new `## Releases` section; `### Published image` intro and tag list rewritten.
- `tests/acceptance/test_f68_readme_releases.py`: removed the four skip markers and the now-unused
  `import pytest` (forced by ruff).
- `factory/backlog/acceptance.toml`: AT-069 `enabled = true`.

## Validation Evidence

- `factory/validate all`: PASS (3/3).
  - lint: pass, 274 files formatted.
  - typecheck: pass, 268 source files.
  - test: 2052 passed, 21 skipped (contract tests, no `MEALIE_TEST_URL`), 12 deselected.

## Acceptance Tests Enabled

- AT-069 (`tests/acceptance/test_f68_readme_releases.py`, four tests): enabled, passing.

## Assumptions and Follow-ups

- `sha-<commit>` is described as older images only, since `release.yml` no longer produces them.
- No Standards Additions. No CI changes.
