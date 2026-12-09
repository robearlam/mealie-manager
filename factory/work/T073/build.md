# Build Record — T073: Work out versions with one helper script

Run: RUN-2026-12-09-T073-BUILD

## Summary

Added `deploy/release/version.py`, a stdlib-only script with `describe` and `next --bump
minor|patch|major`, as the plan describes. `describe` excludes non-release tags with `--exclude`
flags on top of `--match`. `next` checks for a release tag on `HEAD` before bumping. Argparse handles
usage errors (exit 2). The script uses Python 3.11-compatible syntax (a plain `Version` alias, not
a `type` statement). Removed the 14 pending skip markers in the AT-065 file and changed nothing else
in it. (The plan said 15; the file has 14 decorators.)

Not done: the executable bit. The sandbox denied `chmod +x` and `git update-index --chmod=+x`, so
the file is committed with mode 100644. The shebang is in place. Tests run it as `python script`, so
they pass. Someone needs to run `git update-index --chmod=+x deploy/release/version.py` (or chmod and
re-add) before M15 calls it directly.

## Files Changed

- `deploy/release/version.py` (new)
- `tests/acceptance/test_f64_version_helper.py` (skip markers removed)
- `factory/backlog/acceptance.toml` (AT-065 `enabled = true`)
- `factory/work/T073/build.md`

## Validation Evidence

- `uv run pytest tests/acceptance/test_f64_version_helper.py`: 22 passed (the hatch-vcs parity test
  ran and passed, not skipped).
- `uv run mypy --strict deploy/release/version.py`: Success, no issues found in 1 source file.
- `factory/validate all`: PASS (3/3). lint pass (273 files formatted, ruff clean on `deploy/`);
  typecheck pass (267 source files); test pass: 2022 passed, 48 skipped, 12 deselected.

No CI changes.

## Acceptance Tests Enabled

- AT-065 `tests/acceptance/test_f64_version_helper.py`: skip markers removed, `enabled = true` in
  `factory/backlog/acceptance.toml`.

## Assumptions and Follow-ups

- Exec bit missing (see Summary); follow-up for the human or the next task.
- Decisions follow the plan: `No commits yet.` and `git is not installed.` both exit 1; with several
  release tags on `HEAD`, the highest is named.
