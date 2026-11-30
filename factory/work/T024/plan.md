# T024 Plan: Save retry and re-save safety

Run: RUN-2026-11-30-T024-PLAN. Task: `factory/backlog/tasks/T024-save-retry-and-resave-safety.md` (Epic E4, Milestone M2, depends on T010).

## Goal

Make saving a plan idempotent. A second save, or a retry after a partial failure, writes only the slots that failed or were edited since, never a duplicate Mealie entry and never a second shopping list. An edited, cleared or regenerated slot removes its old Mealie entry through Mealie's delete endpoint. A repeated click on Save while a save is running is ignored. A plan with no recipe to shop for creates no shopping list. Two small cleanups come with it: leftover rows pass the same `_writable` check as other slots, and the unused `clock` argument leaves `SaveService`.

## Acceptance Criteria

1. After a partial failure (one slot's entry returns 500), a second save POSTs `api/households/mealplans` exactly once per failed slot and zero times for saved slots, and the response reports the retried slots. Counted on `fake_mealie.writes`. The shopping list is not created again.
2. A fully saved, unchanged plan saved a second time adds zero entries to `fake_mealie.writes`. The response status text is `Nothing new to save — every entry is already in Mealie`.
3. Edit a saved slot (swap) then save: Mealie gets one `DELETE api/households/mealplans/{old entry id}` and one POST for the new entry. The old entry is gone from `fake_mealie.mealplans`. Unedited slots are not written.
4. Clear a saved slot, or regenerate a saved plan, then save: the old entries are deleted. A cleared slot gets no new entry.
5. If the delete of an old entry fails (not 404), that slot's new entry is not written and the slot shows `Failed — The earlier entry is still in Mealie ({error})`. A later save retries the delete first. A 404 on delete counts as already gone.
6. The shopping list is created once per plan (its Mealie id is stored). A re-save adds to it only recipes of newly saved recipe slots that are not already on it. Nothing creates a second list.
7. A plan with no recipe slot to shop for (no recipe slot was written) makes no `POST .../shopping/lists`, and the status text carries no list sentence. This is the "all-leftover plan creates no list" case.
8. Two overlapping saves of the same plan write once: the second returns the plan with `Save already running` and writes nothing. The Save form button is disabled during an HTMX submit.
9. `SaveService.__init__` takes `(session, client)` only. Leftover rows are selected by the same `_writable` predicate as recipe rows, and the leftover name check lives next to it.
10. `MealieClient.delete_mealplan_entry` exists with a `FakeMealie` handler and a contract test. The ADR-005 note records the decision.
11. AT-005 and AT-006 pass unchanged. `factory/validate all` passes.

PRD acceptance tests this task touches: AT-005 (F09) and AT-006 (F10). Both are already enabled and must pass unchanged. No pending acceptance test is turned on.

## Design

### UI

`partials/plan_grid.html` changes in two small ways:

- The Save form gets `hx-disabled-elt="find button[type=submit]"` and `hx-sync="this:drop"`, so the button is disabled while the request runs and a repeat is dropped client-side. No inline script, per the coding standard.
- Existing `save-warning` and `save-status` elements are reused. No new `data-testid`.

`save-status` and `save-warning` are already rendered but are missing from the design standard's vocabulary, which is protected. A human must add them (see Risks).

Messages in `web/messages.py` (new or changed):

| Constant | Text |
|---|---|
| `ALREADY_SAVED_WARNING` (changed) | `This plan was already saved. Saving again writes only entries that failed or changed.` |
| `SAVE_NOTHING_NEW` | `Nothing new to save — every entry is already in Mealie` |
| `SAVE_IN_PROGRESS` | `Save already running` |
| `SAVE_STALE_LEFT` | `The earlier entry is still in Mealie — {error}` |

`SAVE_RESULT_FAILED` wraps it as `Failed — The earlier entry is still in Mealie — ...`. Tests assert on the substring `The earlier entry is still in Mealie`. The `SAVE_SUMMARY` counts refer to slots attempted in this save: `Saved 1 of 1 entries`. The old warning's claim "adds another shopping list" is no longer true.

### HTTP routes

No new route. `POST /plans/{plan_id}/save` behaves as follows:

- Overlapping save for the same plan: 200 with the plan section and the `SAVE_IN_PROGRESS` status. Nothing is written.
- Otherwise it runs `SaveService.save` as today and renders the outcome.

### Data model

New Alembic revision `0003_save_tracking.py` (head is `0002`). Names follow the data-model standard.

| Table | Column | Type | Meaning |
|---|---|---|---|
| `plan_slots` | `mealie_entry_id` | String, nullable | Mealie id of the entry written for this slot. Set on success, cleared when the slot is edited. |
| `plans` | `mealie_list_id` | String, nullable | Mealie id of the shopping list made for the plan. |
| `plans` | `stale_entry_ids` | JSON list, not null, server default `'[]'` | Entry ids that no longer match any slot (edited, cleared or regenerated) and still must be deleted from Mealie. |

Why plan-level stale ids: regenerate deletes and recreates every slot row (`replace_slots`), and a cleared slot is not writable, so a per-slot field could not carry the old id. One list serves all three cases.

Plans and slots saved before the migration have no ids. They read as saved. Edits to them leave nothing to delete (no id is known) and the first re-save with an edit creates a list because `mealie_list_id` is null. This is stated in Risks.

### Integration contracts

`clients/mealie.py`:

- `create_mealplan_entry(...) -> str | None` now returns the new entry's `id` (Mealie returns the created entry). `None` only if the reply has no id.
- `delete_mealplan_entry(entry_id: str) -> None`: `DELETE api/households/mealplans/{entry_id}`, id quoted with `quote(..., safe="")`. 401 and 403 raise `MealieAuthError`, other non-success raise `MealieApiError`, transport errors raise `MealieUnreachableError`, and 404 returns normally (already gone). Never retried (ADR-005: writes are not retried). A new `_delete` helper mirrors `_post_json`.
- Mealie v2 exposes `DELETE /api/households/mealplans/{item_id}` in the same router as the create call. Build confirms it against the pinned v2.8.0 in the contract test (create, delete, entry is gone from `mealplans(start, end)`, a second delete is a 404).

`tests/fakes/fake_mealie.py`: add a `DELETE /api/households/mealplans/{id}` route (parsed like the shopping-list recipe route). It removes the entry, returns 200 with its JSON, 404 if unknown, and records the request in `writes`. Add `fail_delete_on(entry_id)` for the failure test.

ADR-005 note: add a row to its endpoint table for `delete_mealplan_entry` and a short "Re-save" note: entries written by the app are tracked by id and deleted on edit through Mealie's API. A delete failure leaves the old entry in place and the result says so.

## Approach

`SaveService.save` becomes a small pipeline. Split it into private helpers, each under 40 lines.

1. `_writable(row)` is the one row predicate: kind is `recipe` or `leftover` and `mealie_recipe_id` is not None. A new `_problem(row)` next to it returns `MISSING_NAME` for a leftover with no `recipe_name`. `_write_slot` calls it and no longer carries its own branch. Leftover rows therefore go through the same filter as other rows (criterion 9) and behaviour is unchanged: a leftover without a name is reported as failed.
2. Load the plan and its slots. `pending = [r for r in rows if _writable(r) and r.save_status != "saved"]`. Edited slots are already pending, because `apply_states` resets them.
3. Delete stale entries first. For each id in `plan.stale_entry_ids`, call `delete_mealplan_entry`. Remove ids that succeeded (or 404) from the list and commit after each. An id that fails stays in the list and sets `stale_error`. Slots whose date and meal match a failed stale delete are not written; they are marked failed with `SAVE_STALE_LEFT`. Failed stale deletes for cleared slots that have no pending row are counted as one failed result with date and meal read from the plan (kept in a `(date, meal)` pair stored alongside the id: `stale_entry_ids` holds objects `{"id", "date", "meal"}`; see Decisions).
4. Write each pending row as today. On success store `mealie_entry_id` and `save_status = saved`. On failure store the message. Commit per slot, so a crash keeps earlier results.
5. Shopping list. `recipes_to_add` is the recipe ids, in order, of recipe-kind slots written successfully this run, minus recipes already on the list (recipe-kind slots saved in earlier runs that are still saved and unedited), without duplicates. If it is empty: no list call. If `plan.mealie_list_id` is null, create the list, store its id, and add each recipe. Otherwise add to the stored list. Add failures keep the first error, as now. A create failure leaves `mealie_list_id` null, so a later save tries again.
6. Plan status is recomputed from all writable rows: `saved` when none failed, none is pending and `stale_entry_ids` is empty and no list error; otherwise `partial`. When nothing was attempted (no pending rows, no stale ids) the status and the stored data stay untouched and the outcome has `nothing_new = True`.
7. `SaveOutcome` gains `nothing_new: bool` and `skipped: int` (slots already saved and left alone). `nothing_to_save` keeps its meaning (the plan has no writable slots and no stale ids), so AT-006 and the existing "plan with no recipes" test hold.

`already_saved` stays: it is true when the plan was not a draft before this save, and drives the warning.

Double-submit guard: new `services/save_guard.py` with `SaveGuard` (a `threading.Lock` around a `set[int]`; `acquire(plan_id) -> bool`, `release(plan_id)`). `create_app` builds one and stores it on `app.state.save_guard`; `web/deps.py` gets `get_save_guard`. `save_plan` acquires before calling the service and releases in `finally`. If `acquire` is false it renders `SAVE_IN_PROGRESS`. Server-side because a non-HTMX form post has no JS to disable the button, and sync handlers run on a thread pool.

Repository changes (`db/repositories.py`, the only place that builds queries):

- `set_slot_result(slot_id, status, error, entry_id=None)` stores `mealie_entry_id` on success.
- `apply_states` and `replace_slots` move a changed or dropped row's `mealie_entry_id` into the plan's `stale_entry_ids` (with date and meal) and clear it on the row. Both look the plan up through the session.
- `set_list_id(plan_id, list_id)`, `stale_entries(plan_id)`, `drop_stale(plan_id, entry_id)`.

Other edits: `SaveService` drops `clock`; `get_save_service` in `web/deps.py` drops its `clock` argument. Where `SaveService` is built in tests, drop the third argument.

Files touched: `src/mealie_manager/clients/mealie.py`, `services/save.py`, `services/save_guard.py` (new), `db/models.py`, `db/repositories.py`, `db/migrations/versions/0003_save_tracking.py` (new), `main.py`, `web/deps.py`, `web/messages.py`, `web/routes/pages.py`, `web/templates/partials/plan_grid.html`, `factory/adr/ADR-005-mealie-integration.md` (note), `tests/fakes/fake_mealie.py`, `tests/integration/test_save_plan.py`, `tests/integration/test_save_resave.py` (new), `tests/integration/test_migrations.py`, `tests/contract/test_mealie_save.py`, `tests/unit/` for the guard.

## Slices

1. Client and fake: `create_mealplan_entry` returns the id, `delete_mealplan_entry`, `_delete`, `FakeMealie` DELETE route and `fail_delete_on`. Unit or integration test on the client against the fake. Contract test.
2. Persistence: migration `0003`, model columns, repository methods, stale-id capture in `apply_states` and `replace_slots`. Migration test (old rows read as saved, defaults hold, head is `0003`).
3. Save service: `_writable`/`_problem`, remove `clock`, skip-saved logic, stale deletes, list-once and recipe-to-add logic, status recompute, outcome fields. Update `deps.py`. Rewrite `test_second_save_warns_and_makes_a_second_list`.
4. Guard and web: `SaveGuard`, `create_app` and `deps` wiring, route changes, messages, template attributes, `_summary` for `nothing_new` and skipped.
5. ADR-005 note, then `factory/validate all`, confirming AT-005 and AT-006 are unedited.

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | Integration (`test_save_resave.py`): three recipes, `fail_mealplan_on` day 2, save, then clear the failure (add a `clear_failures` helper, or construct the failure as a one-shot) and save again. Count `POST /api/households/mealplans` in `fake_mealie.writes` since the first save: exactly 1. Assert the outcome page shows day 2 as `Saved`, `len(fake_mealie.mealplans) == 3`, and `len(shopping_lists) == 1`. The one added recipe for the retried slot is the only other write (`.../recipe/...`); the test asserts that exact set of writes. |
| 2 | Integration: save a clean plan, record `len(writes)`, save again, assert it is unchanged and the status text equals `SAVE_NOTHING_NEW`. The warning shows. |
| 3 | Integration: save, swap one slot through the route, save. Assert one DELETE for the old entry id, one new POST, `mealplans` holds the new recipe, not the old one, and other slots made no writes. |
| 4 | Integration: clear a saved slot, save, assert the delete and no POST. Regenerate a saved plan, save, assert all old ids are deleted and the new entries count equals the new slots. |
| 5 | Integration: `fail_delete_on(old_id)`, edit, save: the slot is `failed` with the `SAVE_STALE_LEFT` text, no POST for it, the old entry is still in `mealplans`, `stale_entry_ids` still holds it, and the plan is `partial`. Lift the failure, save again: deleted, written, plan `saved`. A 404 delete (entry removed from the fake by hand) is treated as success. |
| 6 | Integration: after the first save `Plan.mealie_list_id` is set. Edit a slot to a new recipe and save: the same list gets one recipe add, and `len(shopping_lists) == 1`. Editing to a recipe already on the list adds nothing. After a failed list create, a re-save creates it once. |
| 7 | Integration: a plan where every recipe slot fails to write (all `fail_mealplan_on`) creates no list; a plan of one recipe slot cleared before save has `nothing_to_save` and no list. Existing `test_list_create_failure_sets_partial_and_skips_the_adds` and `test_rejected_key_fails_every_slot_and_leaves_the_plan_partial` are adjusted if they assumed a list is created when no recipe was saved. |
| 8 | Unit: `SaveGuard` acquire, second acquire false, release, acquire true. Integration: acquire the plan in the guard on `app.state`, post save, assert 200, `SAVE_IN_PROGRESS` in `save-status` and zero writes; release and the save works. Template test: the Save form carries `hx-disabled-elt` and `hx-sync`. |
| 9 | Integration: `SaveService(session, client)` constructs; a unit test on `_writable` and `_problem` for recipe, named leftover, nameless leftover, empty, and a row with no recipe id. The nameless-leftover failure message stays `Missing recipe name`. |
| 10 | Contract (`test_mealie_save.py`, skipped without `MEALIE_TEST_URL`): create, delete, gone, delete again is a 404 that the client accepts. Fake test: DELETE is recorded in `writes` and the unexpected-request guard still fires for other paths. The ADR-005 note exists. |
| 11 | `factory/validate all`; `tests/acceptance/test_f09_*` and `test_f10_save_plan.py` unedited. |

## Risks

- The pinned Mealie `DELETE /api/households/mealplans/{id}` is assumed from Mealie v2's router and cannot be run in this planning session. The contract test is the proof. If it is missing in v2.8.0, fall back to the task's other branch: skip the stale delete and have the result say the earlier entry was left in place. The `SAVE_STALE_LEFT` path already gives that wording.
- Strict reading of criterion 1 ("writes exactly the failed slots"): a retried slot's recipe also needs adding to the existing shopping list, one more write. The plan treats entry writes as the slot writes and counts list adds separately, then asserts the exact write set. A reviewer wanting zero list writes would have to accept a list that lacks the retried recipe's ingredients.
- A recipe swapped out of an edited slot stays on the shopping list. Mealie has no clean "remove this recipe's ingredients" call, and removing items risks deleting items the user added. The list is documented as additive.
- Plans saved before this change carry no entry ids, so an edit after upgrade leaves the old entry in Mealie, and a re-save creates a list. One-off, and stated rather than hidden.
- Deleting entries by id could delete an entry the user changed in Mealie after saving. Accepted: the id is the one this app created.
- Delete-first ordering means a failed delete blocks the replacement entry. That avoids a visible duplicate at the cost of a retry. The failure is reported on the slot.
- The in-process guard protects one worker. The app runs as one uvicorn process in one container, so this is enough.
- `save-status` and `save-warning` are missing from the protected design standard's `data-testid` vocabulary. A human must add them. `plan-approximate` from T025 and `edit-status` are in the same position. No test reads the standard.
- `ALREADY_SAVED_WARNING` is not PRD text (the PRD has no wording for it), so changing it is safe. The existing test asserts only `already saved`.

## Decisions

- Track written entries by Mealie entry id on `plan_slots.mealie_entry_id`, not a bare boolean, because deleting an edited slot's old entry needs the id and `save_status` already says saved or not.
- Hold entries awaiting deletion on the plan as `plans.stale_entry_ids` (a list of `{"id","date","meal"}`), because regenerate recreates all slot rows and a cleared slot is not writable, so only a plan-level list survives both.
- Mealie allows deleting a meal-plan entry, so edited slots replace the old entry. The "left in place" wording is used only when the delete fails.
- Delete the old entry before writing the new one and skip the new write when the delete fails, so Mealie never shows two entries for one slot. The next save retries the delete.
- A 404 on delete counts as success, because the entry being gone is the goal and a retry loop on a deleted entry would never end.
- Store the list's Mealie id on the plan and create the list once, so a retry or edit re-save never produces a second list. This replaces the T009 behaviour "a second save makes a second list", which the T009 QA decision called a spec question.
- A re-save adds only recipes that are not already on the list, to avoid Mealie's quantity increment doubling an ingredient.
- A re-save with nothing to write returns `SAVE_NOTHING_NEW`, leaves the plan status alone and writes nothing.
- The double-submit guard is a server-side `SaveGuard` on `app.state` plus `hx-disabled-elt`/`hx-sync`, because the coding standard forbids inline scripts and a plain form post has no client-side hook.
- `nothing_to_save` is reserved for "no writable slots and nothing to delete", so the existing empty-plan behaviour holds.
- `_writable` stays the single row filter. Leftover rows already pass it (they carry a recipe id), so the change moves the leftover name check beside it as `_problem` rather than silently skipping nameless leftovers, which would hide a failure the user sees today.
- Drop `clock` from `SaveService` and `get_save_service`; nothing used it.
- Change `ALREADY_SAVED_WARNING` to match the new behaviour, since it said saving again adds a list.
- The ADR-005 note is written by Build with the code change. If ADR files are protected for Build, a human adds it from the text in Design.
