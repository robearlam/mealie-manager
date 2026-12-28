# AGENTS.md — Mealie Manager

Self-hosted companion web app for a Mealie v2 instance. It builds meal plans from the Mealie
library (meal fit, maximum ingredient reuse weighted to perishables, leftovers, hard no-repeat
window), optionally finds real web recipes through an LLM's web-search tool (Mealie validates and
imports them after user approval), and saves the plan and a shopping list back to Mealie. One
optional AI provider also classifies recipes, ingredients and dish names (labels only) and reads a
plan description into form settings. It never invents recipes.
Single admin password, no user accounts, one Docker container (or a native Proxmox LXC install,
ADR-028), one SQLite file. The default port is 6325.

Spec: `factory/prd.md`, `factory/intake.md`. Decisions: `factory/adr/` (binding).
Standards: `factory/standards/` (coding, testing, design) — preloaded as skills.

## Stack

Python 3.12 · uv · FastAPI · Jinja2 + vendored HTMX 2 · hand-written CSS from the design tokens
(`factory/design/`, no CSS framework, self-hosted fonts) · SQLAlchemy 2 + Alembic (SQLite) ·
httpx · `anthropic` / `openai` / `google-genai` · pytest + Playwright · ruff · mypy (strict).

## Layout

```
src/mealie_manager/
  main.py config.py clock.py security.py
  domain/     pure logic: models, planner, variety, ingredients, domains, suggestions, insights,
              mealfit, reuse, levels
  clients/    mealie.py, llm/{base,anthropic,openai,gemini}.py
  db/         models, session, repositories, migrations/ (Alembic)
  services/   settings, auth, library, planning, suggestion, save, classification, describe
  web/        deps.py, forms.py, routes/, templates/{pages,partials}/, static/
tests/
  fakes/      FakeMealie (httpx.MockTransport), FakeUrlFinder, FakeClassifier, FakeDescriber
  unit/ integration/ acceptance/ browser/ contract/ smoke/
Dockerfile  docker-compose.yml  pyproject.toml  uv.lock  alembic.ini
deploy/       docker/deploy.sh (ADR-026), release/version.py (ADR-027)
ct/ install/  community-scripts style Proxmox installer (ADR-028); tests/ci/ exercises it in CI
.github/workflows/   ci.yml, release.yml (manual; publishes to GHCR, ADR-027)
```

Imports point downward only: web → services → (domain, clients, db). `domain/` is pure.

## Commands

Always validate through the factory script:

- `factory/validate lint` — ruff check + ruff format --check
- `factory/validate typecheck` — mypy strict
- `factory/validate test` — pytest (unit, integration, acceptance, browser; contract skips
  without `MEALIE_TEST_URL`)
- `factory/validate all` — everything, before finishing any task

Setup: `uv sync --locked` then `uv run --locked playwright install chromium`.
Focused tests: `uv run pytest tests/unit -k <name>`. Fix style: `uv run ruff format .`.
New migration: `uv run alembic revision --autogenerate -m "<what>"`.

## Conventions

- Acceptance tests live in `tests/acceptance/test_fNN_*.py`, one test per PRD example. Pending
  ones carry `@pytest.mark.skip(reason="pending: FNN ...")`; the delivering task removes the
  marker and nothing else. Never use xfail for pending work.
- No real network, clock or randomness in tests: use `FakeMealie`, `FakeUrlFinder`,
  `FakeClassifier`, `FakeDescriber`, `FixedClock`, explicit `seed`.
- User-facing messages use the PRD's exact wording; tests assert them.
- Mealie is reached only via `clients/mealie.py`; LLMs only via `RecipeUrlFinder`,
  `RecipeClassifier` and `PlanDescriber`. The app never fetches web pages itself and never stores
  LLM text other than URLs, classification labels (meal fit, canonical name, perishable, dish
  name, and the calorie, protein and cost levels `low`/`medium`/`high`) and the chosen model. The
  model is chosen by the user from the key's own model list (ADR-014); the app only recommends
  one by family in `domain/modelchoice.py`, and there are no model names in code. A provider with
  no model chosen has AI features off. One AI provider
  at a time. Meal fit and reuse use the shared resolver in `domain/ingredients.py` and
  `domain/reuse.py`; the planner, insights and suggestions must not re-implement them.
- Recipe levels and preference points live in `domain/levels.py`; Mealie's figure wins over the
  AI's, and only levels are stored (ADR-029). A search gets preferences and meals through the
  finder's `prefer` (ADR-030). A plan description is only ever POSTed, never stored or logged
  (ADR-031). Meals already in Mealie count for reuse and no-repeat, not for buying or saving
  (ADR-032).
- Secrets: encrypted with keys derived from `MEALIE_MANAGER_SECRET_KEY`; never log or render
  them (show `••••` + last 4).
- Make plan and Regenerate run in a background thread behind HTMX, and synchronously without it;
  both go through `services/plan_run.py` (ADR-015). The thread builds its own session and clients,
  and no SQLite write transaction is held across a network call.
- An import is done once Mealie returns the slug: store it, and never call `create_from_url` for
  that suggestion again. Each recipe added to a plan's shopping list is recorded (ADR-018).
- After the read-back, the one import path has Mealie parse the ingredients
  (`services/ingredient_parsing.py`). A parse failure never fails or repeats the import (ADR-021).
- A web recipe with the same dish name as a library recipe is dropped; names are normalised in
  `domain/dishes.py` (ADR-020). A search gets the library's dish names through the finder's
  `avoid_dishes`; the `find_recipe_urls` call does not change (ADR-023).
- The version comes from `vX.Y.Z` git tags through `hatch-vcs`; never write a version in
  `pyproject.toml`. The app reads it once in `mealie_manager/version.py` (`app.state.app_version`);
  the footer and `/healthz` use that. `deploy/release/version.py` is the one place versions are
  worked out, and scripts and workflows call it. Only the manual `release.yml` publishes images
  (ADR-027).
- "Today" is the local date (`TZ`); stored times are UTC (ADR-019).
- Schema changes only through new Alembic revisions.
- Tests read HTML via `data-testid` attributes listed in the design standard.
- A browser test uses one browser context only: with `FACTORY_SANDBOX=1` each gets its own
  single-process Chromium (ADR-024).
- Add dependencies with `uv add`; commit `uv.lock`.
- The `Dockerfile` is the source for the uv version and the start command; the Proxmox install
  script reads or matches it. Tests never reach Docker, Proxmox, GitHub or GHCR (ADR-026, ADR-028).
- UI colours, sizes and radii come from `factory/design/tokens.css` (copied to
  `web/static/tokens.css`); never hard-code them. Fonts are vendored with `factory-fetch`, never
  loaded from a CDN. Plan figures (summary, chips, savings) come from `domain/insights.py`.
- Edit files with the editor tools, not shell redirection.
