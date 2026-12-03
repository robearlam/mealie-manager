# T054 QA — Best reuse in a complete search

Task: T054. Run: RUN-2026-12-03-T054-QA. Base: 98daebd. Reviewed: 06e2df5.

## Verdict

Pass

## Acceptance Criteria Review

Task criteria, reconciled with the six plan criteria. `factory/validate all` was run in this review:
PASS (3/3), with 1755 tests passed, 18 skipped and 12 deselected.

| Criterion | Result | Evidence |
|---|---|---|
| AT-042 enabled and passing (plan 1) | Met | The only change to `test_f41_best_reuse.py` is the removed skip line, so the assertions are unchanged. All 8 seeds are in the parametrize list. `acceptance.toml` has `enabled = true`. It runs in the passing suite. |
| Bound total uses library-wide weights (plan 2) | Met | `_library` in `domain/planner.py` sums `weights[name]`, where `weights = name_weights(resolved)` covers every recipe given to the call. `resolve` has already removed staples. `_Library.weight`, which scores the gain, comes from the same mapping. |
| 3,000 seeded cases match a brute force (plan 3) | Met | `tests/unit/test_planner_bound.py` passes in the suite. See Test Coverage Review. |
| Performance tests pass; seeded tests not weakened (plan 4, 5) | Met | The suite passes. The diff edits no existing test apart from the AT-042 skip line. |
| `factory/validate all` passes (plan 6) | Met | Reproduced as above. |

Contract tests were skipped because `MEALIE_TEST_URL` is not set. No criterion depends on them.
The task names no mockup, so no screen comparison applies.

Not run here: the "fails before the fix" part of plan criterion 3, because it needs the source
reverted. It rests on the build record (case 80: planner reuse 6, brute force 8). This agrees with
the code: the old total summed each recipe's own weights, which can be lower than the weights
`_gain` adds.

Design and standards:

- The change matches the plan and ADR-019 "Upper bound". `slot_bound`, `suffix` and
  `claimed_bound` all derive from `totals`. A cooked slot's gain is a subset of its recipe's names
  at the same weights, so it cannot exceed that total.
- Weighting, staples, search order, search space and budgets are unchanged.
- `domain/` stays pure. There are no changes to routes, data model or integrations.
- The diff touches nothing under `.github/`.

## Correctness Pass Findings

The correctness pass reported no findings, so there is nothing to confirm or reject.

Carry-forward (the looser bound on large labelled libraries is unmeasured): true, and not a defect
of this task. ADR-019 Consequences and the plan's Risks accept that such libraries may stop on a
budget more often (`exhaustive=false`), and the task puts budgets out of scope. With no labels every
weight is 1, so the totals, and unlabelled behaviour, are the same as before. This review did not
measure the labelled case either.

## Issues

None, blocking or non-blocking.

Follow-ups: no candidate task is required. If the budget cost on labelled libraries matters, a
measurement with a large labelled library would show how often the search stops early.

## Test Coverage Review

- AT-042 covers the reported failure through the HTTP routes across 8 seeds.
- The brute-force test compares `(empties, avoided, reuse)` with the minimum over an unpruned walk,
  checks that the returned assignment is one of those leaves, and requires `exhaustive` in every
  case, so no case passes by being skipped.
- The walk uses only public helpers and nothing from `_Search`. It applies the same space as
  ADR-019: claimed slots are leftovers, and a slot is empty only when no recipe is allowed.
- The generator varies merged and perishable labels, leftover mode, servings, avoided recipes, the
  no-repeat window, history, meal fit and multi-meal shapes.
- Staples are empty in the generator. The fix does not change staple handling, which `resolve`
  applies before both the weights and the totals.
- The single looping test exceeds the 50 ms unit guideline (0.35 s in the build record). This is a
  recorded plan decision.
