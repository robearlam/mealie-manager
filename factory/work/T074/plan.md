# Task Plan — T074: Harden the version helper

Task: T074
Run: RUN-2026-12-09-T074-PLAN
Date: 2026-12-09

## Goal

`deploy/release/version.py` stops printing a wrong version when git fails for a reason other than "no
tags", `describe` picks the highest release tag on HEAD the way `next` does, and a git failure while
opening the repository shows git's own message. The two paths that had no tests (`git is not installed.`,
`No commits yet.`) get tests, and the script is committed with the executable bit.

## Acceptance Criteria

AT-065 (`tests/acceptance/test_f64_version_helper.py`, PRD 012 F2) must keep passing with that file unchanged. No new AT.

1. `describe` falls back to `0.0.0+g<7-char sha>` only when `git describe` fails with git's "no tag" message
   (`No names found, cannot describe anything` or `No tags can describe`). Any other `git describe`
   failure exits 1, stderr holds git's message (stripped), stdout is empty.
2. With `v0.9.0` and `v0.10.0` on HEAD, `describe` prints `0.10.0`, whichever tag git would have picked.
   Non-release tags on HEAD are ignored.
3. `git rev-parse --git-dir` failing with anything other than "not a git repository" (dubious ownership in the
   test) exits 1, stderr holds git's message, stdout is empty. "Not a git repository." stays for the real case.
4. Tests exist for `git is not installed.` (exit 1, stdout empty) and `No commits yet.` (describe in a repo
   with no commit: exit 1, stdout empty), and for each failure in 1 and 3.
5. `git ls-files --stage deploy/release/version.py` shows mode `100755`.
6. `version.py` imports only the standard library; `factory/validate all` passes.

## Design

CLI surface only; no new command, flag, output or exit code beyond the above.

- `_git` runs git with `LC_ALL=C` added to the environment, so the message tests in code are stable.
- Failure messages are git's stderr, stripped; if stderr is empty, `git failed.` (same wording `_next` already uses).
- No-tag detection: `_NO_TAG = ("no names found", "no tags can describe")`, matched on lower-cased stderr.
- Not-a-repository detection: `"not a git repository"` in lower-cased stderr of `rev-parse --git-dir`.

`describe` flow:
1. `git rev-parse --short=7 HEAD`; failure -> `No commits yet.` exit 1 (moved up front, so an unborn branch is
   never confused with a describe failure; git's own describe message there is `Not a valid object name HEAD`).
2. `git tag --points-at HEAD`; failure -> git's message. If `_release_versions(...)` is non-empty, print
   `max(...)` as `X.Y.Z` and return 0.
3. Otherwise run the existing `git describe` (with the existing `--exclude` list). Success and matching
   `DESCRIBED` -> existing output. Failure whose stderr matches `_NO_TAG` -> `0.0.0+g<sha>`. Any other failure,
   or a success that does not match `DESCRIBED`, -> exit 1 with git's stderr (or `git failed.`), nothing on stdout.

`main` flow: `FileNotFoundError` -> `git is not installed.`; `rev-parse --git-dir` nonzero -> `Not a git
repository.` if stderr says so, else git's stderr.

## Approach

All production change is in `deploy/release/version.py`: a small `_git_failure(result)` helper
(stripped stderr or `git failed.`) reused by `_describe`, `_next` and `main`, plus the reordered `_describe`.
`git tag --points-at` is already what `next` uses, so the two commands agree by construction. The
`--exclude` loop stays, as it still serves the nearest-tag case. Existing outputs and exit codes that AT-065
checks are untouched.

Tests go in a new file, `tests/integration/test_version_helper_failures.py`, using `Repo` and `run_version`
from `tests/acceptance/release_helpers.py`. `run_version` gains an optional keyword `path: str | None = None`
that, when given, replaces `PATH` in the child's environment (existing callers unaffected). A fake `git` is a
small `#!/bin/sh` file in `tmp_path` (mode 0o755):
- describe-fail fake: `if [ "$1" = describe ]; then echo "fatal: boom" >&2; exit 128; fi; exec <real git> "$@"`
  (real git path from `release_helpers.GIT`).
- dubious-ownership fake: for `rev-parse --git-dir`, print
  `fatal: detected dubious ownership in repository at '/x'` to stderr and exit 128.
- not-installed: `path` set to an empty folder (the script is started by `sys.executable`'s absolute path, so
  Python still runs).

Executable bit: `git add --chmod=+x deploy/release/version.py` (a git command, per the task note). If the
sandbox denies it, record that in the build notes and leave the mode; callers run `python3 deploy/release/version.py`.

## Slices

1. Add `_git_failure`, `LC_ALL=C` in `_git`, and the `main` change (dubious ownership vs. not a repository).
2. Rewrite `_describe`: `No commits yet.` check first, highest tag on HEAD, no-tag-only fallback, other failures exit 1.
3. Add the `path` keyword to `run_version` in `tests/acceptance/release_helpers.py`.
4. Add `tests/integration/test_version_helper_failures.py` with the tests below.
5. `git add --chmod=+x deploy/release/version.py`; check `git ls-files --stage`.
6. Run `factory/validate all`.

## Test Plan

All in `tests/integration/test_version_helper_failures.py` unless noted; each asserts exit code, stderr and empty stdout where it is a failure.

- Criterion 1: fake git whose `describe` prints `fatal: boom` and exits 128, in a real repo with a release tag
  -> exit 1, stderr contains `fatal: boom`, stdout empty. Also a no-tag case still gives `0.0.0+g<sha>`
  (already in AT-065, not duplicated).
- Criterion 2: commit, tag `v0.9.0` then `v0.10.0` on the same commit (and the reverse creation order, in a
  second test) -> `describe` prints `0.10.0`. A non-release tag (`v9.9.9-rc1`) on the same commit is ignored.
- Criterion 3: dubious-ownership fake git -> exit 1, stderr contains `dubious ownership`, does not equal
  `Not a git repository.`, stdout empty, for both `describe` and `next --bump patch`.
- Criterion 4: empty `PATH` folder -> `git is not installed.`, exit 1; `Repo` with no commit -> `describe`
  gives `No commits yet.`, exit 1.
- Criterion 5: verified by `git ls-files --stage` in the build step (not a test, since a checkout on some filesystems drops modes).
- Criterion 6: the existing AT-065 import test, plus `factory/validate all`.
- Regression: `tests/acceptance/test_f64_version_helper.py` unchanged and green.

## Risks

- Git message wording differs between versions. Mitigated by `LC_ALL=C` and by matching both known no-tag
  phrases; any unknown wording errs on the safe side (exit 1, not a wrong version).
- A fake `git` with `PATH` replaced must still find `sh`; the shebang uses an absolute `/bin/sh`.
- `git add --chmod=+x` may be denied in the sandbox; fallback is in Approach.

## Decisions

- The `No commits yet.` check runs first in `describe` — git's describe error on an unborn branch is not a "no tag" message, and the existing message must stay.
- Both "No names found" and "No tags can describe" count as "no release tag" — both are what git says when nothing usable is found.
- Highest tag on HEAD comes from `git tag --points-at HEAD` and `max` — the same source and rule `next` already uses, so they agree.
- Tests use a fake `git` shell script on `PATH` instead of a real shallow or untrusted repo — dubious ownership and describe failures cannot be reproduced reliably in a sandboxed temp dir.
- `run_version` gets an optional `path` keyword rather than a copy of it — keeps AT-065 and other callers unchanged.
- The new tests go in `tests/integration/`, not the AT file — the task says AT-065 passes with no change to its file.
