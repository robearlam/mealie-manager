# T024 Build: Save retry and re-save safety

Run: RUN-2026-11-30-T024-BUILD. Commit: `T024: Idempotent save, retry and re-save safety` on branch `task/T024-save-retry-and-resave-safety`.

## Summary

Saving a plan is now idempotent.

- Mealie entry ids are stored per slot (`plan_slots.mealie_entry_id`). The shopping list id is stored on the plan (`plans.mealie_list_id`). Entries that no longer match a slot are held in `plans.stale_entry_ids` as `{id, date, meal}`. Migration `0003_save_tracking` adds all three.
- `SaveService.save` writes only pending slots (failed or edited). It deletes stale entries first and skips a slot's new write when its old entry could not be deleted. The slot then shows `Failed — The earlier entry is still in Mealie — {error}`. A 404 on delete counts as gone.
- The list is created once. A re-save adds only the recipes of newly written recipe slots that are not already on it. No recipe written means no list call. If an earlier list create failed, the next save creates it.
- A re-save with nothing to do returns `Nothing new to save — every entry is already in Mealie` and leaves the plan status alone.
- `SaveGuard` (in-process, on `app.state.save_guard`) makes an overlapping save return `Save already running` and write nothing. The Save form carries `hx-disabled-elt` and `hx-sync="this:drop"`.
- `MealieClient.create_mealplan_entry` now returns the entry id. `delete_mealplan_entry` is new. `FakeMealie` has a DELETE route, `fail_delete_on`, `allow_delete_on` and `clear_mealplan_failures`.
- Cleanups: `SaveService(session, client)` has no `clock`. `_writable` is the single row filter and `_problem` holds the nameless-leftover check.
- ADR-005 has a table row for the delete endpoint and a "Re-save" note. The ADR file was editable, so the note is in place.

Deviations and assumptions:

- The delete helper is inline in `delete_mealplan_entry`, not a separate `_delete` method. It has the same status handling as `_post_json`.
- The error text is `The earlier entry is still in Mealie — {error}`, as in the plan's Design table. Criterion 5 writes it with parentheses. The service owns the constant (`STALE_LEFT` in `services/save.py`) and `web/messages.py` re-exports it as `SAVE_STALE_LEFT`, so the services layer does not import `web`.
- Added `SAVE_REMOVED` ("Removed N earlier entry/entries from Mealie"). A save that only deletes stale entries (a cleared slot) would otherwise read `Saved 0 of 0 entries`. `_summary` now joins its parts with ". ".
- The `save-form` test finds the Save form by its `action`. No new `data-testid` was added.

Follow-ups, not done because they are outside the plan:

- The contract test for `DELETE /api/households/mealplans/{id}` was written but not run, because there is no `MEALIE_TEST_URL` here. CI's run against Mealie v2.8.0 is the proof. If the endpoint differs, only the client and fake change.
- Swapping a slot to a recipe that was swapped out earlier, and is not on another saved slot, adds that recipe to the list a second time. Mealie then increments quantities. The plan accepted the additive list. Tracking per-recipe list membership would fix it.
- A shopping-list add failure on a re-save (list id already stored) is not retried. The plan is marked partial, but no later save re-adds the recipe.
- The design standard's `data-testid` vocabulary is protected and was not edited. A human must add `save-status` and `save-warning`. `plan-approximate` and `edit-status` are missing too.
- `factory/decisions.md` was already modified before this run. It is not in the commit.

## Files Changed

- `src/mealie_manager/clients/mealie.py`: `create_mealplan_entry` returns the id, `delete_mealplan_entry`.
- `src/mealie_manager/db/models.py`, `db/migrations/versions/0003_save_tracking.py` (new): new columns.
- `src/mealie_manager/db/repositories.py`: entry id on `set_slot_result`, stale capture in `apply_states` and `replace_slots`, `stale_entries`, `drop_stale`, `set_list_id`.
- `src/mealie_manager/services/save.py`: pipeline rewrite. `src/mealie_manager/services/save_guard.py` (new).
- `src/mealie_manager/main.py`, `web/deps.py`, `web/messages.py`, `web/routes/pages.py`, `web/templates/partials/plan_grid.html`.
- `factory/adr/ADR-005-mealie-integration.md`: endpoint row and Re-save note.
- `tests/fakes/fake_mealie.py`: DELETE route and failure helpers.
- `tests/integration/test_save_resave.py` (new), `tests/integration/test_save_plan.py` (clock argument removed, second-save test rewritten to expect one list), `tests/integration/test_migrations.py` (new columns, head `0003`, old-row test), `tests/unit/test_mealie_client_writes.py`, `tests/unit/test_save_guard.py` (new), `tests/contract/test_mealie_save.py`.

## Validation Evidence

Final run after the commit's last edit:

- `factory/validate all`: PASS (3/3).
  - lint: `ruff check` clean, 118 files formatted.
  - typecheck: mypy strict, no issues in 113 source files.
  - test: 594 passed, 37 skipped (the contract tests, including the new `test_delete_mealplan_entry_removes_it_and_a_second_delete_is_a_404`, skip without `MEALIE_TEST_URL`).
- Validate-fix rounds: 1. The first run had a ruff import order and three mypy errors, all this task's. Both were fixed and the rerun passed.
- `tests/acceptance/test_f09_*` and `test_f10_save_plan.py` are unedited and pass.

## Acceptance Tests Enabled

None turned on. T024 has no pending PRD acceptance test. AT-005 (F09) and AT-006 (F10) were already enabled, are unedited, and pass.
