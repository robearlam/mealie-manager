# T007 Build: Leftovers

Run: RUN-2026-11-30-T007-BUILD

## Summary

Leftover placement now happens inside the planner search. `plan_meals` takes keyword args `people` and `leftovers`. A cooked recipe serving at least twice the people eating (missing or 0 servings means `people`) claims its target slot (same meal next day, or next-day lunch) as a leftover slot, unless an earlier slot already claimed it. Leftover slots cost nothing, are not cooks, and make no leftovers themselves. Surplus portions are dropped. `PlanRepository.add` stores `kind="leftover"`, the source recipe id and name, and `leftover_of_slot_id`. `PlanService.get` adds `SlotView.note` ("serves S, cooking for P" when 0 < S < P). The grid renders "Leftovers: <name>" and a `slot-note` element. No migration, route or form change.

## Files Changed

- `src/mealie_manager/domain/planner.py`: `PlannedSlot.kind` and `leftover_of`, `leftover_portions`, `serving_note`, target pre-computation, search changes.
- `src/mealie_manager/db/repositories.py`: persist kind and `leftover_of_slot_id`.
- `src/mealie_manager/services/planning.py`: pass `people` and `leftovers`, `SlotView.note`.
- `src/mealie_manager/web/templates/partials/plan_grid.html`: leftover text and `slot-note`.
- `tests/acceptance/test_f05_leftovers.py`: six skip markers removed, and the `pytest` import that became unused (ruff F401).
- `tests/unit/test_planner_leftovers.py` (new): unit cases from the plan. Kept in a new file rather than `test_planner.py`.
- `tests/integration/test_plan_leftovers.py` (new): stored rows and note rules.
- `tests/integration/test_planner_performance.py`: added a `same_meal` case, 500 recipes with servings 4 and `people=2`.
- `factory/backlog/acceptance.toml`: AT-004 `enabled = true`.

## Validation Evidence

- `factory/validate all`: first run failed lint (B905 `zip()` without `strict=` in the repository, unused `pytest` import in the acceptance file). Both fixed.
- `factory/validate all` (second run): PASS 3/3.
  - lint: pass.
  - typecheck: pass, 90 source files.
  - test: 455 passed, 38 skipped (contract tests skip without `MEALIE_TEST_URL`).
- T005 and T006 tests pass without edits.
- `factory-verify headings build.md` gave the headings used here: Summary, Files Changed, Validation Evidence, Acceptance Tests Enabled.

## Acceptance Tests Enabled

- AT-004 (`tests/acceptance/test_f05_leftovers.py`): six tests, all pass. `enabled = true` in `factory/backlog/acceptance.toml`.

## Assumptions and follow-ups

- The unit tests are in a new file, not appended to `test_planner.py`.
- Save (T009) should write leftover rows as note entries titled "Leftovers: <recipe_name>" and keep them out of the shopping list.
- Notes come from the cached library, so a recipe removed from the cache shows no note.
