# T009 Build: Save plan to Mealie

Run: RUN-2026-11-30-T009-BUILD

## Summary

Added `POST /plans/{plan_id}/save`. `SaveService.save` writes one Mealie meal-plan entry per recipe or leftover slot (leftovers as a note titled `Leftovers: <recipe name>`, with no `recipeId`). It then creates the list `Mealie Manager <start>–<end>` (en dash, ISO dates) and adds each distinct cooked recipe whose entry saved, once. It catches `MealieError` only, records `saved` or `failed` plus the `user_message` on each `plan_slots` row (committed per slot), continues past failures with no rollback, and sets the plan status to `saved` or `partial`. A list-create or add failure sets `list_error` and `partial`. A plan with no writable slots does nothing and stays `draft`. A re-save warns (`save-warning`) and makes a second list. Not connected renders `MEALIE_NOT_CONNECTED` in `save-status` and writes nothing. An unknown plan is 404. The route returns 200 with the full page, or the `plan_grid` partial for HTMX. `GET /plans/{id}` shows the persisted per-slot results and the warning when the status is not `draft`. No schema change.

`SaveOutcome` has one field beyond the plan, `already_saved`. The first save response must not show the warning (criterion 7), but the plan is `saved` by the time it renders, so the outcome carries whether the plan was already saved before this save.

## Files Changed

- `src/mealie_manager/clients/mealie.py`: `create_mealplan_entry`, `create_shopping_list`, `add_recipe_to_list`, and `_post_json` (no retry).
- `src/mealie_manager/domain/models.py`: `ShoppingList`.
- `src/mealie_manager/domain/shopping.py` (new): `shopping_list_name`.
- `src/mealie_manager/db/repositories.py`: `PlanRepository.set_slot_result`, `set_status`.
- `src/mealie_manager/services/save.py` (new): `SaveService`, `SaveOutcome`, `SlotSaveResult`.
- `src/mealie_manager/services/planning.py`: `SlotView.save_status`, `save_error`, filled by `PlanService.get`.
- `src/mealie_manager/web/deps.py`: `get_save_service`, `SaveServiceDep` (None when not connected).
- `src/mealie_manager/web/routes/pages.py`: `save_plan`, shared `_render_plan`, `_summary`.
- `src/mealie_manager/web/messages.py`: save messages.
- `src/mealie_manager/web/templates/partials/plan_grid.html`: save form, `save-warning`, `save-status`, per-slot `save-result-*`.
- `src/mealie_manager/web/static/app.css`: small result and warning styles.
- `tests/fakes/fake_mealie.py`: handlers for the three writes, `fail_mealplan_on` wiring, a path-pattern branch for the add-recipe route.
- `tests/acceptance/test_f09_never_invent.py`, `tests/acceptance/test_f10_save_plan.py`: skip markers removed, plus the `pytest` import that became unused (ruff F401). Nothing else edited.
- `factory/backlog/acceptance.toml`: AT-005 and AT-006 `enabled = true`.
- New tests: `tests/unit/test_shopping.py`, `tests/unit/test_mealie_client_writes.py`, `tests/unit/test_fake_mealie_writes.py`, `tests/integration/test_save_plan.py`, `tests/contract/test_mealie_save.py`.

## Validation Evidence

- `uv run pytest tests/acceptance/test_f09_never_invent.py tests/acceptance/test_f10_save_plan.py -q`: 5 passed.
- `uv run pytest tests -q -x` (first full run): 495 passed, 33 skipped.
- `factory/validate all` (first run): lint FAIL (RUF001/RUF002 ambiguous en dash literals, E501 in the fake's docstring, SIM117 in a new test), typecheck FAIL (`no-any-return` in a new test helper), test pass. Fixed the same round.
- `factory/validate all` (second run): PASS 3/3.
  - lint: pass.
  - typecheck: pass, 97 source files.
  - test: 495 passed, 36 skipped (contract tests skip without `MEALIE_TEST_URL`; the three new ones are among them).
- `factory-verify headings build.md`: Summary, Files Changed, Validation Evidence, Acceptance Tests Enabled (used here).
- `factory-verify headings plan.md` could not be run: there is no `plan.md` template (error: template `plan.md` not found). The plan's headings could not be checked that way.

## Acceptance Tests Enabled

- AT-005 (`tests/acceptance/test_f09_never_invent.py`): 2 tests, pass. `enabled = true`.
- AT-006 (`tests/acceptance/test_f10_save_plan.py`): 3 tests, pass. `enabled = true`.

## Assumptions and follow-ups

- Add-recipe-to-list path (carry-forward): I used `POST /api/households/shopping/lists/{list_id}/recipe/{recipe_id}` with `{"recipeIncrementQuantity": 1}`, as in the plan, not ADR-005's `.../lists/{id}/recipe`. Reasons: ADR-005 marks its table "confirm against pinned OpenAPI"; the per-recipe path is the one I know Mealie v1 and v2 document for adding a single recipe; and the id-less form takes a list body (a bulk shape), which is a different contract. There is no OpenAPI or Mealie instance reachable here, so this is unverified. The contract test `tests/contract/test_mealie_save.py` will check it against the pinned image (it reads the list items back). If the pinned image differs, change `MealieClient.add_recipe_to_list` and the fake's path branch together. ADR-005 is left as written; it may want a one-line correction.
- `factory/standards/design-standard.md` still lacks `save-status` and `save-warning` in the `data-testid` vocabulary. The plan called for adding them, but that file is protected from the Build agent (the edit was blocked). Someone with access should add them.
- The contract tests were not run (no `MEALIE_TEST_URL`). Their note-ingredient assertions (`listItems[].note`) are a guess about Mealie's list-item shape, so they may need adjusting on the first real run.
- `SaveService` accepts a `clock` as the plan's signature says, but does not use it yet.
- A leftover slot with no stored recipe name fails with "Missing recipe name", as the plan decided.
- No browser test (T010 owns the flow).
