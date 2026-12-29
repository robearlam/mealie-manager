# QA Review — T090: Plan around meals already in Mealie

Task: T090
Run: RUN-2026-12-29-T090-QA
Date: 2026-12-29
Base: 4058ee260548a86adb6a7126168257ceb6138f7b (head 88a82e5)

## Verdict

Pass With Minor Issues

All ten plan criteria are met. Two of the four issues are the correctness-pass findings: both are real, and both are T091's scope. The other two are a cosmetic point and a small test gap.

## Acceptance Criteria Review

Criteria are numbered as in the plan, which covers the task's five. `factory/validate all` was run for this review: PASS 3/3 (2348 passed, 53 skipped, 12 deselected).

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Checkbox, exact label, ticked on a fresh form, then follows the query or the submitted value | Met | `plan_form.html`, `_form_values` and `create_plan`. `test_the_box_is_ticked_on_a_fresh_form_and_then_follows_the_query` (three cases) and `test_a_rejected_form_keeps_the_box_as_sent` (both states, full page and HTMX). |
| 2 | What counts: library recipe, plan date, not a planned slot; no notes; twice is two; `side` counts | Met | `domain/counted.py`; `tests/unit/test_counted.py` has a case for each rule and for the order. |
| 3 | Counted recipes seed name counts and reuse, never a slot, points, a cook or a leftover | Met | `_Search.__init__` adds only to `reuse` and `counts`. The brute-force test (3000 cases, with and without points) scores points on cooked recipes only and reuse on counted plus cooked. |
| 4 | Blocked fewer than N days before or after; nothing at N = 0; leftovers not blocked | Met | `blocked_days`, used by `free`, `_cap` and the claim heuristic in `PointsBound`. `test_blocked_days_lie_fewer_than_n_days_either_side_of_a_cook`, `test_a_counted_meal_blocks_the_slots_before_and_after_it`, `test_no_repeat_zero_blocks_nothing`. The brute force excludes blocked days by its own date arithmetic and includes leftover slots. |
| 5 | Both values stored; no re-read on view; Regenerate reads again and replaces | Met | Revision `0015`, `PlanRepository.add` and `set_counted_meals`. `test_the_counted_meals_are_stored_and_only_regenerate_reads_them_again` checks the row, the request log and two regenerations. `test_0015_leaves_existing_plans_with_nothing_counted`. |
| 6 | The line under the grid, `1 meal` or `N meals`, nothing when none | Met | `_counted_text` and `plan_grid.html`. Exact text asserted for one and two meals; absence asserted when unticked and when only notes, planned slots or other dates exist. |
| 7 | A failed read fails the run: message shown, no plan stored, Regenerate changes nothing | Met | `counted_for` lets the error propagate and runs before any plan write. Three tests with `no_repeat_days=0`, so only the new read can fail: full page, HTMX run and Regenerate. |
| 8 | Unticked: no extra request, same plan for a seed | Met | `test_only_a_ticked_box_reads_the_plan_dates` checks the exact ranges in four cases. With nothing counted the seeding loop is empty and every blocked set is empty, and the random draws are untouched. The existing planner tests pass with their assertions unchanged. |
| 9 | 14 tap targets, the new one at least 44 px | Met | `test_new_plan_screen_matches_the_layout` at 375 px, which also checks for sideways scroll. |
| 10 | `factory/validate all` passes | Met | Run above. |

AT-083 keeps all its skip markers and its file is unedited, as the plan says. No earlier acceptance test file was touched.

Not run: the Mealie contract tests (`MEALIE_TEST_URL` not set) and the smoke tests. No criterion depends on them: the task reuses the existing `MealieClient.mealplans` unchanged.

The task names no mockup, so `factory/validate screens` was not run. The 375 px screenshot from the browser test was looked at (issue 3). `.github/` is unchanged.

## Correctness Pass Findings

| Finding | Resolution |
|---|---|
| 1. `services/plan_editing.py:95`: Swap ignores stored counted meals, so it can offer and accept a recipe the no-repeat rule blocks | Confirmed by reading: `_allowed` passes only Mealie's history before the plan and the plan's own cooks. Not a T090 defect: the task lists swap options as out of scope, and T091 has the date rule in scope with a test for it. Swap behaves as it did before this task. Non-blocking (issue 1); resolution in the decision log. |
| 2. `services/planning.py:445`: `plan_insights` is not given the counted recipe ids, so chips, `×N` and the shared figure leave them out | Confirmed by reading. Also out of scope here and in scope for T091. "To buy" is meant to ignore counted meals (ADR-032), so that figure is already right. Non-blocking (issue 2); resolution in the decision log. |

Build's note on AT-083 is right, by reading; the skipped tests were not run. `_lunches` plans one day from 2026-12-28 and the counted entry is on 2026-12-29, which is not a plan date, so ADR-032 does not count it. `counted_ingredients_drive_the_choice`, `the_counted_meals_stay_until_regenerate` and `the_web_search_is_asked_to_use_counted_ingredients` cannot pass as written. `no_repeat_off_blocks_nothing` and `save_leaves_the_counted_entry_alone` would pass, but with nothing counted, so they would not prove their point. T091 has to settle this before it enables AT-083. The T090 integration tests cover the choice, Regenerate and save cases with the entry on a plan date.

## Issues

| # | Severity | Blocking | Issue | Why it does not block |
|---|---|---|---|---|
| 1 | Low | No | Swap can place a recipe within the no-repeat window of a counted meal. | Planned split: T091 delivers it. Not a regression. |
| 2 | Low | No | Shared chips and counts do not show the sharing with counted meals that drove the choice. | Planned split: T091 delivers it. |
| 3 | Low | No | At 375 px the new label wraps to two lines and its text sits almost against the option's top and bottom borders, because the option has no vertical padding to spare. | Cosmetic. The text is readable and inside the box, and the target is over 44 px. |
| 4 | Low | No | `test_no_counted_meals_leave_the_plan_and_the_search_unchanged` compares an unknown id with an empty list, both on the new code, so it does not itself compare with the planner before this task. | The unticked path adds nothing to the search, and the existing planner tests cover it. |

### Follow-ups

Issues 1 and 2 are already in T091, together with the AT-083 dates. Issue 3 can go in the same task or the next style change: give `.option` a small vertical padding from the tokens. Issue 4 needs no work.

## Test Coverage Review

- Criteria 1 to 7 and 9 have tests that would fail without the change. For criterion 8, the request test covers the unticked path directly; the same-plan part rests on the existing planner tests (issue 4).
- The brute-force test checks the outcome key and that the chosen assignment is among the best, with counted dates in and around the plan.
- `test_a_blocked_day_lowers_the_bound` covers both the cap and the claim heuristic.
- `test_migrations.py` changed only its head revision (`0014` to `0015`) and the expected columns, and gained the upgrade test.
- The browser test's target count went from 13 to 14, as the task asks.
- The tests use the shared fakes; there is no new stand-in or subclass of an internal interface.
