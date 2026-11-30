---
name: design-standard
description: Design kinds in Mealie Manager (server-rendered HTMX UI, HTTP routes, SQLite data model, Mealie/LLM integration contracts) and their conventions; use when designing or changing pages, routes, tables or external calls.
---

# Design standard — Mealie Manager

This project has four design kinds: **UI** (Jinja2 + HTMX pages), **HTTP route surface**
(HTML form routes, no public JSON API), **data model** (SQLite via SQLAlchemy/Alembic) and
**integration contracts** (Mealie v2 API, LLM adapters). There is no CLI surface beyond the
container's `uvicorn` command.

## UI

- Pages: `setup`, `login`, `plan_new` (the plan form, home `/`), `plan` (review/edit a
  plan, with the suggestion review queue as a section), `settings` (Mealie, AI providers,
  planning, sites, denied URLs). Every page extends `base.html` (nav: Plan, Settings, Log out).
- Mobile first: one column below 640 px, semantic HTML (`<form>`, `<fieldset>`, `<label for>`,
  `<table>` for the plan grid on desktop, stacked cards on mobile).
- **Styling:** Pico.css classless v2.0.6 (ADR-001), linked in `base.html` before `app.css`.
  Write plain semantic HTML and let Pico style it; don't add Pico classes. Page chrome is
  `body > header > nav` (brand on the left, links on the right) and `body > main`. Group a
  settings section in `<section>` with an `<h2>`; use `<article>` for a card such as a suggestion.
  Buttons are full width by default. Use `class="secondary"` only on the nav's Log out button,
  which `app.css` restyles as a link. In `app.css`, use Pico's `--pico-*` variables for colours,
  never fixed hex values, so light and dark mode both work; app colours are
  `--pico-del-color` (errors and failures), `--pico-ins-color` (saved), and the `--pico-mark-*`
  variables (warnings).
- Forms post normally and are enhanced with HTMX (`hx-post`, `hx-target="#<section-id>"`,
  `hx-swap="outerHTML"`). Each settings section is its own form and partial so it saves alone.
- Dependent controls are rendered disabled server-side and re-rendered on change via
  `hx-trigger="change"`: "Next day's lunch" is `disabled` unless lunch is checked.
- Messages use the PRD's exact text. Status messages go in an element with
  `role="status"` and `data-testid="<section>-status"`; field errors in
  `data-testid="error-<field>"`.
- Secrets render masked (`••••abcd`); key inputs are `type="password"` and empty on render.

**`data-testid` vocabulary** (tests depend on these; add, don't rename):
`mealie-status`, `provider-<name>-status`, `active-provider`, `ai-disabled-notice`,
`error-<field>`, `slot-<YYYY-MM-DD>-<meal>` (with `data-kind="recipe|leftover|empty"` and
`data-recipe-id`), `slot-note` (e.g. "serves 2, cooking for 4"), `suggestion-<id>` (with
`data-status`, `data-placement`), `suggestion-title`, `suggestion-site`,
`suggestion-ingredients`, `save-result-<YYYY-MM-DD>-<meal>`, `site-rule-<domain>` (with
`data-rule`), `login-error`.
Plan editing and saving (added by a human after M1; already used by T008 and T009):
`swap-<YYYY-MM-DD>-<meal>`, `clear-<YYYY-MM-DD>-<meal>`, `slot-options` (the swap candidate
list), `option-<recipe-id>` (one candidate), `regenerate`, `edit-status`, `save-status`,
`save-warning`.

## HTTP routes

All HTML. POST for every state change; responses 303 (full page) or 200 partial (HTMX).
Validation failure → 422 re-render. Guarded by `require_login` unless marked public.

| Method + path | Purpose |
|---|---|
| `GET/POST /setup` (public) | first-run admin password |
| `GET/POST /login` (public), `POST /logout` | session |
| `GET /healthz` (public) | `{"status":"ok"}` for Docker healthcheck |
| `GET /` | plan form |
| `POST /plans` | create + generate (fields: `start`, `days`, `people`, `meals`, `leftovers`, optional `seed`) |
| `GET /plans/{plan_id}` | plan review page |
| `POST /plans/{plan_id}/regenerate` | new seed, regenerate |
| `POST /plans/{plan_id}/slots/{slot_id}/swap` (`recipe_id`), `/clear` | edit |
| `GET /plans/{plan_id}/slots/{slot_id}/options` | swap candidates allowed by variety |
| `POST /plans/{plan_id}/suggestions/find` | run discovery again |
| `POST /suggestions/{id}/approve`, `/deny` | review queue |
| `POST /plans/{plan_id}/save` | write to Mealie, show per-slot results |
| `GET /settings` | all settings sections |
| `POST /settings/mealie`, `/settings/mealie/test` | test-and-save / test only |
| `POST /settings/providers/{provider}`, `/test`, `/delete`; `POST /settings/providers/active` | AI providers |
| `POST /settings/planning` | `no_repeat_days`, `suggestion_count`, `staples` (one per line) |
| `POST /settings/sites` (`domain`, `rule`), `POST /settings/sites/{domain}/delete` | site lists |
| `POST /settings/denied-urls/clear` | clear denied URLs |

Path params are ints or lower-case slugs. Form field names are `snake_case` and match the
domain vocabulary (coding standard). Saving Mealie settings always tests first and persists
only on success (feature 1).

## Data model

- Schema is defined in ADR-004; change it only through a new Alembic revision.
- Table names plural `snake_case`; PK `id` integer unless a natural key is the identity
  (`provider`, `domain`, `url`, `mealie_id`). FKs `<table_singular>_id` with `ON DELETE CASCADE`
  from `plan_slots`/`suggestions` to `plans`.
- Enumerations stored as their `StrEnum` string value. Lists stored as JSON arrays. Mealie
  ids stored as the string UUIDs Mealie returns.
- Encrypted columns end in `_enc`; hashes end in `_hash`. Nothing else secret is stored.
- Normalised values (domains, URLs, ingredient keys) are normalised by `domain/` functions
  before they are stored or compared — never compare raw strings.

## Integration contracts

- **Mealie:** only through `MealieClient` (ADR-005). Each new endpoint: add the method, its
  domain return type, a `FakeMealie` handler and a contract test. Use Mealie's camelCase only
  inside `clients/mealie.py`.
- **Mealie writes** happen only in: save (`save_service`), approve / allow-list import
  (`suggestion_service`). Anything else writing to Mealie is a design change needing an ADR.
- **LLM:** only through `RecipeUrlFinder` (ADR-007). Inputs: ingredient keys, count, excluded
  domains. Output: URLs only. Adding a provider = adapter file + registry entry + default model
  constant + respx test + smoke test.
- Timeouts: Mealie 10 s (scrape 30 s), LLM 60 s. One retry for idempotent Mealie GETs only.
