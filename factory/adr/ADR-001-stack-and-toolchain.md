# ADR-001: Stack and toolchain

## Status

Accepted (RUN-2026-11-29-PROJECT-ARCH). The Pico.css styling decision in "Front end" is
Superseded by ADR-009; everything else here still holds. Amended by ADR-026 (published image,
deploy scripts, the `shellcheck-py` dev dependency).

## Context

The PRD names the stack: Python 3.12, FastAPI, server-rendered Jinja2 with HTMX and no JS
build step, SQLite through SQLAlchemy and Alembic, httpx for Mealie, the official `anthropic`,
`openai` and `google-genai` SDKs, pytest and Playwright, and a Docker image with a
`docker-compose.yml` example. It does not name a package manager, a lint, format or type-check
tool, a config library, a password hasher, an encryption library, or a sync-versus-async style.

## Decision

- **Language/runtime:** CPython 3.12. `requires-python = ">=3.12,<3.13"` and a `.python-version`
  file containing `3.12`.
- **Package manager:** `uv`. One `pyproject.toml` (build backend `hatchling`, src layout) and a
  committed `uv.lock`. Dependency install is `uv sync --locked` followed by
  `uv run --locked playwright install --with-deps chromium` (CI) or
  `uv run --locked playwright install chromium` (dev machine). Every check runs through
  `uv run --locked`, so a `pyproject.toml` edited without re-locking fails loudly.
- **Runtime dependencies:** `fastapi`, `uvicorn[standard]`, `jinja2`, `python-multipart`
  (forms), `pydantic-settings` (environment config), `sqlalchemy>=2.0`, `alembic`, `httpx`,
  `itsdangerous` (signed session cookie, used by Starlette's `SessionMiddleware`),
  `cryptography` (Fernet + HKDF), `argon2-cffi` (password hash), `anthropic`, `openai`,
  `google-genai`.
- **Dev dependencies** (uv `dev` group): `pytest`, `pytest-playwright`, `respx`,
  `beautifulsoup4`, `ruff`, `mypy`.
- **Front end:** HTMX 2.x vendored as one file, `src/mealie_manager/web/static/htmx.min.js`.
  **Styling (amended after M1, by a human):** Pico.css v2.0.6, the *classless* build, vendored as
  `src/mealie_manager/web/static/pico.classless.min.css` (sha256 `c7a78913…1c44`, verified
  identical on unpkg and jsDelivr). It styles semantic HTML with no classes: typography, forms,
  buttons, tables, nav, and light or dark mode from the OS setting. `app.css` is loaded after it
  and holds only app-specific layout, using Pico's `--pico-*` variables. No npm, no CDN.
- **Style:** synchronous throughout. Route handlers are plain `def` (FastAPI runs them in its
  threadpool), `httpx.Client`, sync SQLAlchemy `Session`, the SDKs' sync clients. One user, one
  process, one worker (intake), so async buys nothing and complicates tests.
- **Lint and format:** `ruff check .` and `ruff format --check .`. Rules:
  `E, W, F, I, B, UP, SIM, N, S, PT, RUF`, line length 100, target `py312`; tests ignore
  `S101, S105, S106`.
- **Type check:** `mypy` in `strict` mode with the `pydantic.mypy` plugin, configured in
  `pyproject.toml` (`[tool.mypy] files = ["src", "tests"]`, so plain `mypy` checks both);
  tests relax `disallow_untyped_defs` only.
- **Tests:** `pytest` (config in `pyproject.toml`), Playwright through `pytest-playwright`.
- **Validate checks** (`factory/stack.toml`): `lint`, `typecheck`, `test`. No `build` check:
  a Python app has no compile step, and the real artefact is the Docker image, which CI builds
  in its own job (it needs Docker, which agents' validate runs must not depend on).
- **Shipping:** `Dockerfile` on `python:3.12-slim`, `uv` copied from the official uv image,
  `uv sync --locked --no-dev`, non-root user, `VOLUME /data`, port `8000`, command
  `uvicorn --factory mealie_manager.main:create_app --host 0.0.0.0 --port 8000` (single
  worker). `docker-compose.yml` runs it next to a pinned Mealie v2 image.

## Consequences

- `uv` is the only tool that must be on PATH; it fetches Python 3.12 if missing.
- Playwright needs Chromium installed after `uv sync`; without it `test` fails (a check that
  cannot run is a failure, never a silent skip).
- Sync handlers block a threadpool thread during Mealie/LLM calls; fine for one user.

## Alternatives Considered

- **pip + venv + requirements.txt / Poetry / PDM:** pip has no lockfile by default; Poetry and
  PDM work but uv is faster and now the most common choice for new projects.
- **Async (AsyncClient, async SQLAlchemy):** more moving parts, harder test fixtures, no benefit
  for a single-user app.
- **flake8 + black + isort:** three tools where ruff covers all of them.
- **pyright instead of mypy:** both fine; mypy is the more conventional CI choice and has a
  pydantic plugin.
- **bcrypt instead of argon2:** PRD allows either; argon2id is the current recommendation.
- **HTMX from a CDN:** breaks offline/self-hosted installs and adds a third-party dependency.
- **Hand-written CSS only (the original M1 choice):** it shipped a near-unstyled UI. It was
  replaced by Pico after M1.
- **Tailwind / Bootstrap:** both need a build step or a class on every element; Pico's classless
  build fits server-rendered semantic HTML with no build step.
- **A `build` check running `docker build` or `uv build`:** `docker build` needs Docker in every
  agent session; `uv build` proves little for an app that is not published as a wheel.
