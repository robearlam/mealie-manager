# QA Review — T037: Regenerate gives a different plan

Run: RUN-2026-12-01-T037-QA

## Verdict

Pass With Minor Issues

No blocking issue. The orchestrator's `factory/validate all` on HEAD passed (1423 passed, 33 skipped). I did not rerun it. Build's own record admits its last full test run was before a one-line format fix, so I rely on the orchestrator's run. `factory-verify headings qa-review.md` gave the five headings used here.

## Acceptance Criteria Review

- `plan_meals(avoid_recipe_ids=...)` with default empty: done (`planner.py`). The order is fewest empties, then fewest avoided cooked slots, then reuse, then seeded order. `best` is `(empties, avoided, reuse)`. `_not_better` compares the `(empties, avoided)` pair first. The leaf comparison is lexicographic. Leftover slots never add to the avoided count because `_step` only counts `index >= 0`.
- Unit examples (4 recipes/3 slots/avoid 3; 6/3/avoid 3; 3/3/avoid all; avoidance beats reuse; reuse decides among equal avoidance; empty set equals today's output for the same seed; variety and meal fit still exclude): all present in `tests/unit/test_planner.py`, plus a brute-force lexicographic optimum test over 12 seeds.
- `PlanService.regenerate` builds the avoid set from `recipe`-kind rows with a `mealie_recipe_id`, read before the slots are replaced. `create` passes none. No migration is needed, so pre-upgrade plans work. Test: `test_regenerate_uses_the_other_recipes_when_there_are_enough` regenerates twice and checks the sets are disjoint.
- New seed, classification first, `classification_failed`, and discovery rerun are unchanged code paths, and the existing tests for them stay green.
- AT-026: the diff of `test_f25_regenerate.py` removes the four `@pytest.mark.skip` lines and nothing else. `acceptance.toml` has AT-026 `enabled = true`. The tests pass in the orchestrator's full run.
- Contract check: no earlier acceptance file was touched apart from the F25 file above. No `.github/workflows` change. No UI change, so no screens check.
- The 500-recipe performance test passes (reported by Build and covered by the full run).

## Correctness Pass Findings

1. `planner.py:183`, `break` became `continue`: **Confirmed as a minor inefficiency, Low or Medium, non-blocking; the failure scenario is not demonstrated.**
   - The `continue` is required for correctness. After the sort by `(avoided, -gain)`, a later avoided group can still beat the best, so the old `break` would be wrong.
   - The per-node cost was already O(free), because `gains` is computed for every free candidate before the loop. So `continue` adds a comparison per candidate but no new asymptotic work.
   - Truncation at `max_nodes` or `max_seconds` falls back to a valid non-exhaustive plan, and `exhaustive=False` is reported. This is by design (C5).
   - The suggested fix is sound and cheap: inside each avoided group, `break` once a candidate is not better, since later candidates in the group have lower gain and the same avoided flag. It is an optimisation, not a defect. It does not block because the 500-recipe test passes and no acceptance criterion depends on large avoid sets.
2. `planning.py:202`, the avoid set includes manually swapped slots: **Rejected as a defect.**
   - C6 and ADR-012 say to prefer recipes not in the plan being replaced. A recipe the user swapped in is cooked in that plan, so it belongs in the set.
   - Leftover slots add nothing because their source cooked slot is already in the set.
   - The docstring gap is **confirmed as a Low nit**: `regenerate` does not mention avoidance. `_generate` does.
   - The missing service-level tests for leftovers on and for a swapped slot are noted as a coverage gap below. Non-blocking.
3. `planner.py:57`, `PlanOutcome.avoided` is read only by tests: **Rejected.** The plan and decisions add it deliberately so tests can assert the count. It is last and defaulted, so it is harmless.

## Issues

Blocking: none.

Non-blocking:

1. Low (Medium at most): the candidate loop does not stop early inside an avoided group (finding 1). Candidate fix: replace `continue` with a group-aware `break`. It does not block because the search is bounded by node and time budgets, the performance test passes, and the cost per node is unchanged in order.
2. Low: the `PlanService.regenerate` docstring does not mention the avoid set. It does not block because it is documentation only.
3. Low: there is no service-level test for regenerate with leftovers on or with a manually swapped slot. It does not block because the behaviour follows from the same slot-row query, and the planner's own tests cover the objective.
4. Low: the plan asked for a test that inserts a pre-upgrade plan through the repository. The test that was added regenerates a normally created plan. This is equivalent, since no new columns exist. It does not block.
5. Low: Build's record says the last full test run predates a one-line format fix. The orchestrator's run on HEAD covers this, so there is no residual risk.

No spec questions arise, so nothing is added to `factory/decisions.md`.

## Test Coverage Review

- Eight new planner unit tests cover each stated example. The brute-force test checks `(avoided, -reuse)` against the true optimum across 12 seeds. Each would fail if the avoid ordering were removed.
- The integration test checks that two regenerates produce disjoint recipe sets when enough other recipes exist.
- The four AT-026 acceptance tests, including seeds 1 to 3, drive the whole route stack.
- Gaps: no large-avoid-set performance test, and no regenerate test with leftovers on or with a swapped slot (see Issues 1 and 3).

## Follow-ups

Candidate task: "Regenerate polish". Three parts:
- Add a group-aware early `break` in the planner's candidate loop, with a performance test using a 500-recipe library and a 20-recipe avoid set.
- Document avoidance in the `regenerate` docstring.
- Add service-level tests for regenerate with leftovers on and with a manually swapped slot.
