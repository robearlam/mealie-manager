# T008 QA Review — Plan editing

Run: RUN-2026-11-30-T008-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test all pass (541 passed, 36 skipped). The skips are other tasks' pending acceptance tests and the contract tests that need `MEALIE_TEST_URL`. No criterion depends on an unrun check. The only issues are non-blocking.

## Acceptance Criteria Review

1. Options: met. `PlanEditService._allowed` uses `swap_options` over the cached library, with history plus the plan's other `recipe` slots, excluding the slot's own recipe, sorted by name. Leftover slots are not counted as cooks. Tests: `test_options_list_only_allowed_recipes`, `test_options_say_when_nothing_is_allowed`, and the unit tests in `test_variety_swap.py`.
2. Swap: met. An allowed id returns 200 with the section (partial for HTMX, full page otherwise). A disallowed, unknown or own recipe returns 422 with `SWAP_NOT_ALLOWED` in `edit-status` and changes nothing. Tests: `test_swap_renders_partial_for_htmx_and_full_page_otherwise`, `test_disallowed_unknown_and_own_recipe_are_422_and_change_nothing`.
3. Clear: met (`apply_clear`, `test_clear_empties_the_slot`).
4. Leftover recompute: met. A leftover whose source is gone becomes empty, and only the edited slot may claim an empty target. Tests: `test_clearing_the_source_empties_the_leftover`, `test_swapping_the_source_to_a_small_recipe_empties_the_leftover`, `test_swapping_the_source_to_another_big_recipe_moves_the_leftover`, `test_clearing_a_leftover_keeps_its_source`, plus `test_edits.py`.
5. Regenerate: met. The new seed differs from the old one, an explicit `seed` is stored, and a bad seed is ignored (`_seed_or_none`, the same rule as `PlanForm._parse_seed`). Tests: `test_regenerate_changes_the_seed_and_keeps_the_request`, `test_regenerate_stores_an_explicit_seed_and_ignores_a_bad_one`.
6. Save-status reset and plan status unchanged: met. `apply_states` resets changed rows to `pending`, and no code touches `plan.status`. Test: `test_edits_after_a_save_reset_only_the_changed_slots`.
7. 404 and auth: met. Tests: `test_unknown_plan_slot_or_foreign_slot_is_404`, `test_regenerate_unknown_plan_is_404`, `test_unauthenticated_requests_redirect_to_login`.
8. Mealie errors: met. Each handler catches `MealieError` and returns 200 with `user_message`. Regenerate without a connection shows `MEALIE_NOT_CONNECTED`. Options and swap work from the cache without a connection. Tests: `test_mealie_errors_show_their_message_and_change_nothing`, `test_regenerate_without_a_connection_shows_the_message_and_keeps_the_plan`, `test_options_and_swap_work_without_a_saved_connection`.
9. `factory/validate all`: reproduced and passing.

Plan fidelity: the design matches the plan. Services, routes and domain are layered correctly, and there is no Mealie write and no schema change. Tests that existed before this task (`tests/acceptance`, `test_plan_routes.py`, `test_save_plan.py`, `test_plan_leftovers.py`) have an empty diff, so no active assertion was weakened. No acceptance skip marker was changed, which matches "Acceptance tests: None".

## Correctness Pass Findings

1. pages.py `swap_slot`, 422 on a rejected swap, "htmx 2 does not swap 4xx": rejected. `base.html:8` sets an `htmx-config` meta with a `responseHandling` entry `{"code":"422","swap":true,"error":false}` placed before the `[45]..` rule. A 422 partial is therefore swapped in and `edit-status` is shown. This is the app-wide convention for validation failures, and the design standard says "Validation failure → 422 re-render". The line number in the finding does not match; the code is at `pages.py:252`.
2. `_seed_or_none` silently ignores an invalid seed: rejected. Criterion 5 says "an unparseable value is ignored as on `POST /plans`". `PlanForm._parse_seed` in `web/forms.py:126-133` applies the same rule: non-integer, negative or `>= MAX_SEED` becomes None. The behaviour is specified and consistent. The seed is a test hook, not a user-facing field.
3. Regenerate leaves plan status unchanged: rejected as a defect. This is criterion 6 and a recorded plan decision ("Regenerate on a saved plan ... resets every slot to `pending`, keeping `status`"). It does not contradict a criterion. It does link to the T009 re-save spec question, which is already recorded.
4. `_allowed` calls `history_for` on every options and swap request, so swap fails when Mealie is down while clear works offline: rejected as a defect. Criterion 8 requires `MealieError` during history reading in options and swap to respond 200 with `user_message` and change nothing. Both handlers do this. `history_for` makes no request when `no_repeat_days` is 0 or there is no connection. Clear never needs history. The difference is intended. One accuracy point: the plan's Decisions say options and swap are "offline-tolerant", but the history read is a live request. The tolerance covers a missing connection and a cached library, not a Mealie outage.

## Issues

No blocking issues.

- Low, non-blocking: the six new testids (`swap-<date>-<meal>`, `clear-<date>-<meal>`, `slot-options`, `option-<recipe_id>`, `regenerate`, `edit-status`) are not in `factory/standards/design-standard.md`. The file is protected from Build, and no test reads the standard. A human or follow-up should add them next to `save-status` and `save-warning`.
- Low, non-blocking: a spec question, not a defect. Editing a saved plan and re-saving writes a second Mealie entry for each saved slot. This is the T009 spec question, which T008 inherits and the plan documents. A product decision is needed. Recorded in `factory/decisions.md`.
- Low, non-blocking: `plan_grid.html` options lists are unpaginated. The plan accepts this for libraries of about 500 recipes.
- Low, non-blocking: `swap` calls `self._plans.slots(plan.id)` several times (`_allowed`, `_states`). This is harmless redundancy on small plans.

## Test Coverage Review

- Every criterion has a test that would fail without the change (see the criterion mapping above).
- The domain rules have unit tests: `tests/unit/test_variety_swap.py` for `swap_allowed` and `swap_options`, and `tests/unit/test_edits.py` for the leftover recompute.
- The integration tests use `FakeMealie`, explicit seeds and the fixtures from the testing standard. They include the 422 route test, the unauthenticated redirects for all four routes, and the T009 interaction.
- No new `MealieClient` method was added, so there is no new fake handler or contract test. No browser test is required.
- Nothing could not be run.

## Follow-ups

Candidate follow-up task, one item: add the six T008 testids to `factory/standards/design-standard.md`. Optionally pair this with the product decision on re-saving an edited saved plan (retry or update only changed slots).
