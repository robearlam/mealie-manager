# T054 Plan — Best reuse in a complete search

Task: T054. Epic: E19. Milestone: M7. Run: RUN-2026-12-03-T054-PLAN.

## Goal

A plan the planner records as complete (`exhaustive=true`) has the highest reuse score its search
space allows, including when AI labels merge raw ingredient names into one name with different
perishable weights (PRD 006 C2, ADR-019 "Upper bound").

Cause: in `src/mealie_manager/domain/planner.py`, `_library` builds `totals` from each recipe's own
`resolve` weights, but `_Search._gain` scores with the library-wide `name_weights`. A recipe that
holds only the plain (non-perishable) key of a name that is perishable elsewhere has a total lower
than the gain it can really add, so `slot_bound` is too low and better branches are pruned.

## Acceptance Criteria

1. AT-042: `tests/acceptance/test_f41_best_reuse.py` has its skip marker removed, is
   `enabled = true` in `factory/backlog/acceptance.toml`, and passes for all 8 seeds (the two
   dinners are r2 and r3, reuse 6). Its assertions are unchanged.
2. The total the bound uses for a recipe is the sum of the library-wide weights
   (`name_weights` over the whole library given to the call) of its resolved non-staple names.
3. A unit test runs 3,000 seeded random small libraries in which labels merge raw names, covering
   leftovers, avoided recipes, the no-repeat window, history and meal fit. In every case the plan
   is complete, its `(empties, avoided, reuse)` equals the brute-force best over the same search
   space, and its slot assignment is a member of that space. The test fails before the fix.
4. Both tests in `tests/integration/test_planner_performance.py` pass unchanged (each under 10 s).
5. No existing test is edited, except removing the AT-042 skip marker.
6. `factory/validate all` passes.

PRD acceptance tests this task turns on: AT-042.

## Design

No UI, HTTP route, data model or integration contract changes.

Domain rule (ADR-019): a name has one weight per planning call, the library maximum; the score and
the bound both use it. `plan_meals`'s signature, `PlanOutcome`, `reuse_score`, `name_weights`,
`resolve`, staples, search order, search space and budgets are all unchanged.

## Approach

One change in `src/mealie_manager/domain/planner.py`, in `_library`, where `weights` is already
computed:

```python
totals=[sum(weights[name] for name in recipe) for recipe in resolved],
```

Update the `_Library` docstring to say the total is of library-wide weights (so the bound is never
below a recipe's possible gain). Nothing else in `_Search` needs to change: `slot_bound`, `suffix`
and `claimed_bound` all derive from `totals`.

Why this is enough: a cooked slot adds at most the library-wide weight of all its recipe's names,
leftover and empty slots add nothing, and the existing handling of claimed leftover slots only
removes bound for slots that are certain to be leftovers.

With no labels every weight is 1, so `totals` is identical to today and unlabelled seeded results
do not move. With merged labels a seed may now pick a different, better or equal, plan (accepted
in ADR-019).

Files:
- `src/mealie_manager/domain/planner.py` (the fix)
- `tests/unit/test_planner_bound.py` (new)
- `tests/acceptance/test_f41_best_reuse.py` (remove the skip line only)
- `factory/backlog/acceptance.toml` (AT-042 `enabled = true`)

## Slices

1. Write `tests/unit/test_planner_bound.py` (described under Test Plan). Run
   `uv run pytest tests/unit/test_planner_bound.py` and confirm it fails against the current code.
   If it passes, the generator is not producing merged-weight cases; fix the generator first.
2. Apply the one-line fix and docstring in `planner.py`; the new test passes.
3. Remove the AT-042 skip marker and set its `enabled = true`.
4. Run `factory/validate all`.

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | `tests/acceptance/test_f41_best_reuse.py` (8 seeds) |
| 2, 3 | `tests/unit/test_planner_bound.py` |
| 4 | `tests/integration/test_planner_performance.py` |
| 5, 6 | diff review; `factory/validate all` |

`tests/unit/test_planner_bound.py`: one test function,
`test_complete_plans_match_a_brute_force_best`, looping over `range(3000)`; each case builds all
its data from `random.Random(case)` (with the `# noqa: S311` reason comment used elsewhere), and
every assertion message includes `case`.

Generator, per case:
- Base names: a small pool (about 5). Raw keys are `x` and `fresh x`. `fresh x` is labelled
  `IngredientLabel("x", perishable)` with `perishable` usually true; plain `x` is unlabelled.
- 2 to 5 recipes, each with 1 to 4 distinct raw keys; `servings` from `None`, 2, 4; `people=2`.
- Slots: `build_slots(START, days, meals)` with at most 4 slots in total; include shapes with both
  lunch and dinner so that `next_day_lunch` has targets.
- `leftovers`: any `LeftoverMode`.
- `avoid_recipe_ids`: a random subset, often empty.
- `no_repeat_days` from 0, 1, 2; `last_cooked` for some recipes, on days just before `START`.
- `meal_fit` for some recipes (a random subset of the meals used, possibly empty), so empty slots
  occur.
- `staples`: empty set.

Call `plan_meals(..., seed=case, monotonic=lambda: 0.0)` so the wall clock cannot stop a search;
the node budget stays at its default. Assert `outcome.exhaustive`.

Brute force (written in the test, using only public helpers, with no pruning and nothing from
`_Search`): resolve every recipe with `resolve`, take `name_weights` over all of them, then walk
the slots in order:
- a slot already claimed by an earlier cook is a leftover slot of that recipe and is not a cook;
- otherwise the candidates are the recipes whose meal fit contains the meal (missing id = every
  meal) and that `is_allowed` permits, given history and earlier cooks in this walk;
- with no candidate the slot is empty; it is never left empty otherwise;
- cooking a recipe with `leftover_portions(servings, people) >= people` claims
  `leftover_target(...)` if that slot is in the plan and not already claimed.

Each leaf yields an assignment, a tuple of `(SlotKind, recipe id or None)` per slot, and the key
`(empties, avoided, -reuse_score(cooked, weights))`. Assert that
`(outcome.empties, outcome.avoided, -outcome.reuse)` equals the minimum key, and that the
assignment read from `outcome.slots` is among the leaves and has that same key.

Keep helpers small (generator, brute-force walk, scoring) and the whole test to a few seconds.

## Risks

- The bound is looser for labelled libraries, so large ones may stop on a node or time budget more
  often (`exhaustive=false`). Accepted by ADR-019; budgets are not changed. The performance test
  uses no labels, so it does not measure this.
- The brute force could drift into copying the search's mistakes. It must enumerate without
  pruning and must not import private planner names.
- The brute-force test may expose a further mismatch beyond the bound. If so, Build fixes it only
  if it is in the upper bound or pruning; a change to the search space, weighting or budgets is
  out of scope and must be reported.

## Decisions

- T054 (RUN-2026-12-03-T054-PLAN): The fix changes only how `_library` computes `totals`; no tighter bound is added — ADR-019 rejects one as not needed for correctness.
- T054 (RUN-2026-12-03-T054-PLAN): The 3,000 cases run in one looping test in `tests/unit/test_planner_bound.py`, allowed to exceed the 50 ms unit guideline — the task asks for a unit test of that size, and 3,000 parametrised items would swamp the test report.
- T054 (RUN-2026-12-03-T054-PLAN): The random cases also vary the no-repeat window, history and meal fit — these shape the search space that "complete" covers, including when slots are empty.
- T054 (RUN-2026-12-03-T054-PLAN): The test fixes `monotonic` and keeps the default node budget, and requires every case to be complete — the result must not depend on machine speed, and no case may pass by being skipped.
