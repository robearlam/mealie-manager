# Task Plan — T073: Work out versions with one helper script

Task: T073
Run: RUN-2026-12-09-T073-PLAN
Date: 2026-12-09

## Goal

Add `deploy/release/version.py`, a stdlib-only script that is the one place versions are worked
out. `describe` prints the version of `HEAD`, and `next --bump minor|patch|major` prints the version
the next release gets (PRD 012 feature 2, ADR-027). Nothing calls it yet (M15 does that).

## Acceptance Criteria

Turns on AT-065 (`tests/acceptance/test_f64_version_helper.py`).

- The `@pytest.mark.skip(reason="pending: F64 version helper")` lines in that file are deleted and
  nothing else in it changes. All its tests pass. The `hatch-vcs` parity test passes, or skips with
  its own stated reason only when `hatch-vcs` cannot be fetched.
- `describe`:
  - `HEAD` carries a release tag `vX.Y.Z`: prints `X.Y.Z`.
  - The newest reachable release tag is N commits back: prints `X.Y.(Z+1).devN+g<7-char sha>`. In a
    repo tagged `v0.1.0` with 3 commits since, that is `0.1.1.dev3+g<sha>`. A tag on another
    branch does not count.
  - No release tag: prints `0.0.0+g<7-char sha>`.
- `next --bump minor|patch|major` works from the highest release tag by integer tuple, not by date.
  From 0.3.4 it prints 0.3.5, 0.4.0 or 1.0.0. With tags `v0.9.0` and `v0.10.0` it prints `0.11.0` for
  `minor`, whatever the tag dates. With no release tag it prints `0.1.0` for every bump.
- `next` with a release tag on `HEAD`: exit 1, stderr `HEAD is already released as vX.Y.Z.`, stdout
  empty.
- Only tags matching `^v(\d+)\.(\d+)\.(\d+)$` count, for both commands. `v1.2`, `v1.2.3-rc1`,
  `v9.9.9-beta` and `latest` are ignored, including when they sit on `HEAD`.
- A bad command, a missing command, or a bad or missing `--bump` exits 2 with usage on stderr (the
  word "usage" appears) and nothing on stdout.
- Outside a git repository, both commands exit 1 with stderr `Not a git repository.`
- Whenever the script fails, stdout is empty.
- The script imports only the standard library and runs on Python 3.11+. `factory/validate all`
  passes. Ruff reaches `deploy/` and must be clean there. mypy's `files` are `src` and `tests`, so
  also run `uv run mypy --strict deploy/release/version.py` by hand and keep it clean.

## Design

CLI surface only (no UI, routes or data model). Run in the current directory, with `git` on `PATH`:

```
version.py describe
version.py next --bump {minor,patch,major}
```

- Success: one line on stdout, exit 0.
- Errors: message on stderr, nothing on stdout. Exit 1 for "Not a git repository.", for
  "HEAD is already released as vX.Y.Z.", and for git itself failing. Exit 2 for bad usage (argparse).

## Approach

One file, `deploy/release/version.py`, with a `main(argv: list[str] | None = None) -> int` and an
`if __name__ == "__main__": raise SystemExit(main())` guard. Fully annotated, with no third-party
imports (`argparse`, `re`, `subprocess`, `sys`, `shutil` only). Python 3.11-compatible syntax only.

Building blocks:

- `_git(*args) -> subprocess.CompletedProcess[str]`: runs `git` with `capture_output=True`,
  `text=True` and `check=False`. A missing `git` binary is caught as `FileNotFoundError` and exits 1
  with `git is not installed.` Ruff's `S603`/`S607` need `# noqa` with a reason (the fixed git
  command).
- `_require_repo()`: `git rev-parse --git-dir`. A non-zero return prints `Not a git repository.` and
  exits 1.
- `_release_tags(lines) -> list[tuple[int, int, int]]`: a compiled `^v(\d+)\.(\d+)\.(\d+)$` with
  `fullmatch` semantics and `re.ASCII`, so only ASCII digits count. Returns integer tuples. Sorting
  on the tuple makes 0.10.0 beat 0.9.0.
- `describe`:
  1. List all tags with `git tag --list`. Every tag that is not a release tag (`v1.2.3-rc1` matches
     the `--match` glob, so the glob alone can't exclude it) is passed to `git describe` as
     `--exclude <tag>`.
  2. Run `git describe --tags --long --abbrev=7 --match 'v[0-9]*.[0-9]*.[0-9]*' <excludes>`. Do not
     pass `--dirty`: a dirty tree is ignored.
  3. Parse `v<X>.<Y>.<Z>-<N>-g<sha>`. N == 0 gives `X.Y.Z`. Otherwise `X.Y.(Z+1).dev<N>+g<sha>`.
  4. If describe fails because no tag is reachable, print `0.0.0+g` plus `git rev-parse --short=7
     HEAD`. If even that fails (no commits), exit 1 with `No commits yet.`
- `next`:
  1. List all release tags and take the max. None gives `0.1.0`, whatever the bump, unless `HEAD` is
     tagged, which cannot happen with no release tag.
  2. `git tag --points-at HEAD`, filtered to release tags. If any, print
     `HEAD is already released as v<highest on HEAD>.` to stderr and exit 1. This check runs before
     the bump and applies to every bump.
  3. Bump: major gives `(X+1).0.0`, minor `X.(Y+1).0`, patch `X.Y.(Z+1)`.
- argparse: a subparser with `required=True` and `dest="command"` for `describe` and `next`. `next`
  has `--bump` with `choices` and `required=True`. argparse exits 2 with usage on stderr for every
  bad case, with nothing on stdout. Tag lines are read with `splitlines()`.

Also add `deploy/release/` to nothing else: no `__init__.py` is needed because tests run the file as
a script. Mode: committed executable (`chmod +x`), with a `#!/usr/bin/env python3` shebang, since the
Proxmox host calls `python3`.

## Slices

1. Create `deploy/release/version.py` with the helpers, `describe` and `next`, and argparse wiring.
   Make it executable.
2. Delete the 15 `@pytest.mark.skip(reason="pending: F64 version helper")` lines in
   `tests/acceptance/test_f64_version_helper.py` (a parametrized test counts once per decorator) and
   change nothing else.
3. Run `uv run pytest tests/acceptance/test_f64_version_helper.py`, then `factory/validate lint`,
   `factory/validate typecheck`, `uv run mypy --strict deploy/release/version.py`, and
   `factory/validate all`.

## Test Plan

The acceptance file is the test suite (written before the code; no new test files are needed):

- Release tag on `HEAD`, the dev version after 3 commits, no tag, and ignored non-release tags
  (`describe`): the first four `describe` tests.
- Newest reachable tag: a tag on another branch is ignored
  (`test_f64_describe_uses_the_newest_tag_reachable_from_head`).
- Bump results, no-tag `0.1.0`, version-not-date order, ignored tags, and the already-released exit
  (`next`): the `test_f64_next_*` tests.
- Usage exit 2 and the not-a-repo exit 1 (`GIT_CEILING_DIRECTORIES` stops git finding a parent repo):
  `test_f64_bad_command_or_bump_exits_2_with_usage` and
  `test_f64_outside_a_git_repository_exits_1`.
- Stdlib-only imports: `test_f64_helper_imports_only_the_standard_library` (an AST check).
- Parity with `hatch-vcs` on a clean tree: `test_f64_describe_matches_hatch_vcs_for_the_same_commit`.
- By hand: mypy strict on the file, and ruff via `factory/validate lint`.

## Risks

- `git describe --exclude` needs git 2.13 or newer; current macOS, Debian and Proxmox hosts have it.
  A tag whose name contains glob characters is passed as a glob pattern. Non-release tags like that
  are unlikely, and the effect would be only an extra exclusion.
- A repo with thousands of non-release tags makes a long `git describe` command line. Unlikely here.
  A fallback to parsing `git log` is not planned.
- The parity test needs network to build `hatch-vcs`; it skips with its reason if it cannot.
- A dirty tree is ignored by `describe` but adds a suffix in `hatch-vcs`. Only clean-tree output is
  promised to match (task note).
- mypy does not cover `deploy/`. Running it by hand keeps the file clean, and the plan does not widen
  `pyproject.toml`'s `files` (out of scope).

## Decisions

- `describe` excludes non-release tags with `--exclude` flags in addition to `--match`, rather than
  using the `--match` glob alone — the glob also matches `v1.2.3-rc1` and `v1.2.3.4`, which would make
  a non-release tag on `HEAD` change the output (AT-065 requires it to be ignored).
- A repository with no commits exits 1 with `No commits yet.` and a missing `git` binary exits 1 with
  `git is not installed.` — the PRD is silent, and a clear failure with nothing on stdout fits the
  stated error rules.
- When several release tags sit on `HEAD`, `next` names the highest in the "already released"
  message — a deterministic choice where the task is silent.
- mypy is run on `deploy/release/version.py` by hand, and `pyproject.toml` is not changed — the task
  allows this and keeps the task small.
