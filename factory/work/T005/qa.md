# T005 QA Review: Planner with shared ingredients

Run: RUN-2026-11-30-T005-QA. Base 98a8096, HEAD c10d269.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint PASS, typecheck PASS, test PASS (325 passed, 52 skipped; contract tests skipped because `MEALIE_TEST_URL` is unset). No acceptance criterion depends on the contract tests. No blocking issues.

## Acceptance Criteria Review

1. AT-003: Met. The five skip lines are removed from `tests/acceptance/test_f04_shared_ingredients.py` and nothing else in that file changed (diff checked). `acceptance.toml` AT-003 is set to `enabled = true`. All pass.
2. Slot rendering: Met. `PlanRepository.add` writes `kind`, `mealie_recipe_id` and `recipe_name`. `test_plan_page_shows_recipe_slots_and_empty_slots` checks `data-kind`, `data-recipe-id`, the text, the empty text and the stored rows.
3. Minimise (empties, distinct), staples removed: Met. `planner.py` prunes on the lexicographic pair, and staples are filtered when keys are indexed. The unit tests assert distinct = 5 and 7.
4. At most one slot per recipe, and empties only when recipes run out: Met. `used[]` plus the `if not free` branch. Unit tests cover surplus slots and an empty library.
5. Staples from settings, normalised: Met. `staple_set` is used in `PlanService.create`. The integration test `test_changed_staples_change_the_plan` uses `"W2 "` and passes.
6. Seed determinism: Met. Recipes are sorted by id, and a test shows the same seed gives the same outcome with the library reversed. A brute-force test shows every seed in `range(20)` returns an optimum, and more than one distinct outcome appears.
7. Budgets: Met. 200 000 nodes or 5 s on an injectable monotonic clock. The first dive is exempt. Unit tests cover both budgets.
8. Performance: Met. 500 recipes and 21 slots finish in under 10 s (the full suite ran in about 10 s). See Issue 5 on its use of the real clock.
9. Purity: Met. `planner.py` imports only stdlib and domain modules. Randomness is `random.Random(seed)` only. `time.monotonic` is a default argument.
10. Existing tests updated and validate passes: Met.

## Correctness Pass Findings

1. Wall-clock cutoff makes the same seed give different plans on large libraries. Confirmed as a behaviour, but not a defect. Criterion 7 and ADR-006 require a 5 s monotonic budget. The effect is limited to libraries too large for an exhaustive search. Under the node budget alone the result is deterministic for the same seed and input. Classified as a spec question, non-blocking (Issue 1), resolution in `factory/decisions.md`.
2. Per-node cost of rebuilding and sorting the free list, and a bound that ignores the remaining slots. Confirmed as an efficiency issue. The per-node cost is real (`planner.py:87-92`). The time check runs on every `_step`, so a run is bounded at about 5 s plus one node. The plan always has the greedy first dive as a floor, and criterion 8 passes. Non-blocking (Issue 2).
3. `PlanOutcome.exhaustive`, `distinct` and `nodes` are dropped by the service. Confirmed. The plan and the PRD define no UI for "approximate", so this is not a defect. Non-blocking (Issue 3).
4. `plan_meals` relies on normalised staples. Confirmed, but the only caller (`PlanService.create`) runs `staple_set` first, and the docstring and plan describe that contract. Non-blocking (Issue 4).
5. The performance test uses the real clock. Confirmed. This contradicts the AGENTS.md rule, but the testing standard and plan criterion 8 explicitly require "wall clock, generous margin". Spec question, non-blocking (Issue 5), resolution in `factory/decisions.md`.

## Issues

All non-blocking.

1. Low. Time budget makes large-library plans non-reproducible. It follows the ADR and criterion 7, and small libraries finish exhaustively, so PRD determinism holds. Not blocking because it contradicts no criterion. Spec question recorded.
2. Medium. Per-node cost is O(R log R) and the bound ignores the remaining slots, so a 500-recipe plan uses the full 5 s. Not blocking because the plan accepts it as a risk, the test passes and the result is never worse than greedy. Fix candidate: pre-sort candidates once per depth, or add a lower bound that counts the remaining slots.
3. Low. The service discards `exhaustive`, `distinct` and `nodes`, so the user cannot tell that a plan is approximate. Not blocking because no criterion asks for it.
4. Low. `plan_meals` does not normalise `staples` itself. Not blocking because the one caller normalises. Normalising at the planner boundary would make the contract harder to break.
5. Low. The performance test asserts a real-clock bound. Not blocking because the testing standard mandates it, and the margin is 5 s. Spec question recorded.
6. Low. The "fewer empties beat fewer ingredients" test is weak, as the build notes say. Empties only occur when recipes run out, so the test cannot fail for a wrong ordering of the two objectives. Not blocking because the criterion holds by construction.
7. Low. The `staple_set` tests sit in `test_planner.py`, not `test_ingredients.py` as planned. Cosmetic.

## Test Coverage Review

- Every criterion has a test that would fail without the change: AT-003 (criterion 1), the route tests (2, 5), the unit tests (3, 4, 6, 7) and the performance test (8). Criterion 9 is covered by review. Criterion 10 is covered by validate.
- Gaps: no test checks the ordering of (empties, distinct) in a case that could differ (Issue 6). The service does not inject the monotonic clock, so budgets are tested only at planner level, as the plan intended.
- Contract: T005 adds no Mealie method and no contract test. The existing contract tests skip without `MEALIE_TEST_URL`. Nothing in this task depends on them.
- Earlier acceptance tests: only the five skip lines of the F04 file were deleted. The `test_plan_routes.py` change replaces the all-empty assertion the plan said was a placeholder. No active assertion was weakened.

## Follow-ups

Candidate task: planner efficiency and surfacing. Cache candidate ordering per depth, or add a remaining-slots lower bound (Issue 2). Show "approximate plan" when `exhaustive` is false (Issue 3). Normalise staples inside `plan_meals` (Issue 4). Add a test where empties and distinct pull in different directions (Issue 6).
