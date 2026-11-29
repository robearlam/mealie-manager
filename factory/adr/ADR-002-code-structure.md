# ADR-002: Code structure and layers

## Status

Accepted (RUN-2026-11-29-PROJECT-ARCH)

## Context

The app has pure logic (planning, leftovers, variety, ingredient matching, domain matching),
two kinds of external systems (Mealie, three LLM providers), local state (SQLite) and a
server-rendered UI. The planner must be testable without I/O and the external systems must be
replaceable by fakes in every test level.

## Decision

Src layout, one package `mealie_manager`, four layers. Imports only point downward.

```
src/mealie_manager/
  main.py            create_app(settings=None, overrides) -> FastAPI; wires everything
  config.py          Settings (pydantic-settings), default LLM model constants
  clock.py           Clock protocol + SystemClock (today(), now()); tests inject FixedClock
  domain/            PURE: no I/O, no FastAPI, no SQLAlchemy, no httpx
    models.py        frozen dataclasses: Recipe, Ingredient, PlanRequest, Slot, Plan, ...
    ingredients.py   normalise ingredient keys, staple filtering
    variety.py       no-repeat window rule
    planner.py       slot filling + distinct-ingredient optimiser + leftovers (ADR-006)
    domains.py       URL normalisation, domain/subdomain matching
    suggestions.py   placement of a validated web recipe (fill / swap / none)
  clients/           adapters to external systems; return domain models, raise typed errors
    mealie.py        MealieClient (httpx.Client) + MealieError hierarchy (ADR-005)
    llm/base.py      RecipeUrlFinder protocol + LlmError hierarchy (ADR-007)
    llm/anthropic.py, llm/openai.py, llm/gemini.py
  db/                SQLAlchemy 2.0 ORM + Alembic (ADR-004)
    base.py, models.py, session.py, repositories.py
    migrations/      Alembic env.py + versions/
  security.py        Fernet encryption, argon2 hashing, key derivation (ADR-004, ADR-008)
  services/          use cases; orchestrate domain + clients + repositories
    settings_service.py, auth_service.py, library_service.py (recipe cache),
    planning_service.py, suggestion_service.py, save_service.py
  web/               FastAPI routers, form models, templates, static
    deps.py          dependency providers (db session, clients, clock, current session)
    forms.py         Pydantic form models with the PRD's exact validation messages
    routes/          auth.py, settings.py, plans.py, review.py, health.py
    templates/       base.html, pages/*.html, partials/*.html
    static/          htmx.min.js, app.css
```

Rules:
- `domain/` imports only the standard library and itself.
- `clients/` imports `domain/` (and httpx/SDKs). `db/` imports `domain/` for mapping only.
- `services/` imports `domain/`, `clients/`, `db/`, `security.py`. Services take their
  collaborators as constructor arguments (no globals) so tests pass fakes.
- `web/` imports `services/` and `domain/` models for rendering. Route functions contain no
  business logic: parse form, call one service method, render a template.
- External clients are built by factories in `web/deps.py`; tests replace them with
  `app.dependency_overrides` (in-process) or `create_app(overrides=...)` (live server).

## Consequences

- The planner and all PRD examples for features 3, 4, 5 and 12 can be unit-tested directly.
- Adding a fourth LLM provider is one new file in `clients/llm/` plus a registry entry.
- Slightly more files than a flat app; the boundary rules keep later agents from mixing
  HTTP, SQL and planning code.

## Alternatives Considered

- **Flat module (routes + logic together):** quickest start, but planner logic leaks into
  handlers and becomes hard to test.
- **Hexagonal with explicit ports for everything:** more ceremony than one-user app needs;
  only the two external systems get protocols.
- **Separate JSON API + HTML front end:** doubles the surface; HTMX partials cover the UI and
  tests drive the HTML routes.
