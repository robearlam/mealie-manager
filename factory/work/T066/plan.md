# Task Plan — T066: Make pytest skip .env files

Task: T066
Run: RUN-2026-12-08-T066-PLAN
Date: 2026-12-08

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

pytest no longer looks at `.env` files while collecting, so the suite can start inside the
factory's OS sandbox (PRD 010 feature 1, ADR-025). Everywhere else it collects the same tests as
before. The app itself does not change.

## Acceptance Criteria <!-- required -->

Turns on **AT-059** (`tests/acceptance/test_f58_env_ignore.py`).

1. AC1: `test_f58_pytest_addopts_ignores_env_files` has no skip marker and passes. Its docstring
   and assertion are unchanged.
2. AC2: in `pyproject.toml`, `[tool.pytest.ini_options].addopts` is exactly
   `-ra -rs --strict-markers --strict-config -m 'not smoke' --ignore-glob=.env*`.
   `testpaths`, `markers` and `xfail_strict` are unchanged.
3. AC3: `uv run --locked pytest`, run from the project root, passes.
4. AC4: `uv run --locked pytest --collect-only -q` reports the same totals (collected and
   deselected) before and after the `pyproject.toml` edit.
5. AC5: the build report says the run inside the sandbox was **not run**, unless it was actually
   run there.
6. AC6: `factory/validate all` passes.
7. AC7: the only product files changed are `pyproject.toml` and
   `tests/acceptance/test_f58_env_ignore.py`. `uv.lock` is unchanged.

## Design <!-- required -->

No UI, HTTP route, data model or integration contract change. The only change is pytest
configuration. In `pyproject.toml`, the `addopts` line becomes:

```toml
addopts = "-ra -rs --strict-markers --strict-config -m 'not smoke' --ignore-glob=.env*"
```

The value stays one TOML basic string. `--ignore-glob=.env*` goes last and needs no extra quoting.

## Approach <!-- required -->

Append the one option to `addopts`, as ADR-025 decides. ADR-025 amends the `addopts` string quoted
in ADR-003; do not edit either ADR. Do not add a `collect_ignore_glob` to a `conftest.py`, a second
pytest configuration file, or a copy of the test under `tests/unit/`.

Files affected:

- `pyproject.toml`: the `addopts` line only.
- `tests/acceptance/test_f58_env_ignore.py`: delete the
  `@pytest.mark.skip(reason="pending: F58 pytest skips .env files")` line, then the unused
  `import pytest` line and the blank line before it (see Decisions).

Leave `tests/unit/test_packaging.py` as it is. The option affects collection only, so that test
still opens `.env.example` by path.

Do not read, create, move or delete any `.env` file. Nothing in this task needs one.

## Slices <!-- required -->

1. **Baseline.** Before editing anything, run `uv run --locked pytest --collect-only -q` from the
   project root and note the summary line with the collected and deselected totals.
2. **Option and test.** Edit the `addopts` line, then turn on AT-059 as described in Approach.
3. **Verify.** Run `uv run --locked pytest --collect-only -q` again and compare with the baseline.
   Then run `uv run --locked pytest` and `factory/validate all`. Record both collection summary
   lines and the sandbox status in the build report.

## Test Plan <!-- required -->

| Criterion | Proof |
|---|---|
| AC1 | `uv run --locked pytest tests/acceptance/test_f58_env_ignore.py`: 1 passed, 0 skipped. |
| AC2 | Diff of `pyproject.toml` shows one changed line with the exact string. AT-059 checks only that the option is present, so QA compares the whole string and the other keys by reading the file. |
| AC3 | `uv run --locked pytest` exits 0. |
| AC4 | The two `--collect-only -q` summary lines from slices 1 and 3 match. Removing a skip marker does not change the count, because skipped tests are already collected. |
| AC5 | Read the build report. |
| AC6 | `factory/validate all` exits 0. |
| AC7 | `git status` and the diff against `main`. |

No new tests. The PRD's other two examples are a validation run (AC3, AC6) and the factory's next
sandboxed run, not test functions.

## Risks

- The sandbox may also refuse `.env.example`, which `tests/unit/test_packaging.py` reads. That
  would show only in the first sandboxed run and is outside this task (ADR-025).
- pytest resolves the glob against the directory it is started in, so run every command from the
  project root.
- A `.env` that is a symlink is still looked at during pytest's directory scan (ADR-025). Not
  covered here.
- Other tools in `factory/validate all` could look at `.env` inside the sandbox. This option covers
  pytest collection only.

## Decisions

- Turning on AT-059 also removes the `import pytest` line and its blank line from
  `tests/acceptance/test_f58_env_ignore.py`. The skip marker is its only use, so ruff F401 would
  fail `factory/validate lint`. This goes one step past "removes the marker and nothing else" and
  does not weaken the test.
