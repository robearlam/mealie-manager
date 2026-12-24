---
name: coding-standard
description: Python 3.12 / FastAPI / SQLAlchemy / HTMX conventions for Mealie Manager; use whenever writing or reviewing code in src/ or tests/.
---

# Coding standard — Mealie Manager

Binding decisions: `factory/adr/ADR-001` to `ADR-008`. This file is how to apply them.

## Toolchain

- Python 3.12 only. Use 3.12 syntax: `X | None`, `list[str]`, `type` aliases, `StrEnum`,
  `match` where it clarifies. No `from __future__ import annotations` (not needed).
- Dependencies: `uv add <pkg>` / `uv add --dev <pkg>`; never hand-edit versions without
  `uv lock`. Commit `uv.lock`. No new dependency without an ADR-worthy reason in the task record.
- Checks: `factory/validate lint typecheck test`. Auto-fix: `uv run ruff check --fix .` and
  `uv run ruff format .`.
- mypy strict must pass: annotate every function in `src/`, no bare `Any`, no
  `# type: ignore` without an error code and a reason comment.

## Layers (ADR-002)

- `domain/` is pure: standard library only. No `datetime.now()`, no `random` without a passed
  seed, no I/O. Take `today: date` or `clock: Clock` as arguments.
- `clients/` translate external JSON into `domain.models` dataclasses at the boundary. Raw
  dicts never leave a client.
- `services/` hold use cases. Constructor-inject collaborators (`MealieClient`, repositories,
  `RecipeUrlFinder`, `Clock`). No module-level singletons.
- `web/routes/` handlers: parse form → one service call → render. No SQL, no httpx, no
  planning logic in handlers.
- `db/repositories.py` is the only place that builds SQLAlchemy queries.

## Naming

- Modules and functions `snake_case`, classes `PascalCase`, constants `UPPER_SNAKE`.
- Domain vocabulary is fixed: `Slot`, `Meal` (`breakfast|lunch|dinner`), `LeftoverMode`
  (`next_day_lunch|same_meal|none`), `SlotKind` (`recipe|leftover|empty`), `ingredient key`,
  `staples`, `no_repeat_days`, `suggestion`, `placement` (`fill|swap|none`), `site rule`.
  Do not invent synonyms (no "dish", "course", "blacklist").
- Enum values equal the strings stored in SQLite and used in form fields.
- Tests: `test_<behaviour>`; acceptance tests `test_fNN_<behaviour>`.

## Data classes and models

- Domain models: `@dataclass(frozen=True, slots=True)`. Collections in them are `tuple` or
  `frozenset`.
- Form input: Pydantic v2 models in `web/forms.py` with `Annotated[Model, Form()]`. Field
  constraints carry the PRD's exact messages (e.g. `Choose at least one meal`,
  `Must be between 0 and 365`).
- ORM: SQLAlchemy 2.0 declarative with `Mapped[...]` and `mapped_column`. No legacy
  `Query` API; use `select()` with `session.scalars(...)`.

## Errors

- Each client defines a small hierarchy (`MealieError`, `LlmError`) with subclasses for auth,
  unreachable and API errors (ADR-005, ADR-007). Wrap library exceptions with
  `raise MealieUnreachableError(url) from exc`.
- Services let typed errors propagate or convert them into result objects (e.g. save results
  per slot). Never `except Exception:` except at the one top-level handler in `main.py`, which
  logs and renders a 500 page, and at the top of the plan-run worker thread (ADR-015).
- A background thread builds its own session and clients. Never hold a SQLite write transaction
  across a network call.
- User-facing message strings live in the exception's `user_message` property or in
  `web/messages.py`; tests assert on the exact PRD text.
- Never log or render API keys, the secret key, the password or its hash. Use
  `security.mask()` for display.

## HTTP and external calls

- `httpx.Client` only, always with explicit timeouts (ADR-005). Never `requests`.
- Never call any web URL directly from the app; page fetching is Mealie's `test_scrape` /
  `create_from_url`.
- The LLM reply is parsed for URLs only; discard all other content.

## Templates and front end

- Jinja2 autoescape on (default for `.html`). Never `|safe` on data from Mealie or the LLM.
- Full pages in `templates/pages/`, HTMX fragments in `templates/partials/`; a page includes
  its partials so both paths render the same markup.
- No inline `<script>` beyond HTMX config; no other JS libraries. Styles in `static/app.css`.

## Config and time

- Environment config only through `config.Settings` (`MEALIE_MANAGER_` prefix). Everything
  else is stored in SQLite settings.
- Dates are `datetime.date`; timestamps are timezone-aware UTC `datetime`. "Today" comes from
  the injected `Clock` and is the date in the process's local time zone, `TZ` (ADR-019).

## Community-style scripts (`ct/`, `install/`, ADR-028)

- Follow the community-scripts conventions: shared functions from `community-scripts/core`,
  `catch_errors`, `msg_info`/`msg_ok`/`msg_error`, `$STD`, no `set -euo pipefail`. Never copy a
  shared function into this repo.
- Committed executable, clean under `bash -n` and `shellcheck`; each `disable` has a reason.
- Never print the secret key, hold it in a variable or pass it as an argument.

## Shell scripts (`deploy/`, ADR-026)

- `#!/usr/bin/env bash`, `set -euo pipefail`, committed executable, clean under `bash -n` and
  `shellcheck`.
- Must run on bash 3.2 with BSD or GNU tools.
- Never print the secret key or pass it as a command argument; create files holding it under
  `umask 077`.
- Versions and the app's start command follow the `Dockerfile`; don't copy a version number.

## Style

- Ruff format (line length 100) is authoritative. Imports sorted by ruff (`I`).
- Docstrings on public service and domain functions: one line on what, plus the PRD feature
  number when it implements one (`"""Fill slots ... (F04)."""`).
- Keep functions under ~40 lines; split pure helpers into `domain/`.
