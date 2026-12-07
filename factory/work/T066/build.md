# Build Record — T066: Make pytest skip .env files

Task: T066
Run: RUN-2026-12-08-T066-BUILD
Date: 2026-12-08

## Summary

Added `--ignore-glob=.env*` to the end of pytest's `addopts` (ADR-025) and turned on AT-059. The
app itself is unchanged. Commit: `23ccbae`.

The run inside the factory's OS sandbox was **not run**. Every result below comes from an ordinary
run on macOS from the project root, so it does not show that the suite now starts in the sandbox.

## Files Changed

- `pyproject.toml`: the `addopts` line only. It is now
  `-ra -rs --strict-markers --strict-config -m 'not smoke' --ignore-glob=.env*`.
- `tests/acceptance/test_f58_env_ignore.py`: removed the skip marker, plus the then-unused
  `import pytest` line and its blank line (decided at Plan). Docstring and assertion unchanged.
- `factory/backlog/acceptance.toml`: AT-059 set to `enabled = true`.

`uv.lock` is unchanged. No `.env` file was read, created, moved or deleted.

## Validation Evidence

| Command | Result |
|---|---|
| `uv run --locked pytest tests/acceptance/test_f58_env_ignore.py` | 1 passed, 0 skipped |
| `uv run --locked pytest` | exit 0: 1956 collected, 12 deselected, 1944 selected; 1923 passed, 21 skipped |
| `factory/validate all` | PASS (3/3): lint passed; typecheck passed (249 source files); test 1923 passed, 21 skipped, 12 deselected, 11 warnings |

The 21 skips are the contract tests (`MEALIE_TEST_URL` is not set).

Collection totals before and after the `pyproject.toml` edit (AC4):

| Command | Before | After |
|---|---|---|
| `uv run --locked pytest --collect-only -q -m smoke` | `12/1956 tests collected (1944 deselected)` | `12/1956 tests collected (1944 deselected)` |
| `uv run --locked pytest --collect-only -qq` | per-file counts | the same per-file counts |

The plan's `--collect-only -q` was run before the edit, but its output was too long to show the
closing summary line, and it was not rerun afterwards. The two commands above stand in for it: the
first gives the overall total (1956) and the number of smoke tests that the default run deselects
(12), the second the default selection file by file. Both matched. The full run after the edit
reports `1956 items / 12 deselected / 1944 selected`.

## Acceptance Tests Enabled

- AT-059 (`tests/acceptance/test_f58_env_ignore.py`): enabled and passing.

## Assumptions and Follow-ups

- The first sandboxed factory run is what will show whether the suite starts there. The plan's
  risks still apply: the sandbox may also refuse `.env.example`, which
  `tests/unit/test_packaging.py` reads.

## Standards Additions

None.
