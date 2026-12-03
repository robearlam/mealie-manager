# ADR-005: Mealie integration

## Status

Accepted (RUN-2026-11-29-PROJECT-ARCH); amended by ADR-011 (RUN-2026-12-01-PROJECT-ARCHREV): the client and `FakeMealie` carry recipe tags and categories. Amended by ADR-017 (RUN-2026-12-02-PROJECT-ARCHREV): test-scrape ingredient lines may be plain strings. Amended by ADR-018 (which recipes a save adds to the list) and ADR-019 (preview servings, ingredient text) (RUN-2026-12-03-PROJECT-ARCHREV). Amended by ADR-021 (ingredient parser, foods, units and recipe update) (RUN-2026-12-03-PROJECT-ARCHREV).

## Context

Mealie v2.x is the system of record for recipes, meal plans and shopping lists, and its
scraper is the only way web recipes enter the app (feature 9). Only v2 and later is supported.
The exact API surface can drift between v2 minors (intake risk), and CI runs a pinned image.

## Decision

**Client.** `clients/mealie.py` defines `MealieClient(base_url, api_key, transport=None)`
wrapping one `httpx.Client` with `Authorization: Bearer <api_key>`, timeout 10 s
(scrape calls 30 s), and one retry on connect errors and 502/503/504 for idempotent GETs only.
Methods return domain models (`domain/models.py`), never raw JSON:

| Method | Mealie v2 endpoint (confirm against pinned OpenAPI) |
|---|---|
| `about()` → version | `GET /api/app/about` (public in real Mealie: it answers without a valid token, so `recipe_count()` is the call that detects a bad key) |
| `recipe_count()` | `GET /api/recipes?perPage=1` (`total`) |
| `list_recipes(page)` | `GET /api/recipes?page=&perPage=100&orderBy=dateUpdated` |
| `get_recipe(slug)` | `GET /api/recipes/{slug}` |
| `mealplans(start, end)` | `GET /api/households/mealplans?start_date=&end_date=&orderBy=date&orderDirection=asc` (Mealie's default order is not by date; the client also sorts by date) |
| `create_mealplan_entry(...)` | `POST /api/households/mealplans` (`date`, `entryType`, `recipeId` or `title`) |
| `delete_mealplan_entry(entry_id)` | `DELETE /api/households/mealplans/{id}` (404 counts as already gone; never retried; confirmed by the contract test against v2.8.0) |
| `create_shopping_list(name)` | `POST /api/households/shopping/lists` |
| `add_recipe_to_list(list_id, recipe_id)` | `POST /api/households/shopping/lists/{id}/recipe/{recipe_id}` (Mealie merges duplicates; per-recipe path confirmed against v2.8.0) |
| `test_scrape(url)` → preview | `POST /api/recipes/test-scrape-url` |
| `create_from_url(url)` → slug | `POST /api/recipes/create/url` |

**Errors.** `MealieError` base; `MealieAuthError` (401/403) → "Mealie rejected the API key
(401)"; `MealieUnreachableError` (connect error, DNS, timeout) → "Could not reach Mealie at
<url>"; `MealieVersionError` (major < 2) → "Mealie v2 or later is required (found <v>)";
`MealieApiError(status, detail)` for everything else. Services catch these; the web layer
maps them to messages.

**Validation vs import** (intake): validation and preview both use `test_scrape` (writes
nothing). `create_from_url` is called only on approve or for allow-listed domains. A
test-scrape result with no title or no ingredients counts as "not a recipe". This satisfies
"the app fetches each page": Mealie does the fetching on the app's behalf; the app makes no
direct web requests.

**Ingredients.** For each recipe ingredient: if `food.name` is set, the key is
`food.name.strip().lower()`; otherwise `note`/`display` text with leading quantities, fractions
and units (a fixed unit word list in `domain/ingredients.py`) removed, lower-cased and trimmed.
Empty keys are discarded. Servings = `recipeServings` rounded down to a whole number if ≥ 1, else `None` (intake). Real Mealie v2.8.0 sends it as a float (`3.0`).

**Version pin.** One pinned image tag, `ghcr.io/mealie-recipes/mealie:<v2.x.y>`, chosen at
Skeleton as the latest stable v2 release and written in exactly two places that must match:
`docker-compose.yml` and the CI workflow service. The pinned image's `/openapi.json` is the
reference for paths and payloads.

**Fake.** `tests/fakes/fake_mealie.py` implements every endpoint above in memory, including
pagination, 401 for a wrong key, and scrape results keyed by URL (`fake.pages[url] = ...`).

**Save** (feature 10). `save_service` writes slot by slot in date then meal order: one
mealplan entry per slot (`entryType` = meal; leftover slots → `entryType` = meal with
`title` "Leftovers: <recipe name>" and no `recipeId`), then creates the list
"Mealie Manager <start>–<end>" (en dash, ISO dates) and adds each cooked recipe once. Each
write's outcome is stored on `plan_slots.save_status`; failures don't stop later writes; no
rollback.

**Re-save** (T024). Saving is idempotent. Entries the app writes are tracked by Mealie id
(`plan_slots.mealie_entry_id`); the list's id is stored on the plan (`plans.mealie_list_id`).
A second save writes only slots that failed or were edited, and creates no second list: it
adds to the stored list only recipes that are not already on it. When a slot is edited,
cleared or regenerated, its old entry id moves to `plans.stale_entry_ids` and the next save
deletes it through Mealie's API before writing the replacement. A delete that fails (other
than 404) leaves the old entry in Mealie, skips the replacement write, and the slot's result
says so; the next save retries the delete. This replaces the earlier "a second save creates
a second list" default (intake question 7). A recipe swapped out of a slot stays on the
shopping list, which is additive.

## Consequences

- Endpoint paths are isolated in one file; a Mealie API change is one edit plus fake update.
- Contract tests (ADR-003) are the only proof the fake matches Mealie.
- Mealie in CI must reach the fixture page server for scrape contract tests; if the pinned
  Mealie blocks private addresses, those tests fall back to asserting the error path and the
  scrape happy path is covered only by the fake (to be recorded at Skeleton if it happens).
- This happened (T015): Mealie v2.8.0 blocks private and local addresses and answers 500 to
  `test-scrape-url` and `create/url` for the fixture server. The scrape contract tests assert
  that refusal (`MealieApiError`, status 500, nothing created). `FakeMealie.mark_local(host)`
  reproduces it, and the scrape happy path is proven only against the fake.

## Alternatives Considered

- **Generated client from Mealie's OpenAPI:** large, churns on each Mealie release, and leaks
  Mealie's JSON shapes into the app.
- **App scrapes pages itself (e.g. `recipe-scrapers`):** duplicates Mealie's scraper, makes
  outbound requests the PRD wants delegated, and could disagree with what Mealie imports.
- **Validate with `create_from_url` then delete on deny:** writes to Mealie before approval,
  contradicting feature 7 ("nothing written to Mealie" while queued).
- **Transactional save with rollback:** PRD explicitly assumes no rollback.
