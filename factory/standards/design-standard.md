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
- **Styling (ADR-009):** the binding design is `factory/design/` (`design.md`, `tokens.css`,
  `screens/`). No CSS framework. `base.html` links `/static/tokens.css` (an identical copy of
  `factory/design/tokens.css`), `/static/fonts.css` (self-hosted `@font-face`; fonts in
  `static/fonts/*.woff2`, never a Google or CDN URL) and `/static/app.css`. `app.css` holds the
  reset, typography, components and layout, and uses only token variables, never fixed colours,
  sizes or radii. Dark mode comes from the tokens. Colour carries meaning: `--basil` brand and
  action, `--saffron` shared ingredients only, `--beet` leftovers only, `--danger` errors.
  Semantic HTML first, with classes for components (`btn`, `field`, `chip`, `slot`, `summary`).
  Style every element that can appear, including `<small>`, `role="status"` and HTMX-swapped
  partials. Every interactive element gets a 2px `--basil` focus outline (2px offset). Touch
  targets are at least 44px on phones. Page chrome is `body > header > nav` and `body > main`.
- **Plan displays (ADR-010):** summary figures, shared chips and suggestion savings come from
  `domain/insights.py`, never from template logic. Servings line: `serves S · cooking for P`, or
  `cooking for P` when Mealie has no servings; `slot-note` keeps its own text.
- Forms post normally and are enhanced with HTMX (`hx-post`, `hx-target="#<section-id>"`,
  `hx-swap="outerHTML"`). Each settings section is its own form and partial so it saves alone.
- Dependent controls are rendered disabled server-side and re-rendered on change via
  `hx-trigger="change"`: "Next day's lunch" is `disabled` unless lunch is checked.
- Messages use the PRD's exact text. Status messages go in an element with
  `role="status"` and `data-testid="<section>-status"`; field errors in
  `data-testid="error-<field>"`.
- Secrets render masked (`••••abcd`); key inputs are `type="password"` and empty on render.

**`data-testid` vocabulary** (tests depend on these; add, don't rename):
`mealie-status`, `provider-<name>-status` (reads "Key accepted — choose a model" after a good check; `active-provider`
is removed),
`ai-disabled-notice`,
`error-<field>`, `slot-<YYYY-MM-DD>-<meal>` (with `data-kind="recipe|leftover|empty"` and
`data-recipe-id`), `slot-note` (e.g. "serves 2, cooking for 4"), `suggestion-<id>` (with
`data-status`, `data-placement`), `suggestion-title`, `suggestion-site`,
`suggestion-ingredients`, `save-result-<YYYY-MM-DD>-<meal>`, `site-rule-<domain>` (with
`data-rule`), `login-error`, `app-version` (the footer in `base.html`: "Mealie Manager <version>").
Plan editing and saving (added by a human after M1; already used by T008 and T009):
`swap-<YYYY-MM-DD>-<meal>`, `clear-<YYYY-MM-DD>-<meal>`, `slot-options` (the swap candidate
list), `option-<recipe-id>` (one candidate), `regenerate`, `edit-status`, `save-status`,
`save-warning`.
Restyle (increment 2): `summary-to-buy`, `summary-shared`, `summary-leftovers`,
`shared-<ingredient>` (normalised ingredient name, `×N` in the text), `suggestion-saving`
(`+N ingredient(s) to buy`, `−N ingredient(s) to buy` with U+2212, or
`no change to the shopping list`). Existing ids `suggestion-url`, `suggestion-servings`,
`suggestion-state`, `plan-heading` and `suggestions` stay.
Fixes (increment 3, ADR-013): `mealie-card`, `mealie-url`, `mealie-key-mask`, `mealie-remove`,
`mealie-remove-prompt`, `mealie-remove-confirm`, `mealie-remove-cancel`, `provider-picker`,
`provider-card`, `provider-name`, `provider-key-mask`, `provider-model`, `provider-remove`,
`provider-remove-prompt`, `provider-remove-confirm`, `provider-remove-cancel`, `classify-notice`.
`shared-<ingredient>` carries the canonical name when a provider is linked.
Model picker (increment 4, ADR-014): `provider-model-select` (the `model` select; the option for the
recommended model reads "<id> (recommended)"), `provider-save`, `provider-check`,
`provider-change-model`, `provider-choose-model`, `provider-model-save`, `provider-model-cancel`,
`error-model`, `model-notice`. `provider-model` reads "Model: <model>" or "Model: none chosen".
Plan runs (increment 5, ADR-015): `run-overlay`, `run-step-<read|sort|build|search|check>` (with
`data-state="waiting|running|done|skipped|warning|failed"`), `run-step-message`, `run-found`
("<n> of <target> found"), `run-back`, `plans-link`, `plan-list`, `plan-list-item-<id>`.
Review fixes (increment 6, ADR-018): `suggestion-readback` (inside a suggestion card).
Web recipe feedback (increment 7, ADR-022): `block-site-<id>`, `allow-site-<id>` (the checkboxes in
the Deny and Approve forms).

Preferences and descriptions (increment 14, ADR-029 to ADR-032): `plan-preferences` (beside the
plan heading), `level-calorie`, `level-protein`, `level-cost` (chips inside a slot element or a
suggestion card), `summary-lower-calorie`, `summary-higher-protein`, `summary-lower-cost` (each
element's text is the whole sentence, "N of M meals low calorie"), `cost-hint`,
`plan-description`, `describe-fill`, `describe-hint`, `describe-status`, `counted-meals`. Plan form
fields: `preferences` (repeated: `lower_calorie`, `higher_protein`, `lower_cost`),
`reuse_existing` (`on`), `description`. Level chips are neutral (neither saffron nor beet) and say
the level in words.

- **Progress overlay (ADR-015):** a fixed full-page layer with `role="dialog"` and
  `aria-modal="true"`; no close control while running. Each step shows its state in text as well as
  colour and icon. Spinner and ticks are CSS only, using tokens.
- **Provider forms:** status line and Model dropdown first, then one button row: **Check key** then
  **Save** (Add form); **Save** then **Cancel** (Change model).

## HTTP routes

All HTML. POST for every state change; responses 303 (full page) or 200 partial (HTMX).
Validation failure → 422 re-render. Guarded by `require_login` unless marked public.

| Method + path | Purpose |
|---|---|
| `GET/POST /setup` (public) | first-run admin password |
| `GET/POST /login` (public), `POST /logout` | session |
| `GET /healthz` (public) | `{"status":"ok"}` for Docker healthcheck |
| `GET /` | plan form |
| `POST /plans` | create + generate (fields: `start`, `days`, `people`, `meals`, `leftovers`, optional `seed`); with `HX-Request`, start a run and return the overlay (also for regenerate) |
| `POST /plans/describe` | fill the plan form from `description`; plans and stores nothing (ADR-031) |
| `GET /plans` | plan list |
| `GET /runs/{run_id}`, `/runs/{run_id}/dismiss` | run progress (polled) / clear a failed overlay; `run_id` is an opaque token |
| `GET /plans/{plan_id}` | plan review page |
| `POST /plans/{plan_id}/regenerate` | new seed, plan again preferring recipes not in this plan (ADR-012) |
| `POST /plans/{plan_id}/slots/{slot_id}/swap` (`recipe_id`), `/clear` | edit |
| `GET /plans/{plan_id}/slots/{slot_id}/options` | swap candidates allowed by variety |
| `POST /plans/{plan_id}/suggestions/find` | run discovery again |
| `POST /suggestions/{id}/approve` (optional `allow_site`), `/deny` (optional `block_site`) | review queue |
| `POST /plans/{plan_id}/save` | write to Mealie, show per-slot results |
| `GET /settings` | all settings sections |
| `POST /settings/mealie`, `/settings/mealie/test` | test-and-save / test only (the test route with no body tests the saved connection; the HTMX response is the status wrapper only) |
| `GET /settings/mealie`, `GET /settings/mealie/remove`, `POST /settings/mealie/delete` | card, remove prompt (Cancel returns the card), confirmed delete |
| `POST /settings/providers/{provider}`, `/test`, `/delete` | link (one provider only; checks the key, optional `model`), Check key (returns the model dropdown), confirmed unlink |
| `GET/POST /settings/providers/{provider}/model` | Change model: fetch the key's list and show the dropdown / save the choice (ADR-014) |
| `GET /settings/providers`, `GET /settings/providers/{provider}/remove` | AI section (also Cancel), remove prompt |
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
  (`suggestion_service`), including that import's ingredient parsing: new foods and units, and the
  recipe's ingredients and settings (`ingredient_parsing`, ADR-021). Anything else writing to Mealie
  is a design change needing an ADR.
- **LLM:** only through `RecipeUrlFinder` (URLs), `RecipeClassifier` (labels) and
  `PlanDescriber` (form settings, never stored), ADR-007, ADR-011 and ADR-031. The library's dish names reach a search through `avoid_dishes`, never through a new
  `find_recipe_urls` argument (ADR-023). Outputs are parsed strictly; only URLs, meal fits, canonical names, perishable flags,
  dish names, recipe levels and the chosen model are ever stored. The model is chosen by the user from the key's own list; the
  recommendation per family lives in `domain/modelchoice.py` (ADR-014). Adding a provider = adapter
  file (all three ports and `list_models`) + registry entry + family rules in `modelchoice` + respx test
  + smoke test. Classification failure never blocks planning.
- **Data additions** (ADR-011): `recipe_classifications`, `ingredient_classifications`,
  `recipe_cache.tags`, `plans.classification_failed`, `llm_providers.chosen_model`; ADR-014 adds
  `app_settings.tags_reread_done`; ADR-018 adds `suggestions.imported_slug`,
  `suggestions.readback_error` and `plans.listed_recipe_ids`; ADR-020 adds the `recipe_dish_names`
  table; ADR-029, ADR-030 and ADR-032 add `recipe_cache.calorie_level`/`protein_level`,
  `recipe_ai_levels`, `app_settings.nutrition_reread_done`, `plans.preferences`,
  `plans.reuse_existing`, `plans.counted_meals` and `suggestions.levels`.
- Timeouts: Mealie 10 s (scrape, parser and ingredient writes 30 s), LLM 60 s. One retry for idempotent Mealie GETs only.
