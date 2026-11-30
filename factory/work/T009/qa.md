# T009 QA Review: Save plan to Mealie

Run: RUN-2026-11-30-T009-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test pass (495 passed, 36 skipped; the 4 contract tests skip without `MEALIE_TEST_URL`). No blocking issues. Six non-blocking issues are listed below, plus one spec question.

Not run: the three new contract tests in `tests/contract/test_mealie_save.py`. Criterion 10's "contract tests exist and clean up" is confirmed by reading the code only. The real Mealie path and payload for add-recipe-to-list (see Issue 7) are unverified.

## Acceptance Criteria Review

1. Pass. The only change to the AT-005 and AT-006 files is the removal of the skip markers and the now-unused `pytest` import (ruff F401). No assertion changed. `acceptance.toml` has `enabled = true` for both. The 5 tests pass.
2. Pass. `test_f10_saving_writes_entries_and_a_shopping_list` checks 5 dinner entries and the en-dash list name. Each recipe is added once (`cooked` is deduplicated in `save.py:104`).
3. Pass. `save.py:57-59` writes `title` "Leftovers: <name>" with no `recipeId`. The client sends no `recipeId` for notes. `test_leftover_entry_is_a_note_without_a_recipe_id` covers the request body. Only cooked slots add recipes to the list.
4. Pass. `_writable` skips empty slots, which stay `pending`. `test_empty_slot_makes_no_entry_and_stays_pending` covers it, and the fake returns 404 for an unknown `recipeId`.
5. Pass. The loop catches `MealieError` per slot and continues. Status is `partial` when any slot or the list step fails, otherwise `saved`. No delete call exists. Covered by `test_partial_failure_is_stored_and_shown_on_get` and `test_all_good_saves_mark_the_plan_saved`.
6. Pass. `set_slot_result` commits after each slot, and GET shows the persisted results (test at line 96).
7. Pass. `already_saved` is computed before the status changes. The first save shows no warning, and the second shows it and makes a second list (`test_second_save_warns_and_makes_a_second_list`).
8. Pass. Tests cover not connected, an unknown plan (404) and an unauthenticated request (redirect).
9. Pass. `test_creating_and_viewing_a_plan_never_write_to_mealie` and `test_save_writes_only_to_the_three_save_endpoints`.
10. Partial. The fake handlers and `fail_mealplan_on` are tested. Contract tests exist but did not run (see Verdict). The design standard's testid vocabulary was not updated (see Issue 8).

## Correctness Pass Findings

1. `save.py:90`, re-save re-POSTs already-saved slots. Confirmed as behaviour, but it is not a defect. The plan's Risks section and Decisions say a second save "duplicates entries, which is already the specified behaviour", and criterion 7 requires "still saves and makes a second list". The PRD does not mention re-saving. This is a spec question: non-blocking, and I recorded my resolution in `factory/decisions.md`. The reviewer's scenario (a retry after one failed slot duplicates the 6 good entries) is a real usability gap, and it is in the follow-up task.
2. `plan_grid.html:32`, no double-submit guard. Confirmed. It is non-blocking because it is an edge case outside normal use, and a double-click only creates the duplicates that criterion 7 already accepts for a re-save. See Issue 2.
3. `save.py:99`, an empty list is created when no recipe saved. Confirmed, but the plan didn't specify it. The plan only covers "no writable slots". Non-blocking: it happens only when every cooked-slot write fails or the plan has only leftovers. See Issue 3.
4. `save.py:36`, a leftover without `mealie_recipe_id` is dropped and `MISSING_NAME` is unreachable for that case. Confirmed in the code. Planner leftovers carry the source recipe's id, so it is unlikely in normal use. Non-blocking, Low. See Issue 4.
5. `save.py:87`, a non-`MealieError` exception aborts mid-save. Confirmed, but the plan decides "catch `MealieError` only (never `Exception`)" and commits per slot so the state stays honest. Not a defect. It is recorded as a Low note only.
6. `save.py:53`, unused `clock`. Confirmed. The plan's signature includes `clock=None`. Non-blocking cleanup. See Issue 6.

## Issues

All non-blocking.

1. Medium. Re-save duplicates every writable slot, including those already `saved`. Spec question: the plan and criterion 7 accept it, so it does not block. It makes "retry after partial failure" create duplicates. See Follow-ups.
2. Medium. No double-submit guard on the Save button (no `hx-disabled-elt` or `hx-sync`) and no server-side guard. It does not block because it is an edge case.
3. Low. `save.py:99`: the list is created and left empty when no cooked slot saved (all failed, or leftovers only). It does not block because the result is a harmless empty list and the plan is marked `partial` when slots fail.
4. Low. `_writable` requires `mealie_recipe_id` for leftover slots, so `MISSING_NAME` is reachable only for a leftover with an id but no name. A leftover with a name but no id is silently skipped and never reported. This is a small deviation from the plan, outside normal use.
5. Low. A non-`MealieError` exception mid-save leaves the plan `draft` with earlier slots `saved`. Per-slot commits keep the state honest, and the plan chose this.
6. Low. `SaveService` stores an unused `clock`. Cleanup.
7. Low (risk carried from plan and build). The add-recipe path `.../lists/{id}/recipe/{recipe_id}` differs from ADR-005's `.../lists/{id}/recipe` and has not been checked against a real Mealie. The plan accepted this risk, and the contract test will catch it. It does not block, because the fake and unit tests agree with the plan's design. Someone must run the contract tests with `MEALIE_TEST_URL` before relying on the real list step, and update ADR-005 or the client to match.
8. Low. `save-status` and `save-warning` are missing from `factory/standards/design-standard.md`. The file is protected from the Build agent. The tests don't depend on the file, so this is a follow-up, not a block.

### Follow-ups

Candidate task: make save idempotent and safer to repeat.
- On re-save, skip slots already `saved`, or retry only `failed` ones. This would resolve Issue 1 and needs a spec decision.
- Add `hx-disabled-elt="find button"` on the save form, plus a server-side guard against concurrent saves (Issue 2).
- Skip creating the list when `cooked` is empty (Issue 3).
- Fix `_writable` so a leftover needs a name, not a recipe id, and report a skipped leftover (Issue 4).
- Drop the unused `clock` (Issue 6).
- Add the two testids to `design-standard.md` (Issue 8).
- Run the contract tests against the pinned Mealie and reconcile ADR-005 (Issue 7).

## Test Coverage Review

- Each criterion has a test that would fail without the change (see the review of each criterion above). The acceptance tests are unchanged apart from the marker removal.
- Unit tests cover the client's request bodies, error mapping and no-retry on POST, the fake's new handlers, and the list-name helper (en dash).
- Integration tests cover the failure paths: list-create failure, list-add failure, and an auth failure on every entry (all slots failed, status `partial`).
- Gaps: no test for double-submit, re-saving after a partial save, or a plan whose cooked slots all fail (the empty-list case). Contract tests did not run.
