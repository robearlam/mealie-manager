# QA Review — T066: Make pytest skip .env files

Task: T066
Run: RUN-2026-12-08-T066-QA

## Verdict

Pass With Minor Issues

No blocking issues. The one item under Issues concerns how Build gathered its evidence, not the code.

`factory/validate all` reproduced: PASS (3/3). Lint passed (254 files formatted), typecheck passed (249 source files), test 1923 passed, 21 skipped, 12 deselected. The skips shown are contract tests with `MEALIE_TEST_URL` unset.

**Not run: the suite inside the factory's OS sandbox.** Nothing here shows that pytest now starts there. The first sandboxed factory run is what will show it (PRD 010, ADR-025).

**Not run by QA: `uv run --locked pytest --collect-only -q`.** QA is limited to `factory/validate` and read-only git. The collection criterion is checked as described below.

## Acceptance Criteria Review

- AT-059 enabled and passes: met. The diff removes the skip marker and the then-unused `import pytest` with its blank line (a recorded Plan decision). Docstring and assertion are unchanged. `acceptance.toml` has `enabled = true`, and the full run passes with no pending skip.
- `addopts` exact, other keys unchanged: met. `pyproject.toml:62` is `-ra -rs --strict-markers --strict-config -m 'not smoke' --ignore-glob=.env*`. The diff changes only that line, so `testpaths`, `markers` and `xfail_strict` are as before.
- `uv run --locked pytest` passes: met (run by `factory/validate test`).
- Same number of tests collected before and after: met. The after totals from my run are 1944 selected (1923 passed, 21 skipped) and 12 deselected, 1956 in all. These match Build's pre-edit reading of 12/1956 from `--collect-only -q -m smoke`, which I did not rerun. Independently, the only tracked path starting with `.env` is `.env.example`, which is not a test file, so the glob can remove no test.
- Sandbox run reported as not run: met (`build.md` Summary, and above).
- `factory/validate all` passes: met.
- Only `pyproject.toml` and the F58 test changed as product files, `uv.lock` unchanged (plan AC7): met. The third file in the commit is `factory/backlog/acceptance.toml`.

Plan and ADR-025: the code matches. The option is in `addopts` only, with no `conftest.py` entry or second configuration file. In the installed pytest, `pytest_ignore_collect` (`_pytest/main.py:463`) matches the ignore glob before the virtual-environment and directory checks (lines 467 and 470), as the ADR states.

No `.github/` change, no change to `src/` or the browser tests, and no mockup is named, so there is no screen comparison. No earlier increment's acceptance test was touched.

## Correctness Pass Findings

None. The correctness pass was skipped by review scope (5 changed lines).

## Issues

1. Non-blocking, Low: Build did not compare the planned `--collect-only -q` summary lines. It ran that command before the edit only, without seeing the summary, and substituted `-m smoke` and `-qq` runs before and after (`build.md`, Validation Evidence). Does not block: the substitution is stated openly, the totals agree with the reproduced full run, and the criterion holds.

## Test Coverage Review

- AT-059 reads `pyproject.toml` and checks that the split `addopts` contains `--ignore-glob=.env*`. It would fail without the change.
- It checks presence only. The exact string and the unchanged keys were checked by reading the file and the diff.
- The collection and validation criteria are proven by runs, not test functions, as the task intends.
- Not covered here: pytest's behaviour when `.env` cannot be looked at (see Verdict).
- No fakes or stand-ins are involved, so the D-044 rule is not triggered.

## Follow-ups

None. The non-blocking item needs no task. The remaining proof comes with the first sandboxed factory run.
