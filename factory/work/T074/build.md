# Build Record — T074: Harden the version helper

Run: RUN-2026-12-09-T074-BUILD

## Summary

`deploy/release/version.py` now exits 1 with git's own message when `git describe`, `git tag`, or
`git rev-parse --git-dir` fails for a reason other than "no tag" / "not a git repository". `describe` checks
`No commits yet.` first, prints the highest release tag on HEAD (same source and rule as `next`), and falls
back to `0.0.0+g<sha>` only for git's no-tag messages. `_git` sets `LC_ALL=C`. The script is committed with
mode 100755. New failure-path tests added; `run_version` gained an optional `path` keyword.

## Files Changed

- `deploy/release/version.py` (also mode 100755)
- `tests/acceptance/release_helpers.py` (`path` keyword on `run_version`)
- `tests/integration/test_version_helper_failures.py` (new, 6 test cases incl. parametrised)

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (268 files); test 2029 passed, 48 skipped,
  12 deselected (contract skipped without `MEALIE_TEST_URL`).
- `git ls-files --stage deploy/release/version.py`: `100755`.
- AT-065 file unchanged and passing.

## Acceptance Tests Enabled

None. AT-065 (`tests/acceptance/test_f64_version_helper.py`) is already enabled and unchanged.

## Notes

- Assumption: the "git describe fails" test makes a later commit after the tag so the tag is not on HEAD
  and `describe` actually runs; the fake git is a `/bin/sh` script wrapping the real git.
- No standards additions, no CI changes, no new dependencies.
