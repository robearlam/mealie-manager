# T009 Plan: Save plan to Mealie

Run: RUN-2026-11-30-T009-PLAN

Note: `factory-verify` was not runnable here (no shell), so the headings follow the Planner
process list: Goal, Acceptance Criteria, Design, Approach, Slices, Test Plan, Risks, Decisions.

## Goal

Add `POST /plans/{plan_id}/save`. It writes one Mealie meal-plan entry per recipe or leftover slot
and a new shopping list named `Mealie Manager <start>–<end>` (en dash, ISO dates). Each cooked
recipe is added to the list once, and leftover slots add none. It reports a per-slot saved or
failed result, continues past failures without rollback, and sets the plan status to `saved` or
`partial`. A second save warns and makes a second list. This is PRD features 10 and 9 (library
part), and the first and only Mealie write in milestone 1.

## Acceptance Criteria

1. AT-005 (`tests/acceptance/test_f09_never_invent.py`, 2 tests) and AT-006
   (`tests/acceptance/test_f10_save_plan.py`, 3 tests): the `@pytest.mark.skip` lines are deleted
   and nothing else is edited in those files. All pass. In `factory/backlog/acceptance.toml`,
   `enabled = true` for AT-005 and AT-006.
2. Saving a plan with a recipe in each of 5 dinner slots creates exactly 5 Mealie entries with
   `entryType` `dinner` on the 5 dates, and one list named `Mealie Manager 2026-12-01–2026-12-05`
   (U+2013) that holds each of the 5 recipes once. The response is 200.
3. A leftover slot creates an entry with `entryType` equal to its meal, `title`
   `Leftovers: <recipe name>`, and no `recipeId`. Its recipe is on the list exactly once, via the
   cooked slot only.
4. Empty slots create no entry and leave `save_status` `pending`. Every entry carries a
   `recipeId` that exists in the plan's slots (never invented), and no recipe is created in Mealie.
5. When Mealie fails one entry, the other entries are still written. The response shows
   `save-result-<date>-<meal>` text containing "failed" for that slot and "saved" for the others.
   No entry is deleted, and the plan status is `partial`. When all writes succeed the status is
   `saved`.
6. Each write's outcome is stored on `plan_slots.save_status` (`saved` or `failed`) and
   `save_error` (the `user_message`), so `GET /plans/{id}` shows the same results.
7. Saving a plan whose status is not `draft` shows the warning in `data-testid="save-warning"`,
   and still saves and makes a second list.
8. Not connected to Mealie: the save route returns the page with `MEALIE_NOT_CONNECTED` in
   `save-status` and writes nothing. An unknown plan id is 404. An unauthenticated request
   redirects to login.
9. Only `services/save.py` calls the three new write methods. A test asserts that
   `POST /plans` and `GET /plans/{id}` leave `fake_mealie.writes` empty.
10. `FakeMealie` handles every new client method and `fail_mealplan_on`. Contract tests exist for
    the three write methods and clean up after themselves. `factory/validate all` passes.

PRD acceptance tests turned on: AT-005, AT-006.

## Design

HTTP surface (design standard: HTML only):

- `POST /plans/{plan_id}/save` (guarded; no body). Response: 200 full page `pages/plan.html`,
  not a redirect, so the transient list result and warning render in the same response. HTMX
  requests get the `partials/plan_grid.html` section with the same markup. 404 when the plan
  does not exist. A 200 with `save-status` text (not an error status) when Mealie is not
  connected.
- `GET /plans/{plan_id}` additionally renders persisted per-slot results.

UI additions, inside `partials/plan_grid.html` (the `#plan-grid` section):

- A form `<form method="post" action="/plans/{{ plan.id }}/save" hx-post=... hx-target="#plan-grid" hx-swap="outerHTML">`
  with a submit button "Save to Mealie".
- `data-testid="save-warning"`, shown when `plan.status != "draft"` and before saving, and also
  after a re-save: "This plan was already saved. Saving again adds another shopping list."
- `data-testid="save-status"` with `role="status"`: summary line after a save, for example
  "Saved 5 of 5 entries. Shopping list: Mealie Manager 2026-12-01–2026-12-05" or
  "Saved 2 of 3 entries — 1 failed". It also shows the list failure text when the list step fails.
- In each slot cell of kind `recipe` or `leftover` whose `save_status != "pending"`: an element
  `data-testid="save-result-<YYYY-MM-DD>-<meal>"` with text `Saved` or `Failed — <save_error>`.
  The failed text contains no "saved", and the saved text no "failed".
- Add `save-warning` and `save-status` to the design standard's `data-testid` vocabulary
  (add, don't rename).

Mealie contract (all inside `clients/mealie.py`; camelCase stays in this file):

| Client method | Endpoint | Body |
|---|---|---|
| `create_mealplan_entry(day, entry_type, *, recipe_id=None, title=None) -> None` | `POST /api/households/mealplans` | `{"date": "YYYY-MM-DD", "entryType": <meal>, "recipeId": <id>}` or `{"date", "entryType", "title": <note>, "text": ""}` |
| `create_shopping_list(name) -> ShoppingList` | `POST /api/households/shopping/lists` | `{"name": name}`; reads back `id` |
| `add_recipe_to_list(list_id, recipe_id) -> None` | `POST /api/households/shopping/lists/{list_id}/recipe/{recipe_id}` | `{"recipeIncrementQuantity": 1}` |

`ShoppingList(id: str, name: str)` is a frozen, slotted dataclass in `domain/models.py`. Writes
are not retried (only idempotent GETs are, per ADR-005). Errors: 401/403 raise `MealieAuthError`,
other non-2xx raise `MealieApiError(status, text[:200])`, and a transport error raises
`MealieUnreachableError`. A new `_post_json` helper mirrors `_get_json` without a retry.

Service types (`services/save.py`):

- `SlotSaveResult(date, meal, status: str, error: str | None)`, frozen and slotted.
- `SaveOutcome(plan_status, results, list_name, list_error, saved, failed, nothing_to_save)`.
- `SaveService(session, client, clock=None)`; `save(plan_id) -> SaveOutcome | None` (None means
  no such plan).

Data model: no schema change. `plan_slots.save_status` and `save_error` and `plans.status`
already exist in revision 0001. `SlotView` gains `save_status: str = "pending"` and
`save_error: str | None = None`.

## Approach

1. Client (`clients/mealie.py`): add `_post_json` and the three methods above, and translate
   the list response into `ShoppingList`. Update the module docstring in `fake_mealie.py`.
2. `FakeMealie`: register `("POST", "/api/households/mealplans")`,
   `("POST", "/api/households/shopping/lists")`, and a prefix route for
   `.../shopping/lists/{id}/recipe/{rid}`. The route lookup is exact-match today, so add a
   small path-pattern branch beside the existing `/api/recipes/{slug}` one.
   - Mealplan create: read the JSON, and if `should_fail_mealplan(date, entryType)` return 500
     (record the request in `requests` and `writes`, append no entry). Otherwise append a
     `FakeMealplan`. A body with neither `recipeId` nor `title` returns 422. An unknown
     `recipeId` returns 404 (so "never invent" is checked by the fake as well).
   - List create: append `FakeShoppingList`, return `{"id", "name"}`.
   - Add recipe: 404 for an unknown list or recipe, otherwise append the recipe id to
     `recipe_ids` (the fake does not merge, since it records recipes, not items).
3. Repository (`PlanRepository`): `set_slot_result(slot_id, status, error)` and
   `set_status(plan_id, status)`. `slots(plan_id)` already gives date, meal and id order, which
   is the save order.
4. `SaveService.save`:
   - Load the plan and slots. Return None if the plan is missing. Remember
     `already_saved = plan.status != draft`.
   - Writable slots are those with `kind` in (`recipe`, `leftover`) and a `mealie_recipe_id`.
     If there are none, return an outcome with `nothing_to_save=True` and change nothing.
   - For each writable slot, in order: `create_mealplan_entry(slot.date, slot.meal,
     recipe_id=...)` for a recipe, or `title=f"Leftovers: {slot.recipe_name}"` for a leftover.
     Catch `MealieError` only (never `Exception`), store `failed` plus `exc.user_message`, and
     continue. On success store `saved` and clear `save_error`. Commit after each slot so a crash
     leaves honest state.
   - Create the list `Mealie Manager <start>–<end>` (end = `PlanView.end` rule: start + days - 1).
     Then call `add_recipe_to_list` once per distinct recipe id of cooked (`kind == recipe`)
     slots whose entry saved, in first-seen order. A list-create failure skips the adds
     and sets `list_error`. An add failure sets `list_error` and keeps going.
   - Status: `saved` if no slot failed and `list_error` is None, else `partial`. Commit.
5. Route: `save_plan` in `web/routes/pages.py`, using a new `get_save_service` dependency and
   `SaveServiceDep` in `web/deps.py`. When the client is None, render with
   `MEALIE_NOT_CONNECTED` and write nothing. The handler is: parse path, one service call,
   render.
6. `PlanService.get` copies `save_status` and `save_error` into `SlotView`, so the page shows
   persisted results on GET. Messages live in `web/messages.py`: `ALREADY_SAVED_WARNING`,
   `SAVE_NOTHING_TO_DO`, `SAVE_RESULT_SAVED`, `SAVE_RESULT_FAILED`.
7. Templates and `plan.html`: the form, warning, status and per-slot result as in Design. The
   route passes the `SaveOutcome` (or None) to the template as `save`.

Files affected: `clients/mealie.py`, `domain/models.py`, `db/repositories.py`,
`services/save.py` (new), `services/planning.py`, `web/deps.py`, `web/routes/pages.py`,
`web/messages.py`, `web/templates/partials/plan_grid.html`, `static/app.css` (small),
`tests/fakes/fake_mealie.py`, `tests/acceptance/test_f09_never_invent.py` and
`test_f10_save_plan.py` (marker removal only), `factory/backlog/acceptance.toml`
(AT-005, AT-006 enabled), `factory/standards/design-standard.md` (testid vocabulary), plus the
new tests listed below.

## Slices

1. Client methods, `ShoppingList` and `_post_json`, with unit tests (`httpx.MockTransport`).
2. `FakeMealie` handlers and `fail_mealplan_on` wiring, with `test_fake_mealie.py` additions.
3. Contract tests for the three methods (skipped without `MEALIE_TEST_URL`). Confirm paths and
   payloads against the pinned image's `/openapi.json` where it can be reached, and fix the
   client and fake together if they differ.
4. Repository methods and `SaveService`, with integration tests on a temp SQLite.
5. Route, dependency, messages, templates, CSS, and `PlanService.get` result fields.
6. Remove the five skip markers, enable AT-005 and AT-006, add the integration route tests,
   then run `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1 | The five acceptance tests, enabled; `acceptance.toml` flags |
| 2 | `test_f10_saving_writes_entries_and_a_shopping_list`; unit test of the list-name builder for the en dash |
| 3 | `test_f10_leftover_slot_is_a_note_and_not_on_the_list_twice`; new integration test that a leftover slot's request body has `entryType` = meal, a `title` and no `recipeId` |
| 4 | `test_f09_saved_entries_only_reference_existing_recipes`; integration test: a plan with an empty slot makes N-1 entries, and `fake_mealie.recipes` is unchanged |
| 5 | `test_f10_partial_failure_reports_saved_and_failed_entries`; integration: plan status is `partial`, the earlier entry is still in Mealie, and a failed slot's recipe is not on the list |
| 6 | Integration: after a partial save, `GET /plans/{id}` shows the same `save-result-*` texts; DB rows hold `failed` and the message |
| 7 | Integration: the first save gives no `save-warning`; the second shows it and `len(shopping_lists) == 2` |
| 8 | Integration: not connected gives the message and `writes == []`; unknown plan gives 404; unauthenticated gives the login redirect (also covered by the existing structural guard test) |
| 9 | Integration: `POST /plans` and `GET /plans/{id}` leave `fake_mealie.writes` empty; save writes only to the three paths |
| 10 | `test_fake_mealie.py` for the new handlers (500 on `fail_mealplan_on`, 404 on an unknown recipe); contract tests; `factory/validate all` |

Also: unit tests for the client (request bodies, auth error, 500 to `MealieApiError`, a transport
error to `MealieUnreachableError`, no retry on POST) and for the list-add failure path (`list_error`
set, status `partial`). The first-failure case plus a Mealie auth error on every entry gives
all slots failed and status `partial`. No browser test (T010 owns the flow).

## Risks

- The add-recipe-to-list path in ADR-005 (`/recipe`) differs from Mealie v1/v2's documented
  `/recipe/{recipe_id}`. Mitigation: the contract test pins it against the real image, and the
  plan uses `/recipe/{recipe_id}`, which is the form in Mealie's OpenAPI as of v1.x. If the
  pinned image differs, the client and fake change together; ADR-005 marks the table as "confirm
  against pinned OpenAPI".
- The save is a sequence of N+2 HTTP calls on a request, up to roughly 21 entries at 10 s each,
  which is slow in the worst case. Accepted (single admin, one worker); no background job.
- A crash between the entry writes and the final commit leaves the plan `draft` with some slots
  `saved`. Mitigated by committing after each slot. A re-save then duplicates entries, which is
  already the specified behaviour for a second save.
- Mealie rejects `entryType` values or a note entry without `text`. The contract test covers
  both the recipe and the note shapes.
- The fake does not model Mealie's merging of duplicate ingredients; only the real contract can.
  The contract test asserts that the list contains the items of both recipes.

## Decisions

- Save responds 200 with the rendered page (not a 303) — the acceptance test expects 200 and the
  transient list result and re-save warning need the same response.
- Plan status is `partial` when any entry failed or the list step failed, else `saved` — the PRD
  names no state for a list failure and the user must see the incomplete save.
- The list holds only recipes whose own entry saved — the list should match what was actually put
  in the meal plan, and a failed entry's recipe is not on the plan.
- Each distinct cooked recipe is added once even if it is planned in several slots — PRD
  "each cooked recipe added once"; Mealie merges duplicates anyway.
- A plan with no writable slots does nothing: no entries, no list, status stays `draft`,
  message "Nothing to save — the plan has no recipes" — an empty shopping list would be noise.
- A failed Mealie auth or an unreachable server on an entry is recorded as a per-slot failure and
  the loop continues — one rule for every `MealieError`, and no early exit that hides later slots.
- Empty slots keep `save_status` `pending` and show no result element — they have no write to
  report.
- A re-save overwrites each slot's `save_status` and `save_error` with the new outcome — the
  columns describe the latest save attempt, and there is no per-attempt history table.
- The warning is shown from the persisted plan status (`saved` or `partial`), not from a
  transient flag — it then survives a page reload.
- The list's add-recipe call uses `/recipe/{recipe_id}` with `recipeIncrementQuantity: 1` — see
  Risks; `FakeMealie` follows the same path.
- The list name is built by a pure helper in `domain/` (`shopping_list_name(start, end)`) so the
  en dash and ISO format are unit-tested once.
- Leftover slots are written with `entryType` equal to their meal and no `recipeId` — ADR-005
  save text and the PRD; this also keeps them out of Mealie's recipe history (T007 QA carry-over).
- The leftover note title uses the stored `recipe_name`; a leftover whose name is missing is
  skipped from writing and counted as failed with "Missing recipe name" — avoids a note called
  "Leftovers: None".
