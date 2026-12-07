# ADR-025: pytest skips .env files at collection

Date: 2026-12-08

## Status

Accepted (RUN-2026-12-08-PROJECT-ARCHREV). Amends ADR-003 (pytest config).

## Context

Inside the factory's OS sandbox (factory decisions D-050 and D-051), `.env` files cannot be read
or looked at. pytest looks at every entry at the top of the project while collecting, so it stops
with `PermissionError` on `.env` before it runs a test. ADR-003 fixes the `addopts` string.

## Decision

`addopts` under `[tool.pytest.ini_options]` in `pyproject.toml` becomes:

```
-ra -rs --strict-markers --strict-config -m 'not smoke' --ignore-glob=.env*
```

Only `--ignore-glob=.env*` is new. The option lives there and nowhere else: no
`collect_ignore_glob` in a `conftest.py` and no second pytest configuration file.

In the installed pytest, `pytest_ignore_collect` matches the glob before it checks for a virtual
environment (`<path>/pyvenv.cfg`) or a directory, so a matched `.env` file is not looked at by
those checks.

## Consequences

- The option affects collection only. A test that opens a `.env*` file by path still does so
  (`tests/unit/test_packaging.py` reads `.env.example`). Whether the sandbox also refuses that
  file is shown by the first sandboxed run.
- pytest resolves the glob against the directory it is started in. Run it from the project root,
  as `factory/validate` does.
- pytest's directory scan comes before the ignore check. It needs no `stat` for a regular file,
  but it would for a `.env` that is a symlink, which this option does not cover.
- Unsandboxed and in CI, the same tests are collected as without the option.

## Alternatives Considered

- **`collect_ignore_glob` in a root `conftest.py`:** the same effect with a new file; the PRD
  asks for the `addopts` option.
- **`norecursedirs`:** applies to directories only, and is read after the checks that fail.
