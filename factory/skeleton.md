## Summary

Skeleton for RUN-2026-11-29-PROJECT-SKEL. It contains:
- `pyproject.toml` (hatchling, src layout, Python 3.12, ruff, mypy strict, pytest config per ADR-001 and ADR-003) and `uv.lock`
- runtime dependencies: fastapi, uvicorn, jinja2, python-multipart, sqlalchemy, alembic, httpx, pydantic-settings, anthropic, openai, google-genai
- dev dependencies: pytest, pytest-playwright, ruff, mypy
- `src/mealie_manager/main.py`: `create_app()` with `GET /health`
- `tests/integration/test_health.py`: one passing test for the health path
- `.github/workflows/ci.yml`, `.python-version`, `.gitignore`

Ruff excludes `factory/` (via `extend-exclude`) so factory markdown with code samples is not reformatted.

## Environment Check

Required: `uv` (per `factory/stack.toml`). Present. Python 3.12.16 was installed by uv.
After `uv sync --locked`, browsers need `uv run --locked playwright install chromium`.

## Validation Evidence

`factory/validate all` output:

```
PASS  lint: ruff check . && ruff format --check .  (9 files already formatted)
PASS  typecheck: mypy  (Success: no issues found in 5 source files)
PASS  test: pytest  (1 passed)
RESULT: PASS (3/3 passed)
```

## Validator Self-Test

Self-test paths from `factory/stack.toml`:
- lint: `src/mealie_manager/factory_selftest_lint.py`, under the ruff target `.` and the `src` package. An unused `import os` fails ruff (F401).
- test: `tests/test_factory_selftest.py`, under pytest `testpaths = ["tests"]`. A failing test there fails pytest.

Not planted by me; the factory plants them when the phase advances.

## Repository

The CI workflow is at `.github/workflows/ci.yml`. It has one job named `validate`, runs on
`pull_request` and on `push` to `main`, and does setup-uv, Python 3.12, `uv sync --locked`, a
Chromium install, then `factory/validate all`. `uv.lock` is committed.
