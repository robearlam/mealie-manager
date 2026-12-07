# Change Intake — Increment 10

PRD: factory/prds/010-mealie-manager-env-ignore.md
Date: 2026-12-08

## Summary

The PRD makes pytest skip `.env` files so the suite can run inside the factory's OS sandbox (factory decisions D-050 and D-051). Under the sandbox `.env` cannot be read or looked at, and pytest looks at every file at the top of the project during collection, so today it stops with `PermissionError` before running a test. The one change is that `addopts` under `[tool.pytest.ini_options]` in `pyproject.toml` gains `--ignore-glob=.env*`. The app, its UI, CI, the browser tests, data, migrations, dependencies and `factory/stack.toml` do not change. It is one milestone. Turning the sandbox on in `factory.toml` is the human's step after this ships.

## Behaviour Changes

None

The PRD's "Changes to Existing Features" section says "No user-facing behaviour changes, and every existing acceptance test keeps running unchanged." The `pyproject.toml` edit it mentions is new feature 1 and changes nothing an acceptance test checks. No acceptance test may be superseded in this increment.

## New Behaviour

1. **pytest skips `.env` files.** `addopts` gains `--ignore-glob=.env*`. The existing options (`-ra -rs --strict-markers --strict-config -m 'not smoke'`), `testpaths`, the markers and `xfail_strict` stay as they are.
   - Needed: a test that reads `pyproject.toml` and checks that `addopts` includes `--ignore-glob=.env*`.
   - Needed: `uv run --locked pytest` passing, with the option itself collecting no more and no fewer tests than before.
   - Proof inside the sandbox comes from the factory's next sandboxed run, not from this increment.

No new dependencies, environment variables or stack entries.

## Contract Impact

None

The names involved are `addopts`, `[tool.pytest.ini_options]`, `--ignore-glob` and `pyproject.toml`. No acceptance test file refers to any of them. `tests/acceptance/test_f56_sandbox_browser.py` runs inner pytest sessions in a temporary directory, which the project's `addopts` is not meant to configure.

## Conflicts

None

Nothing in the PRD clashes with existing behaviour. ADR-003 (testing strategy) and ADR-024 (sandbox-safe browser) both still hold, and AT-057's host list is left alone.

## Assumptions

- The option does what the PRD intends on the installed pytest. In `_pytest/main.py`, `pytest_ignore_collect` matches `ignore_glob` before it calls `collection_path.is_dir()`, so a matched `.env` file is skipped before that look at it.
- "The same number of tests collected as before the change" is about the effect of the option. The new test this increment adds raises the total by its own count.
- The PRD calls its example a "unit test". Planning decides how it is registered under the project's acceptance-test convention (`tests/acceptance/test_fNN_*.py`, one test per PRD example). The other two examples are a validation run and a later sandboxed run, not test functions.
- The option goes into the existing `addopts` string. No `conftest.py` `collect_ignore_glob` and no second pytest configuration file is added.
- `.env*` also matches `.env.example`. That only stops pytest collecting it, which it never did as a test. Tests may still open it by path.
- "Unsandboxed and in CI, the output is the same" allows for the one added test.

## Risks

- **`.env.example` is read by an existing unit test.** `tests/unit/test_packaging.py` (`test_env_example_has_a_placeholder_key_and_no_real_secret`) opens it, and another test there only checks that the README names it. If the sandbox's `.env` rule also covers `.env.example`, that first test still fails inside the sandbox: `--ignore-glob` affects collection only, not file reads. Whether the rule covers it is not recorded in this project. The PRD says nothing else changes, so the test is left as it is.
- **Not proven inside the sandbox.** The sandbox is off until after this increment. Unsandboxed runs show only that nothing regressed, and the unit test shows only that the option is present.
- **Relative to the working directory.** pytest resolves the glob against the directory it is started in. It covers the root `.env` when pytest runs from the project root, as `factory/validate` and the PRD's command do, but not when started from a subdirectory.
- **Other top-level looks.** The option only covers pytest's collection. If another check in `factory/validate all` (ruff, mypy) or another pytest step stats `.env`, it would surface only in the sandboxed run.
