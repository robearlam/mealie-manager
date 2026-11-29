# T004 Plan: Recipe library and plan form

Run: RUN-2026-11-30-T004-PLAN. Task base commit: 1ec8b03. Task: `factory/backlog/tasks/T004-recipe-library-and-plan-form.md` (Epic E2, Milestone M1, depends on T003).

## Goal

Read the recipe library from Mealie into the `recipe_cache` table (paged list, detail only for changed recipes), and accept a validated plan request (PRD feature 3). `GET /` renders the plan form, `POST /plans` validates it, refreshes the cache, stores a plan with one `empty` slot per (day, meal), and redirects to `GET /plans/{id}`, which shows the slot grid. No recipe is chosen yet; the planner arrives in T005.

## Acceptance Criteria

1. AT-002: all five tests in `tests/acceptance/test_f03_plan_configuration.py` have their `@pytest.mark.skip` lines removed (nothing else edited) and pass.
2. `GET /` (logged in) has an `input[name=start]` whose value is the clock's tomorrow (`2026-12-01` at the fixed clock), `days` (default 7), `people` (default 2), `meals` checkboxes (dinner checked by default), a `leftovers` radio group (`next_day_lunch`, `same_meal`, `none`; default `none`) and a hidden `seed` input.
3. `GET /?meals=dinner` renders the `next_day_lunch` radio with `disabled`; `GET /?meals=lunch&meals=dinner` renders it enabled. The re-render keeps any other submitted values (`start`, `days`, `people`, `leftovers`). An HTMX request (`HX-Request: true`) gets only the form partial; both paths render the same markup.
4. `POST /plans` with valid input redirects 303 to `/plans/{id}`. The page has exactly one `slot-<YYYY-MM-DD>-<meal>` element per (day, meal), `data-kind="empty"`, rows in date order and meals in breakfast, lunch, dinner order. The stored plan holds start, days, people, meals (canonical order), leftovers, seed, `status=draft`, `created_at` from the clock.
5. Boundaries: `days` 1 and 14 and `people` 1 and 12 are accepted; `days` 0 and 15, `people` 0 and 13, and non-numbers are refused with 422 and `Must be between 1 and 14` / `Must be between 1 and 12` in `data-testid="error-days"` / `error-people`.
6. `meals=[]` (or only unknown values) gives 422 with exactly `Choose at least one meal` in `data-testid="error-meals"`. A bad `start` gives `Enter a valid date` in `error-start`. `leftovers=next_day_lunch` without lunch gives `Next day's lunch needs lunch selected` in `error-leftovers`. A 422 re-render keeps the submitted values. Validation runs before any Mealie call.
7. A blank `seed` is replaced by a 32-bit random draw stored on the plan. An explicit `seed` is stored unchanged.
8. Every `POST /plans` refreshes the recipe cache from Mealie first. The refresh pages through the whole library (more than one page of 100 works), fetches detail only for recipes new or whose `dateUpdated` differs from the cache, and removes cached recipes that no longer exist in Mealie.
9. Ingredient keys: a parsed food name is the key (stripped, lowercased); otherwise the ingredient text with leading quantities, fractions and units removed, lowercased and trimmed; empty keys are dropped.
10. If Mealie is not connected, unreachable or rejects the key, `POST /plans` creates no plan and re-renders the form (200) with the error text in `data-testid="plan-status"`: `Connect Mealie in Settings first` when nothing is saved, otherwise the Mealie error's `user_message`.
11. `GET /plans/{id}` for an unknown id is 404. Both new routes stay guarded (unauthenticated redirect). No new SQL outside `db/repositories.py`.
12. `MealieClient.list_recipes` and `get_recipe` have `FakeMealie` handlers and contract tests.
13. `factory/validate all` passes.

PRD acceptance tests turned on: AT-002 (F03).

## Design

### UI

- `pages/plan_new.html` extends `base.html` and includes `partials/plan_form.html` (`<section id="plan-form">`). The form is `<form method="post" action="/plans" data-testid="plan-form">`, with `hx-get="/"`, `hx-trigger="change"`, `hx-include="this"`, `hx-target="#plan-form"` and `hx-swap="outerHTML"` so a change re-renders the dependent radio. The submit itself is a normal post (the 303 redirect needs a full page).
- Fields, all with `<label for>`: `start` (`type=date`), `days` and `people` (`type=number`, `min`/`max`), `meals` as a `<fieldset>` of three checkboxes, `leftovers` as a `<fieldset>` of three radios, and `seed` (`type=hidden`, empty value).
- Errors: `<span role="alert" data-testid="error-<field>">`. Mealie failure text: `<p role="status" data-testid="plan-status">`.
- `pages/plan.html` extends `base.html` and includes `partials/plan_grid.html`. It is one `<table>` (rows are days, columns are the plan's meals) that CSS stacks into cards below 640 px, so there is one set of markup and no duplicate testids. Each cell is `<td data-testid="slot-<date>-<meal>" data-kind="empty">` showing `No recipe — find more or leave empty`. `data-recipe-id` appears only on `recipe` slots (none yet). A heading shows the date range and `N people`.
- `static/app.css` gets only the plan form and grid rules.

### HTTP routes

| Route | Behaviour |
|---|---|
| `GET /` | Query is optional: `start`, `days`, `people`, `meals` (repeated), `leftovers`. Never 422; bad values fall back to defaults. If the query has neither `meals` nor `start`, defaults apply (dinner checked). Otherwise `meals` is exactly what was sent, so unchecking all boxes stays unchecked. `leftovers=next_day_lunch` without lunch falls back to `none`. HTMX gets the partial. |
| `POST /plans` | Form fields `start`, `days`, `people`, `meals` (repeated), `leftovers`, `seed`. 303 to `/plans/{id}`; 422 full-page re-render on validation error; 200 re-render with `plan-status` on Mealie failure. |
| `GET /plans/{plan_id}` | Plan grid page; 404 if absent. |

### Data model

No schema change and no migration: `plans`, `plan_slots` and `recipe_cache` exist (revision 0001, ADR-004). `leftovers` and `meals` store the enum strings and a JSON list.

### Integration contract (`clients/mealie.py`)

```python
@dataclass(frozen=True, slots=True)
class RecipeSummary: id: str; slug: str; name: str; date_updated: str | None
@dataclass(frozen=True, slots=True)
class RecipePage: items: tuple[RecipeSummary, ...]; page: int; total_pages: int
@dataclass(frozen=True, slots=True)
class IngredientLine: food_name: str | None; text: str
@dataclass(frozen=True, slots=True)
class RecipeDetail:
    id: str; slug: str; name: str; servings: int | None; org_url: str | None
    date_updated: str | None; ingredients: tuple[IngredientLine, ...]

MealieClient.list_recipes(page: int) -> RecipePage   # GET api/recipes?page=&perPage=100&orderBy=dateUpdated
MealieClient.get_recipe(slug: str) -> RecipeDetail   # GET api/recipes/{slug}
```

These dataclasses go in `domain/models.py`. The client maps JSON at the boundary: `id`, `slug`, `name`, `dateUpdated`, `recipeServings` (kept only when an int > 0), `orgURL` (empty becomes `None`), `recipeIngredient[*]` (`food.name`, else `note`, else `display`, else `originalText`). A missing or non-list `items`, a missing `total_pages` or a missing `id`/`slug`/`name` raises `MealieApiError(200, ...)`. A 404 on detail raises `MealieApiError(404)`. Reads reuse the existing `_get_json` (auth, retry, error mapping).

Pure domain (`domain/ingredients.py`):

```python
def ingredient_key(line: IngredientLine) -> str            # "" when nothing is left
def ingredient_keys(lines: Iterable[IngredientLine]) -> frozenset[str]
```

`domain/slots.py` holds `Slot(date, meal)` (frozen dataclass) and `build_slots(start, days, meals) -> tuple[Slot, ...]` (date then canonical meal order).

## Approach

Layering follows ADR-002: web calls one service, the service uses the client, the repositories and the pure domain code.

New and changed files:

- `domain/models.py`: add the dataclasses above, plus `Recipe(id, slug, name, servings, org_url, ingredient_keys: frozenset[str])` (what the planner will read) and `MEAL_ORDER`.
- `domain/ingredients.py` (new): normalisation. Text fallback pipeline: lowercase, drop parenthetical text, strip leading quantity tokens (integers, decimals, `1/2`, `1 1/2`, unicode fractions, ranges like `1-2`), then at most one unit word from a fixed set (tsp, tbsp, teaspoon, tablespoon, cup, oz, ounce, lb, pound, g, gram, kg, ml, l, litre, liter, pinch, dash, clove, can, tin, package, slice, bunch, sprig, stick, plural forms, optional trailing `.`), then a leading `of`. Collapse whitespace. Do not invent other cleaning (adjectives and "chopped" stay).
- `domain/slots.py` (new): `Slot`, `build_slots`.
- `clients/mealie.py`: `list_recipes`, `get_recipe`, `RECIPE_PAGE_SIZE = 100`.
- `db/repositories.py`: `RecipeCacheRepository` (`all()`, `upsert(...)`, `delete_missing(ids)`), `PlanRepository` (`add(plan fields, slots) -> id`, `get(id)`, `slots(id)` ordered by date, meal order, id).
- `services/library.py` (new): `LibraryService(session, client: MealieClient | None)`. `refresh() -> tuple[Recipe, ...]` raises `MealieNotConnectedError` (user_message `Connect Mealie in Settings first`) when the client is `None`. It pages `list_recipes` until `page >= total_pages`, diffs `date_updated` against the cache, fetches changed details through `ThreadPoolExecutor(max_workers=8)` (HTTP only; DB work stays on the calling thread), upserts, deletes missing ids, commits, and returns the cache as `Recipe`s. A `MealieError` propagates and leaves the cache unchanged (commit only at the end).
- `services/planning.py` (new): `PlanService(session, library, clock)` with `create(request: PlanRequest) -> int` (refresh, resolve the seed with `secrets.randbits(32)` when `None`, build slots, store plan and slots, commit) and `get(plan_id) -> PlanView | None` (`PlanView`, `SlotView` frozen dataclasses). `PlanRequest` is a frozen dataclass in `domain/models.py`.
- `services/settings.py`: add `connection() -> MealieConnection | None` (decrypted base URL and key; `None` when nothing is saved or the stored key is unreadable). Add the `MealieConnection` dataclass.
- `web/forms.py`: `PlanForm` (Pydantic v2) with field validators that raise `PydanticCustomError` using message constants; extend `_FIELD_ERRORS` and `field_errors` to cover the new error types. Follow the existing manual-construction pattern: the route takes raw `Form()` strings and builds the model in a `try`, because errors must map to named fields. Validation rules: `days` and `people` accept an int string within range; `meals` keeps only known values, de-duplicates, orders canonically and needs at least one; `start` uses `date.fromisoformat`; `leftovers` must be a `LeftoverMode` value; an `after` model validator checks `next_day_lunch` against lunch; `seed` blank becomes `None`, an int string becomes int, anything else becomes `None`.
- `web/messages.py`: `CHOOSE_AT_LEAST_ONE_MEAL`, `DAYS_RANGE`, `PEOPLE_RANGE`, `INVALID_DATE`, `NEXT_DAY_LUNCH_NEEDS_LUNCH`, `CHOOSE_LEFTOVERS`, `MEALIE_NOT_CONNECTED`, `NO_RECIPE_SLOT`.
- `web/deps.py`: generator dependency `get_mealie_client` (builds `MealieClient` from `MealieSettingsService.connection()` with `app.state.mealie_transport`, closes it afterwards, yields `None` when not connected), `get_plan_service`, `PlanServiceDep`.
- `web/routes/pages.py`: replace the placeholder handlers (rename to `plans.py` is optional; keep the router registered in `main.py`'s `GUARDED_ROUTERS`) with `GET /`, `POST /plans`, `GET /plans/{plan_id}`.
- Templates and CSS as in Design. `tests/acceptance/test_f03_plan_configuration.py`: delete the five skip lines only.

Test fake (`tests/fakes/fake_mealie.py`): list items gain `dateUpdated`, `recipeServings`, `orgURL` (existing envelope keys kept). Add a `GET /api/recipes/{slug}` handler, matched by path pattern as well as exact routes, returning `recipeIngredient` entries (`{"food": {"name": ...} | None, "note": text, "display": text, "originalText": text}`) and 404 for an unknown slug. `add_recipe` gets an optional keyword `foods: dict[str, str] | None` (ingredient text to parsed food name) after `org_url`, so the documented signature still works. Add `update_recipe(recipe, **changes)`, which bumps `date_updated`, and `delete_recipe(recipe)`.

## Slices

1. Domain: `Recipe` and the other models, `domain/ingredients.py`, `domain/slots.py`, with unit tests.
2. Client and fake: `list_recipes`, `get_recipe`, fake list fields, detail handler and helpers, and unit tests for the client and the fake. Add contract tests.
3. Persistence and library service: `RecipeCacheRepository`, `LibraryService.refresh`, `MealieSettingsService.connection`, with integration tests (paging, diff refresh, deletion, not connected).
4. Plan form and plan creation: `PlanForm`, messages, `PlanRepository`, `PlanService`, deps, `GET /`, `POST /plans`, `GET /plans/{id}`, templates and CSS, with form unit tests and route integration tests.
5. Enable AT-002, then run `factory/validate all` and fix style and types.

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | `tests/acceptance/test_f03_plan_configuration.py` with skips removed (default start, 5 dinner slots with dates, 6 slots for two meals, `error-meals` text, disabled radio). |
| 2, 3 | `tests/integration/test_plan_routes.py`: field defaults and the hidden seed; `?meals=` re-render with other values kept; the HTMX request gets the partial and a normal one gets the page with the same `plan-form` markup; `leftovers=next_day_lunch` without lunch falls back to `none` on GET. |
| 4 | Integration: the 303 location, the stored plan row (including canonical meal order, `draft`, `created_at`), slot rows and order, `data-kind="empty"` on every slot, no `data-recipe-id`; 404 on an unknown id. |
| 5, 6 | `tests/unit/test_forms.py` additions (`PlanForm`): days 0, 1, 14, 15, "abc"; people 0, 1, 12, 13; meals empty, unknown, duplicated and unordered; bad dates; leftovers without lunch; seed blank, numeric and junk. Integration: 422 with exact `error-*` text and submitted values kept. A Mealie request counter on `fake_mealie.requests` proves no call on a 422. |
| 7 | Integration: a fixed `seed` is stored unchanged; a blank seed gives an int in `[0, 2**32)` (monkeypatch `secrets.randbits` in `services.planning`). |
| 8 | `tests/integration/test_library_service.py`: 205 recipes (3 pages) all cached; a second refresh issues no detail GETs (checked on `fake_mealie.requests`); after `update_recipe` only that slug is fetched; after `delete_recipe` the cache row is gone. A POST to `/plans` populates `recipe_cache`. |
| 9 | `tests/unit/test_ingredients.py`: food-name key, e.g. `Red Onion` gives `red onion`; text cases `2 cups flour`, `1 1/2 tbsp. olive oil`, `½ tsp salt`, `3 cloves garlic (minced)`, `1-2 lb chicken`, `2 cups of flour`, `salt`; empty and whitespace-only lines are dropped; the set de-duplicates. |
| 10 | Integration: with no connection saved (`authed_client`) POST returns 200 with `Connect Mealie in Settings first`; a wrong key in `fake_mealie` gives the 401 message; an unreachable host gives `Could not reach Mealie at ...`. No plan row is created in any case. |
| 11 | Add `/plans` POST to the unauthenticated-redirect parametrisation in `tests/integration/test_auth_routes.py`; update its `/plans/1` check, which still passes with 404 for a logged-in user. |
| 12 | `tests/unit/test_mealie_client.py` (mapping, servings 0 becoming `None`, empty `orgURL`, malformed bodies, 404) and `tests/unit/test_fake_mealie.py` (detail handler, pagination fields, helpers). `tests/contract/test_mealie_recipes.py`: create recipes through `mealie_http` (`POST /api/recipes` then `PATCH` with `recipeIngredient` and `recipeServings`), then assert `list_recipes` pages and `get_recipe` mapping against pinned Mealie. These skip without `MEALIE_TEST_URL`. |
| 13 | `factory/validate all`. |

## Risks

- Real Mealie list items may omit or rename `dateUpdated`, `recipeServings` or `orgURL`, or detail ingredients may differ from the fake. The contract tests are the only proof, and the fake is fixed in the same change if they disagree. A missing `dateUpdated` is treated as "changed" so the recipe is always re-fetched.
- First generation on a large library depends on Mealie's detail speed (ADR-004). Bounded by 8 workers and 10 s timeouts. The cache refresh failing midway keeps the old cache because nothing is committed until the end.
- Detail fetches in threads share one `httpx.Client`, which is thread-safe. The SQLAlchemy session is never touched from worker threads.
- HTMX re-render by `GET /` with a rule based on the query (`start` or `meals` present) is subtle. It is covered by the integration test with all meals unchecked.
- Unit-word stripping can over-strip (for example `can` in "cane sugar" is safe only because the match is whole-word). Tests cover whole-word behaviour.
- Existing test `test_fake_mealie.py::test_recipe_listing_returns_pagination_envelope` must keep passing, so the envelope keys stay.

## Decisions

- Mealie failure during `POST /plans` responds 200 and re-renders the form with `plan-status`, matching T003's rule that a failed connection is a result and not a malformed request. No plan is created.
- Messages the PRD does not give: `Must be between 1 and 14`, `Must be between 1 and 12`, `Enter a valid date`, `Next day's lunch needs lunch selected`, `Choose where leftovers go`, `Connect Mealie in Settings first`. The first two follow the PRD's `Must be between 0 and 365` style.
- A past start date is allowed: the PRD only sets a default, and planning backwards is harmless.
- `GET /` never returns 422 and falls back to defaults on bad query values, because it is a re-render for HTMX and not a submission.
- Unchecking every meal on a re-render stays unchecked: defaults apply only when the query has neither `meals` nor `start`.
- A stored key that cannot be decrypted counts as "not connected" for plan creation; the settings page already shows the unreadable-key message.
- The plan form posts normally and is not HTMX-enhanced for submit, since success is a redirect to another page. Only the dependent-radio re-render uses HTMX.
- One `<table>` styled as stacked cards on mobile replaces separate desktop and mobile markup, to avoid duplicate `data-testid`s.
- `list_recipes` returns summaries and `get_recipe` returns full detail with raw `IngredientLine`s; key normalisation runs in `domain/ingredients.py` inside the library service, so the client stays JSON-only and the domain stays pure.
- Ingredient text fallback order is `note`, then `display`, then `originalText`: Mealie puts unparsed text in `note`, and `display` includes quantities that are stripped anyway. A leading "of" after a unit is also removed, and parenthetical text is dropped.
- `Slot` and `build_slots` live in `domain/slots.py`, because `planner.py` belongs to T005.
- `LibraryService.refresh` returns the cache as `Recipe` objects, which T005 will read, and the service tests use it too.
- `FakeMealie.add_recipe` gains an optional `foods` keyword to exercise parsed food names without changing the documented signature.
- The seed is drawn in `PlanService.create` (`secrets.randbits(32)`) as ADR-006 says, and an explicit seed in the form is stored as given.
