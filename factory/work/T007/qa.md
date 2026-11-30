# T007 QA: Leftovers

Run: RUN-2026-11-30-T007-QA. Base commit: cffea54. Reproduced: `factory/validate all` passes (lint, typecheck, 455 passed, 38 skipped; contract tests skip without `MEALIE_TEST_URL`).

## Verdict

Pass With Minor Issues

## Acceptance Criteria Review

1. AT-004 markers removed: met. The acceptance diff deletes only the six `@pytest.mark.skip` lines and the `pytest` import that became unused (ruff F401). No assertion changed. All six tests pass, and `acceptance.toml` has AT-004 `enabled = true`.
2. `next_day_lunch` with Monday stew: met. `test_f05_next_day_lunch_takes_monday_dinner_leftovers` and unit test `test_next_day_lunch_feeds_tuesday_lunch`.
3. `same_meal`: met. The acceptance test and the seeded unit test (5 seeds) check the leftover after the cook and a different recipe on the next day.
4. Servings 6 gives one leftover: met. `test_f05_surplus_portions_are_dropped` and `test_surplus_portions_give_one_leftover_slot`. `leftover_portions(s, p) >= p` is the only test, so surplus is never reused.
5. `none`: met. The acceptance test and `test_none_mode_never_makes_leftovers`. `_target_indices` returns -1 for every slot in this mode.
6. Servings below people shows the note; missing or 0 servings gives none: met. `serving_note` and the template's `slot-note` element. Covered by the acceptance test, the unit helper test and `test_note_only_for_servings_between_zero_and_people`.
7. Unit coverage: met. `tests/unit/test_planner_leftovers.py` covers PRD examples, surplus, boundaries (3, 4, None, 0, 2), last day, missing target meal, already-decided target, not-a-cook, and the empties count. One assertion is weak (Issue 1).
8. `next_day_lunch` without lunch is refused: no code was added, as planned, and the T004 test still passes.
9. T005 and T006 tests pass without edits: met. The diff touches no T005 or T006 test file except `test_planner_performance.py`, where a `same_meal` case was added. This is the plan's own extension.

The stored rows match the plan: `kind="leftover"`, source recipe id and name, and `leftover_of_slot_id` set through a flush. `test_leftover_rows_store_kind_source_recipe_and_link` checks them against a real temp SQLite.

## Correctness Pass Findings

1. `planner.py:126`, leftover forced and a normal cook never tried in the target slot: rejected. A leftover adds no keys and no empties, so it never costs more than a cook in that slot. The plan's design says to claim the target. The alternative of not choosing the big recipe is still searched. Not a defect.
2. `planning.py:124`, note computed at read time from the cache: confirmed as a limitation, non-blocking. The plan records this decision. A recipe dropped from the cache shows no note, and the plan accepts that.
3. `repositories.py:107`, leftover rows keep the recipe id with `PENDING`: rejected as a defect now. No save service exists yet, so nothing can push them to Mealie. Rows carry `kind="leftover"`, and the build record and the decisions file tell T009 to write them as note entries and exclude them from history. Recorded in `factory/decisions.md`. Non-blocking.
4. `test_planner_leftovers.py:160` (the finding's line number is stale; the assertion is at line 166), assertion that cannot fail: confirmed, Issue 1. Low.
5. `plan_grid.html:18`, hard-coded text, no testid on the leftover cell, no `data-recipe-id` for leftovers: partly rejected. The "Leftovers: " wording is the PRD's text. The leftover cell already has `slot-<date>-<meal>` and `data-kind="leftover"`, which is what the design standard lists. The omission of `data-recipe-id` on leftover slots is the plan's stated design. Recorded as a non-blocking spec question in `factory/decisions.md`.

## Issues

1. Low, non-blocking. `tests/unit/test_planner_leftovers.py:166`: `assert _kinds(outcome)[:2] == [RECIPE, LEFTOVER] or outcome.empties >= 1` is vacuous. If the first part is false and `empties >= 1`, it still passes. The next line (`empties == count(EMPTY)`) is real, and other tests cover leftover placement, so this does not block.
2. Low, non-blocking. The serving note disappears if the recipe leaves the library cache. This is a recorded plan decision, and the note is cosmetic.

### Follow-ups

Candidate follow-up task: tighten `test_empties_do_not_count_leftover_slots` (assert the exact kinds for a fixed seed and drop the `or`). When T009 is planned, require it to write leftover rows as "Leftovers: <name>" note entries, skip the shopping list, and keep them out of the last-cooked history.

## Test Coverage Review

- Every criterion has a test that fails without the change: the acceptance tests need the leftover logic, the unit tests call the new `plan_meals` arguments, and the integration tests check stored rows and notes.
- Contract tests were not run, as no `MEALIE_TEST_URL` exists. T007 adds no `MealieClient` method, so no criterion depends on them.
- Performance: a `same_meal` case with 500 recipes, servings 4 and `people=2` was added and passes inside the 10 s budget.
- Earlier acceptance contracts: the only edit to an earlier test file is the T007 acceptance file's marker removal. No active assertion was weakened.
