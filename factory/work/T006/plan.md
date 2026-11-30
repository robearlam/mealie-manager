# T006 Plan: Variety rule and planning settings

Run: RUN-2026-11-30-T006-PLAN. Task base commit: de5a5de. Task: `factory/backlog/tasks/T006-variety-rule-and-planning-settings.md` (Epic E3, Milestone M1, depends on T005).

## Goal

Make the planner obey the hard no-repeat window (PRD feature 12, ADR-006 as amended): a recipe may be cooked on day `x` only if `x - last_cook >= N`, where the last cook comes from Mealie's meal-plan history or from earlier in the same plan. Add the planning settings form (`no_repeat_days`, `suggestion_count`, `staples`) on the settings page. Slots that no recipe may fill stay `empty`; the app never repeats a recipe to fill a slot. Leftovers (T007), web suggestions (M2) and swaps (T008) are out of scope.

## Acceptance Criteria

1. AT-008: the nine `@pytest.mark.skip` lines in `tests/acceptance/test_f12_variety.py` are deleted (nothing else edited) and all tests pass.
2. `MealieClient.mealplans(start, end)` reads `GET /api/households/mealplans?start_date=&end_date=` (inclusive dates, all pages) and returns domain `MealplanEntry` values. `FakeMealie` handles the endpoint and a contract test covers it.
3. History comes only from Mealie. Only entries with a `recipeId` count; note entries (including `Leftovers: <name>`) never block. Entries dated `start-N+1 .. start-1` are considered. With `N = 0` (and `N = 1`, where the window is empty) no mealplan request is made.
4. Boundary (N=14, start 2026-12-15): a recipe cooked 2026-12-01 (14 days before) is allowed on day 1; cooked 2026-12-02 is blocked on day 1 and allowed on day 2.
5. In-plan spacing: with `N > 0` a recipe cooked on day `d` may be cooked again only on day `d + N` or later (same day, other meal, is blocked); with `N = 0` a recipe is cooked at most once per plan.
6. A slot with no allowed recipe is `empty` with the text `No recipe — find more or leave empty`. The planner still minimises (empty slots, distinct ingredient keys) over allowed assignments.
7. `plan_meals` without the new arguments behaves exactly as in T005 (same results for the same seed); the T005 unit and acceptance tests pass unchanged.
8. `POST /settings/planning` accepts `no_repeat_days` (whole number 0-365, default 14), `suggestion_count` (0-10, default 3) and `staples` (one per line), stores them in `app_settings`, and answers 200 with `planning-status` text `Planning settings saved`. `no_repeat_days` outside 0-365 (for example 366 or 400) or not a whole number gives 422 with `Must be between 0 and 365` in `data-testid="error-no_repeat_days"`; `suggestion_count` outside 0-10 gives 422 with `Must be between 0 and 10` in `error-suggestion_count`. Nothing is stored on a 422.
9. The settings page shows a planning section with the stored values, and staples are editable there (one per line, stored normalised and de-duplicated). `PlanService.create` reads the stored `no_repeat_days` and staples.
10. `domain/variety.py` and `domain/planner.py` stay pure (standard library only, no clock, no I/O). The route is guarded by the login redirect like the other settings routes.
11. `factory/validate all` passes.

PRD acceptance tests turned on: AT-008 (F12).

## Design

### UI

The settings page gets a second section after the Mealie one, in its own partial `partials/planning_settings.html` (`<section id="planning-settings">`), a form that posts alone (`hx-post="/settings/planning"`, `hx-target="#planning-settings"`, `hx-swap="outerHTML"`):

- `<label for="planning-no-repeat-days">No repeat within (days)</label>` with `<input type="number" name="no_repeat_days" min="0" max="365">`, helper text "Weeks are entered as multiples of 7"; error span `data-testid="error-no_repeat_days"` (`role="alert"`).
- `suggestion_count` number input (min 0, max 10), label "Web suggestions per plan"; error span `error-suggestion_count`.
- `staples` `<textarea name="staples">` with one staple per line, label "Staples (ignored when counting ingredients)".
- Save button; `<p role="status" data-testid="planning-status">` holding `Planning settings saved` after a save and empty on first view.

On a 422 the submitted values are shown again with the error messages. Slots and the plan grid are unchanged: empty slots already render the NO_RECIPE text.

### HTTP routes

| Method + path | Fields | Success | Failure |
|---|---|---|---|
| `POST /settings/planning` (login required) | `no_repeat_days`, `suggestion_count`, `staples` | 200, full page, or the `planning_settings` partial when `HX-Request: true` | 422, same template, `error-<field>` messages, nothing stored |

`GET /settings` renders both sections. `POST /plans` is unchanged; a Mealie failure while reading the history is a `MealieError` and already re-renders the form with `plan-status` (200).

### Data model

No schema change and no migration: `app_settings.no_repeat_days` (default 14), `suggestion_count` (default 3) and `staples` (JSON list) exist in revision 0001. Nothing is stored for the history (it is read on every generation and never cached).

### Integration contracts

New Mealie read in `clients/mealie.py`, per ADR-005:

```python
def mealplans(self, start: date, end: date) -> tuple[MealplanEntry, ...]:
    """Meal-plan entries dated start..end inclusive (GET /api/households/mealplans)."""
```

Request: `start_date=<ISO>&end_date=<ISO>&page=<n>&perPage=100`, paged by `total_pages` like `list_recipes`. Mapping of each item: `date` (ISO string, required), `entryType` (string, default `""`), `title` (optional string), `recipeId` (optional string, empty or null becomes `None`). A malformed item or page raises `MealieApiError(200, ...)`. Reuses `_get_json` (one retry on idempotent GET, 401/403 become `MealieAuthError`).

Domain type in `domain/models.py`:

```python
@dataclass(frozen=True, slots=True)
class MealplanEntry:
    date: date
    entry_type: str
    recipe_id: str | None
    title: str | None
```

`domain/variety.py` (pure):

```python
def history_window(start: date, no_repeat_days: int) -> tuple[date, date] | None:
    """start-N+1 .. start-1, or None when N <= 1 (nothing to look at) (F12)."""

def last_cooks(entries: Iterable[MealplanEntry], window: tuple[date, date]) -> dict[str, date]:
    """Latest date per recipe id, counting recipe-linked entries inside the window (F12)."""

def is_allowed(last_cook: date | None, day: date, no_repeat_days: int) -> bool:
    """last_cook is None, or N > 0 and day - last_cook >= N days (F12)."""
```

Planner signature gains two keyword-only arguments, both defaulted to the T005 behaviour:

```python
def plan_meals(recipes, slots, staples, seed, *, no_repeat_days: int = 0,
               last_cooked: Mapping[str, date] | None = None, monotonic=..., max_nodes=..., max_seconds=...)
```

Planning settings service in `services/settings.py`:

```python
@dataclass(frozen=True, slots=True)
class PlanningSettingsView:
    no_repeat_days: int
    suggestion_count: int
    staples: tuple[str, ...]

class PlanningSettingsService:
    def __init__(self, session: Session) -> None: ...
    def view(self) -> PlanningSettingsView: ...
    def save(self, no_repeat_days: int, suggestion_count: int, staples: tuple[str, ...]) -> None: ...
```

Form in `web/forms.py`: `PlanningForm(no_repeat_days, suggestion_count, staples)` with `_bounded_int`-style before-validators raising `PydanticCustomError("no_repeat_range", NO_REPEAT_RANGE)` and `("suggestion_count_range", SUGGESTION_COUNT_RANGE)`; `staples` is the raw text, parsed by `domain.ingredients.parse_staples`. `field_errors` map gets `no_repeat_range` -> `("no_repeat_days", ...)` and `suggestion_count_range` -> `("suggestion_count", ...)`. Messages in `web/messages.py`: `NO_REPEAT_RANGE = "Must be between 0 and 365"`, `SUGGESTION_COUNT_RANGE = "Must be between 0 and 10"`, `PLANNING_SAVED = "Planning settings saved"`.

## Approach

The service gathers inputs, the pure planner decides, the repository stores, as in T005.

1. **Variety rule (`domain/variety.py`).** One predicate serves both history and in-plan checks. Because slots are processed in date order, a recipe's most recent cook is the only one that can block, so the planner keeps one `last_cook: date | None` per recipe, starting from the history map and updated as slots are assigned. `is_allowed` returns `True` for no cook; with `N = 0` any earlier cook (only in-plan can exist) blocks; with `N > 0` it needs `day - last >= N`. The same-day, other-meal case gives 0 < N and is blocked; with N = 0 it is blocked as "already cooked".
2. **Planner (`domain/planner.py`).** Replace `used: list[bool]` in `_Search` by `last_cook: list[date | None]` plus the slot dates. In `run`, `free` becomes the indices where `is_allowed(last_cook[i], slot_date, n)`, built in index order so the shuffle sequence for the N=0 case is identical to T005 (results stay the same for the same seed). `_step` records the previous `last_cook[index]`, sets it to the slot date, and restores it on backtrack. Everything else (shuffle, stable sort by new keys, pruning, budgets, empty slot when no candidate, first dive exempt from budgets) is untouched. `plan_meals` maps the history (`recipe_id -> date`) onto recipe indices; ids not in the library are ignored.
3. **Client and fake.** Add `MealplanEntry`, `MealieClient.mealplans` and the `("GET", "/api/households/mealplans")` route in `FakeMealie`. The fake filters `FakeMealplan.date` between `start_date` and `end_date` inclusive, orders by date, pages with `page`/`perPage`/`total_pages` and returns items `{"id", "date": "<ISO>", "entryType", "title", "text", "recipeId"}` (`recipeId` null for notes). Missing or malformed `start_date`/`end_date` raise `UnexpectedRequestError`. The fake's module docstring is updated.
4. **Service (`services/planning.py`).** `PlanService.__init__` takes the `MealieClient | None` as a fourth argument (`deps.get_plan_service` passes the client it already resolves). `create` does: refresh the library (raises `MealieNotConnectedError` when no client), read settings (`no_repeat_days`, `staples`), `window = history_window(request.start, n)`, `last = last_cooks(client.mealplans(*window), window)` when a window exists else `{}`, then `plan_meals(..., no_repeat_days=n, last_cooked=last)`. A small private method `_history(start, n)` keeps `create` under the length limit. `MealieError` from the history call propagates to the route (already handled).
5. **Settings.** `SettingsRepository.set_planning(no_repeat_days, suggestion_count, staples)` (UPDATE of the row, like `set_mealie_connection`). `PlanningSettingsService` as above. `domain/ingredients.py` gains `parse_staples(text: str) -> tuple[str, ...]`: split on newlines, normalise like `staple_set`, drop empties, drop duplicates keeping first position.
6. **Route and templates.** `web/routes/settings.py`: `_settings_context` adds a `planning` entry (view values, `status`, `errors`); `_render_section` takes the partial path as a parameter so the Mealie handlers pass `MEALIE_PARTIAL` and the new handler passes `PLANNING_PARTIAL`. The new handler builds `PlanningForm`, on `ValidationError` re-renders with the submitted raw values and `field_errors`, otherwise saves and renders with `PLANNING_SAVED`. `web/deps.py` adds `get_planning_settings_service` and `PlanningSettingsDep`. `pages/settings.html` includes the new partial. The router is already behind the login guard.

Files touched: `domain/models.py`, `domain/variety.py` (new), `domain/planner.py`, `domain/ingredients.py`, `clients/mealie.py`, `db/repositories.py`, `services/planning.py`, `services/settings.py`, `web/deps.py`, `web/forms.py`, `web/messages.py`, `web/routes/settings.py`, `web/templates/pages/settings.html`, `web/templates/partials/planning_settings.html` (new), `static/app.css` only if the textarea needs width; tests as below.

## Slices

1. Domain: `MealplanEntry`, `domain/variety.py`, `parse_staples`, and the unit tests (`tests/unit/test_variety.py`, additions to `tests/unit/test_ingredients.py`).
2. Planner: variety arguments in `plan_meals` and `_Search`; new cases in `tests/unit/test_planner.py` (existing cases untouched and passing).
3. Client, fake, contract: `MealieClient.mealplans`, the `FakeMealie` handler, `tests/unit/test_mealie_client.py` and `tests/unit/test_fake_mealie.py` additions, `tests/contract/test_mealie_mealplans.py`.
4. Settings: messages, `PlanningForm`, `SettingsRepository.set_planning`, `PlanningSettingsService`, the route, partial and deps; tests in `tests/unit/test_forms.py`, `tests/integration/test_settings_service.py` and `tests/integration/test_settings_routes.py`.
5. Wire the history into `PlanService.create` and `deps.get_plan_service`; integration tests in `tests/integration/test_plan_routes.py`.
6. Enable AT-008 by deleting the skip lines; run `factory/validate all`; fix lint and types.

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | `tests/acceptance/test_f12_variety.py` with skips removed: window block, 15-day allowed, 7-day window over 14 days, N=0 five distinct, N=0 ignores history, all-recent library gives all empty, note not blocking, 400 refused, 0 and 365 accepted. |
| 2 | Unit (`test_mealie_client.py`, `MockTransport`): request carries `start_date`, `end_date`, `perPage=100`; two pages are merged; a note entry maps to `recipe_id=None`; a missing `date` raises `MealieApiError`; 401 raises `MealieAuthError`. Unit (`test_fake_mealie.py`): inclusive filtering, paging, null `recipeId`. Contract (`tests/contract/test_mealie_mealplans.py`): create one recipe entry and one note entry with the harness's `mealie_http`, read back through `MealieClient.mealplans` over a range that includes both and check inclusive bounds; skips without `MEALIE_TEST_URL`. |
| 3 | Unit `test_variety.py`: `history_window` for N = 0, 1, 2, 14, 365 (None, None, one-day window, 13 days, 364 days); `last_cooks` keeps the latest date per recipe, ignores `recipe_id=None`, ignores dates outside the window. Integration (`test_plan_routes.py`): with N=0 and N=1, `fake_mealie.requests` has no `/mealplans` request; with N=14 there is exactly one request for `start_date=2026-12-02`, `end_date=2026-12-14` when start is 2026-12-15; a mealplan failure (`MealieUnreachableError`) re-renders the form with the error text. |
| 4 | Unit `test_variety.py::is_allowed` at the boundary (N=14, day 2026-12-15: last 12-01 true, last 12-02 false, day 12-16 with last 12-02 true); integration through `POST /plans` with a one-recipe library (12-01 recipe slot, 12-02 empty). |
| 5 | Unit `test_planner.py`: N=7, 14 daily slots, 7 recipes, every consecutive cook of a recipe at least 7 days apart and no empty slot; N=7 with 3 recipes over 14 days leaves exactly the slots that cannot be filled empty (day 4-7 empty, day 8-10 recipes again); N=1 (a recipe on consecutive days is allowed); N=0 with 5 slots, 3 recipes gives 2 empty and no repeat; two meals on the same date with N=14 never use one recipe twice. |
| 6 | Unit: a case where history blocks the cheapest recipe, so the plan takes the next best and still minimises distinct keys; a blocked-everything case gives all `empty` and `distinct == 0`; acceptance test for the `NO_RECIPE` text. |
| 7 | The existing `tests/unit/test_planner.py` and `test_f04_shared_ingredients.py` pass unchanged; one new unit asserts `plan_meals(..., no_repeat_days=0, last_cooked={})` equals the call without the arguments for seeds 0-5. The performance test in `test_planner_performance.py` still passes (the per-node `is_allowed` call adds a small constant). |
| 8 | Unit `test_forms.py`: `PlanningForm` accepts 0, 1, 7, 14, 365 and rejects 366, -1, `abc`, empty with `Must be between 0 and 365`; `suggestion_count` accepts 0 and 10, rejects 11 with `Must be between 0 and 10`. Integration (`test_settings_routes.py`): 200 and stored values after a valid post (read back with `PlanningSettingsService.view`); 422 and unchanged stored values for 366; an HTMX post returns the partial (no `<html>`); an unauthenticated post redirects to `/login` (and `/setup` before a password exists); the save message appears in `planning-status`. |
| 9 | Integration: `GET /settings` shows the defaults (14, 3, six default staples one per line); after saving `Salt\n  Olive   Oil\nsalt\n\n` the stored list is `["salt", "olive oil"]` and the textarea shows them one per line; unit `parse_staples`. Integration: changing a staple through the route changes the plan outcome of a following `POST /plans` (reuses the T005 pattern). |
| 10 | Review check: `domain/variety.py` and `domain/planner.py` import only the standard library and `domain.*`; `mypy --strict` passes. |
| 11 | `factory/validate all`. |

## Risks

- **Search cost with reuse.** Under N=0 a used recipe leaves the candidate list; under N>0 it does not, so the tree can grow with more candidates per slot. The node and 5 s budgets bound it and the first dive is still exempt, and the performance test (N=0) is unaffected. A 14-day 3-meal plan with N=7 on a 500-recipe library returns the best plan found within budget. Not planned: an extra performance test for N>0, but the slice 2 tests include one 14-slot N=7 case on a small library that must finish exhaustively.
- **Dead ends can make the first dive leave empties that a smarter ordering would avoid.** Branch and bound still searches alternatives within budget; on PRD-sized inputs the result is exact.
- **Mealie's date filter inclusivity** is assumed inclusive on both ends. The contract test checks it; if real Mealie differs, the client widens the query by one day and filters in `last_cooks` (which already enforces the window itself), so correctness does not depend on it. The unit test for `last_cooks` covers out-of-window entries.
- **Mealie `date` shape.** Mealie returns `YYYY-MM-DD` for `date`; if a datetime string appears, the client takes the first 10 characters before `fromisoformat` and a bad value raises `MealieApiError`.
- **Entry recipe link when `recipeId` is null but `recipe` is embedded.** Not seen in Mealie v2 for notes; the client reads `recipeId` only, as ADR-005 states.
- **Stored staples change shape** (normalised, de-duplicated) when first saved from the form. The planner normalises with `staple_set` anyway, so results are the same.
- **`_render_section` signature change** touches the Mealie handlers; the F01 acceptance and settings route tests guard against regressions.

## Decisions

- One `last_cook` date per recipe (latest of history and in-plan) feeds a single `is_allowed(last, day, n)` rule, since cooks only move forward in slot order and only the latest can block.
- `plan_meals` gets keyword-only `no_repeat_days=0` and `last_cooked=None`, and the candidate list order is unchanged, so T005's tests and seeded results are unchanged.
- No history fetch when N is 0 or 1 (the window is empty for N=1), saving a Mealie call with no change in outcome.
- `MealieClient.mealplans` pages with `perPage=100` and returns every entry, notes included; `domain/variety.py` filters out entries without a `recipe_id`, so the client stays a thin translator.
- `PlanService` takes the `MealieClient` directly for the history read instead of widening `LibraryService`, which is about the recipe cache.
- `POST /settings/planning` follows the Mealie form pattern (200 page or partial, 422 re-render with `error-<field>`); the PRD message `Must be between 0 and 365` is used verbatim.
- `suggestion_count` is 0-10 with `Must be between 0 and 10` and the saved text is `Planning settings saved` (the PRD gives no wording; both follow the plan form's message style).
- Staples are stored normalised, de-duplicated, in entry order, and shown one per line.
- A non-numeric value gets the same range message as an out-of-range one, one message per field, as the plan form does for `days`.
- No schema change: the three settings columns exist in revision 0001.
- The T006 boundary example from the task notes (N=14, start 2026-12-15, cooked 12-01 allowed, 12-02 blocked) is added as a unit test and as an extra route-level integration test, in addition to the PRD examples.
