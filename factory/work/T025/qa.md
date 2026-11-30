# T025 QA Review: Planner cut-off surfacing

Run: RUN-2026-11-30-T025-QA. Base 4ba9fb2, HEAD d76f3fc.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test pass (570 passed, 36 skipped). No blocking issues.

## Acceptance Criteria Review

1. Pass. `test_cut_short_plan_shows_the_message_on_create_and_reload` patches `services.planning.MAX_NODES` to 1 and checks the exact text, `role="status"`, the reload, and stored `exhaustive == False`. The template and `PLAN_APPROXIMATE` match the criterion.
2. Pass. `test_exhaustive_plan_has_no_message_on_create_or_reload` checks create and reload, and the stored flag is true.
3. Pass. `test_regenerate_reevaluates_the_flag` covers both directions and reloads. `regenerate` calls `set_exhaustive`.
4. Pass. Revision `0002` (down_revision `0001`) adds the column with `server_default=sa.true()`. `test_existing_plans_read_as_exhaustive_after_0002` inserts a row at `0001`, migrates, and asserts `exhaustive == 1` and version `0002`. `EXPECTED` and the model-vs-migration comparison test still pass.
5. Pass. `plan_meals` calls `staple_set` first, and `PlanService` no longer imports it. `test_raw_and_normalised_staples_give_the_same_outcome` and the changed multiword test compare whole `PlanOutcome`s.
6. Pass. The test asserts `[RECIPE, LEFTOVER, EMPTY]` and `empties == 1`, with no `or`. The seed 0-5 sweep was not run (see Test Coverage Review).
7. Pass. `test_zero_empties_beats_fewer_ingredients_with_leftovers` is parametrised over seeds 0-4 and asserts `(0, 5)`, the allowed kind orders, and that `Big` is cooked.
8. Pass. `test_staple_set_normalises` is in `test_ingredients.py` and gone from `test_planner.py`.
9. Pass. The performance tests are unedited and passed in the full run.
10. Pass. No acceptance test file is in the diff. `factory/validate all` passes.

## Correctness Pass Findings

1. Banner stays after manual edits (`services/planning.py:213`): confirmed as behaviour, and it is a spec question, not a defect. Plan criterion 3 and the Decisions section say swap and clear keep the stored flag, and no criterion requires clearing it. Non-blocking. Recorded in `factory/decisions.md`.
2. `max_nodes=MAX_NODES` is passed only as a test seam (`services/planning.py:113`): confirmed as a design choice the plan made, with a comment naming it. It is not a silent failure. If the seam were removed, the three cut-off route tests would fail on the `plan-approximate` assertion rather than pass vacuously. Low, non-blocking.
3. The cut-off also depends on wall-clock time (`domain/planner.py:98`), which is pre-existing: confirmed, but the new tests are not exposed to it. The positive tests force the cut-off by node count, and the first dive is exempt from budgets. The negative tests use a 1-recipe, 1-day library with very few nodes, so they stay exhaustive unless the host stalls for the whole 5 s `MAX_SECONDS`, and the first dive makes that case nearly impossible. Pre-existing, non-blocking.

## Issues

No blocking issues.

- Low, non-blocking: the banner persists after hand edits that make the plan no longer a "search result". This is a spec question and is already decided. See Correctness Pass finding 1.
- Low, non-blocking: `plan-approximate` is not in the design standard's testid vocabulary. The file is protected, so a human must add it. No test reads the standard.
- Low, non-blocking: the `MAX_NODES` seam works because `_generate` reads the module name at call time. A refactor to a default argument would break it, but the tests would fail loudly. The code comment documents it.

## Test Coverage Review

- Each criterion has a test that fails without the change: the route tests assert the new element and stored flag, the migration test asserts the column and default, and the unit tests assert whole-outcome equality and exact kinds.
- The earlier acceptance and performance tests are untouched. In `test_planner.py`, `test_multiword_staple_is_ignored` kept its `distinct == 1` assertion and gained one. No active assertion was weakened.
- Not run: the seed 0-5 sweep of `test_empties_do_not_count_leftover_slots`. I have no ad-hoc runner, and the test is not parametrised. The test passes at its fixed seed. With one recipe, the `free` list has one element, so `rng.shuffle` cannot change the result and the outcome is seed-independent by inspection of `_Search.run`. Criterion 6 relies on the fixed seed only, so it is not counted as unproven.

## Follow-ups

Candidate task, optional: add `plan-approximate` to the design standard's testid vocabulary (human edit), and decide whether hand edits should clear or relabel the approximate banner.
