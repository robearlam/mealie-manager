# T074 — Harden the version helper
Epic: E29
Milestone: M15
Depends on: T073
Size: S
Priority: 10
Acceptance tests: None

## Summary

`deploy/release/version.py` fails loudly instead of quietly printing a wrong version, and
`describe` agrees with `next` about which tag is highest. The scripts and the Release workflow
(T075 to T077) call it, so it is fixed first. These are the T073 follow-ups.

## Scope

In scope, all in `deploy/release/version.py` and its tests under `tests/`:

- `describe` falls back to `0.0.0+g<7-char sha>` only when git reports that there is no release tag.
  Any other `git describe` failure exits 1 with git's own stderr on stderr and nothing on stdout.
- `describe` uses the highest release tag by version among those on `HEAD`, as `next` does, so two
  tags on one commit give the higher one.
- A `git rev-parse` failure other than "not a git repository" (for example dubious ownership) exits 1
  with git's own message, not `Not a git repository.`
- Tests for the `git is not installed.` and `No commits yet.` paths, and for each new failure above.
- Set the executable bit in the index: `git add --chmod=+x deploy/release/version.py`.

Out of scope: changing any output or exit code AT-065 already checks; calling the helper from
anywhere (T075 to T077); a new command.

## Acceptance Criteria

- [ ] AT-065 still passes with no change to `tests/acceptance/test_f64_version_helper.py`.
- [ ] In a shallow or tagless-by-fetch checkout where `git describe` fails for a reason other than
      "no tags", `describe` exits 1, prints git's message on stderr and nothing on stdout.
- [ ] With `v0.9.0` and `v0.10.0` on the same commit, `describe` prints `0.10.0`.
- [ ] A repository git refuses to open (dubious ownership, simulated in a test) gives git's message
      on stderr and exit 1.
- [ ] The two missing paths have tests, and `git ls-files --stage deploy/release/version.py` shows
      mode `100755`.
- [ ] `version.py` still imports only the standard library, and `factory/validate all` passes.

## Notes

The T073 notes say the build could not run `chmod` in the sandbox; `git add --chmod=+x` is a git
command and was the fix the M12 retrospective recommended. If it is also denied, record it in the
build notes and leave the mode alone: callers run `python3 deploy/release/version.py`.
