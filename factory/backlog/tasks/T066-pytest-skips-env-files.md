# T066 — Make pytest skip .env files
Epic: E26
Milestone: M11
Depends on: None
Size: S
Priority: 100
Acceptance tests: AT-059

## Summary

pytest no longer looks at `.env` files while collecting, so the suite can start inside the factory's
OS sandbox (PRD 010, ADR-025).

## Scope

In scope:
- `addopts` under `[tool.pytest.ini_options]` in `pyproject.toml` gains `--ignore-glob=.env*`.
- Turning on AT-059.

Out of scope: any change to `src/`, the UI, CI, the browser tests, `tests/unit/test_packaging.py`,
dependencies and `uv.lock`, `factory/stack.toml` or `factory.toml` (turning the sandbox on is the
human's step); a `collect_ignore_glob` in a `conftest.py` or a second pytest configuration file
(ADR-025).

## Acceptance Criteria

- [ ] AT-059 is enabled and passes.
- [ ] `addopts` is exactly
      `-ra -rs --strict-markers --strict-config -m 'not smoke' --ignore-glob=.env*`, and
      `testpaths`, `markers` and `xfail_strict` are unchanged.
- [ ] `uv run --locked pytest` passes.
- [ ] `uv run --locked pytest --collect-only -q` reports the same number of tests before and after
      the `pyproject.toml` edit.
- [ ] The run inside the sandbox is reported as not run unless it was actually run.
- [ ] `factory/validate all` passes.

## Notes

AT-059 is the PRD's "unit test"; do not add a second copy under `tests/unit/`. The PRD's other two
examples are a validation run and the factory's next sandboxed run, not test functions.

The option affects collection only: `tests/unit/test_packaging.py` still opens `.env.example` by
path. Leave it as it is.
