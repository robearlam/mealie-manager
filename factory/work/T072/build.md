# Build Record — T072: Show the version from git tags in the app

Run: RUN-2026-12-09-T072-BUILD

## Summary

Implemented the plan per ADR-027. `pyproject.toml` now has a dynamic version from `hatch-vcs`
(fallback `0.0.0`, ADR-027's `git_describe_command`; setuptools-scm accepted it, so the
`scm.git.describe_command` fallback spelling was not needed) plus a `[tool.uv] cache-keys` entry.
`uv lock` and `uv sync --locked` pass (the installed version in a tagless checkout is a dev string).
`version.get_version()` reads the installed metadata (fallback `0.0.0`); `create_app` calls it once,
stores `app.state.app_version`, and sets the `app_version` Jinja global. `Overrides.app_version`
stubs it. `base.html` has the `data-testid="app-version"` footer after `</main>`; `app.css` has a
`body > footer` rule (token colour, 13px, centred) and the narrow-screen padding. `/healthz` returns
`{"status": "ok", "version": ...}`. The Dockerfile has `ARG APP_VERSION=0.0.0`, the OCI version
label, and `SETUPTOOLS_SCM_PRETEND_VERSION=$APP_VERSION` on both `uv sync` lines (no `ENV`).

## Files Changed

- `pyproject.toml`, `uv.lock`
- `Dockerfile`
- `src/mealie_manager/version.py` (new)
- `src/mealie_manager/main.py`
- `src/mealie_manager/web/routes/health.py`
- `src/mealie_manager/web/templates/base.html`
- `src/mealie_manager/web/static/app.css`
- `tests/acceptance/test_f63_version_in_app.py` (skip markers removed; unused `pytest` import dropped)
- `tests/integration/test_health.py`
- `tests/unit/test_version.py` (new), `tests/unit/test_packaging.py`
- `factory/backlog/acceptance.toml` (AT-064 enabled)

No CI workflow changes.

## Validation Evidence

- `uv lock`: resolved 74 packages, mealie-manager now dynamic.
- `uv sync --locked`: built and installed mealie-manager with a dev version string.
- `factory/validate all`: first run failed lint (unused `pytest` import in the acceptance file, fixed);
  second run PASS 3/3:
  - lint: PASS (ruff check and format, 272 files formatted)
  - typecheck: PASS (mypy strict, 267 source files)
  - test: PASS, 2000 passed, 70 skipped, 12 deselected (contract tests skip without
    `MEALIE_TEST_URL`)

## Acceptance Tests Enabled

AT-064 (`tests/acceptance/test_f63_version_in_app.py`, all seven tests): skip markers removed,
`enabled = true` in `factory/backlog/acceptance.toml`. All pass.

## Assumptions and Follow-ups

- No `factory/standards` additions: `app-version` is already in the design vocabulary.
- The only edit outside the plan's file list is `factory/backlog/acceptance.toml`, as required.
