# T073 — Work out versions with one helper script
Epic: E29
Milestone: M14
Depends on: None
Size: S
Priority: 20
Acceptance tests: AT-065

## Summary

`deploy/release/version.py` is the one place versions are worked out: `describe` prints the version
of `HEAD` and `next --bump` prints the version the next release gets (PRD 012 feature 2, ADR-027).

## Scope

In scope:

- `deploy/release/version.py`, a single stdlib-only file (Python 3.11+, runs under the Proxmox
  host's `python3`), run in the current directory with `git`.
- `describe`: `X.Y.Z` when `HEAD` carries a release tag; `X.Y.(Z+1).devN+g<7-char sha>` when the
  newest reachable release tag is N commits back; `0.0.0+g<7-char sha>` with no release tag.
- `next --bump minor|patch|major`: from the highest release tag by version (not date); `0.1.0` with
  no release tag whatever the bump; exit 1 with `HEAD is already released as vX.Y.Z.` on stderr if
  `HEAD` is tagged.
- Only tags that are exactly `v` and three dot-separated numbers count (`v1.2`, `v1.2.3-rc1` and
  `latest` are ignored). A bad command or `--bump` exits 2 with usage on stderr. Outside a git
  repository, exit 1 with `Not a git repository.`
- Turning on AT-065.

Out of scope: calling the helper from the scripts or the workflow (M15); the app's version function
(T072); `pyproject.toml` or the Dockerfile.

## Acceptance Criteria

- [ ] AT-065 is enabled (marker removed and nothing else changed) and passes; the `hatch-vcs` parity
      test passes, or skips with its stated reason only when `hatch-vcs` cannot be fetched.
- [ ] In a repo tagged `v0.1.0` with 3 commits since, `describe` prints `0.1.1.dev3+g<sha>` and
      `next --bump minor` prints `0.2.0`.
- [ ] `next` with tags `v0.9.0` and `v0.10.0` gives `0.11.0` for `minor`, whatever the tag dates.
- [ ] Every exit code and message above is as stated, with nothing on stdout when it fails.
- [ ] `version.py` imports only the standard library, and `factory/validate all` passes (ruff and
      mypy cover the file if they reach `deploy/`; otherwise it is clean under both when run by hand).

## Notes

Use `git describe --tags --long --match 'v[0-9]*.[0-9]*.[0-9]*' --abbrev=7` for `describe` and
`git tag --list` filtered by `^v(\d+)\.(\d+)\.(\d+)$` for `next`, sorting on the integer tuple.
`describe` ignores a dirty tree; only the clean-tree output is promised to match `hatch-vcs`.
