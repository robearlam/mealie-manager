# Task Plan — T087: Reach the most preference points on plans with leftovers

Task: T087
Run: RUN-2026-12-29-T087-PLAN
Date: 2026-12-29

## Goal

With leftovers and a preference ticked, a plan from a large library reaches the most preference
points instead of running out of search budget below them (PRD 014 C2, ADR-029; T083 QA issues 1
and 2). The order of the objective does not change.

## Acceptance Criteria

1. 14 dinners, same-meal leftovers, 2 people, `no_repeat_days=0`, a large library with many 2-point
   recipes serving 2 or 4: `outcome.points == 28` and `outcome.empties == 0`. The test fails on the
   code as it is before this task.
2. Same shape, but the recipes serving 4 earn 4 points and the recipes serving 2 earn 3:
   `outcome.points == 43` (thirteen 3-point cooks, then a 4-point cook in the last slot, which has
   no leftover target). Also fails before the task.
3. A complete search with points still matches brute force on (empties, avoided, points, reuse),
   including `same_meal` and `next_day_lunch` cases longer than today's.
4. With `points` none, empty or all zero, a seed gives the same slots, reuse and node count as
   before this task.
5. With no recipe able to make leftovers, or leftovers `none`, the points bound returns the same
   values as before.
6. All 500-recipe performance tests pass, with and without preferences.
7. AT-076, AT-077 (already enabled) and `factory/validate all` pass. No acceptance test is edited.

PRD acceptance tests turned on: none.

## Design

No UI, route, data model or contract change. All of it is in `domain/`.

### Candidate order (`domain/planner.py`, `_Search.run`)

At each slot, a claim is possible when `target = target_of[depth]` is `>= 0` and
`source[target] < 0`. A candidate `i` claims when `self.bound is not None`, a claim is possible and
`lib.has_leftover[i]`. The sort key becomes:

```
(avoided, -value, claims, -gain)    value = points if claims else 2 * points
```

`value` is points per slot used, doubled to stay an integer: a cook that claims a leftover uses two
slots. At equal value the recipe that does not claim comes first. The shuffle before the sort is
unchanged. With no points, `claims` is false and `value` is 0 for every recipe, so the order is
today's.

### Points bound (`domain/pointsbound.py`)

`PointsBound` gets two keyword-only arguments, both optional:

- `targets: Sequence[int] | None`: per slot, the leftover target's slot index or -1
  (`_Search.target_of`). None means all -1.
- `claimers: Sequence[bool] | None`: per recipe, `has_leftover`. None means all false.

`claim` and `unclaim` take the target **slot index** instead of the meal. The bound keeps a
claimed flag per slot.

The cooks still available are kept in two pools by points value, `plain` and `claiming` (whole plan
and per meal, as now; `_cap` is unchanged).

`upper(depth)` walks the slots from `depth` that are not claimed and collects:

- the number of open slots, per meal and in total;
- the distinct open targets: `t = targets[s] >= 0` and `t` not claimed, over open sources `s`;
- per meal, the distinct open targets of that meal whose source has the same meal.

`free = open slots - distinct open targets` is the most claiming cooks that can use only one slot
(total for the whole-plan figure; the same-meal count for each per-meal figure, so under
`next_day_lunch` breakfast and dinner claimers are all free in their own meal).

Each figure is then:

- the best `free` claiming cooks, and every plain cook, fill one slot at `p` points;
- every other claiming cook fills two slots at `p` points;
- take the best `slots` slot-units, counting in half points: `units[2p] += one-slot cooks`,
  `units[p] += 2 * two-slot cooks`, then `_top(units, slots) // 2`.

The result is `min(sum of per-meal figures, whole-plan figure)`, as now.

This is admissible. It is the fractional relaxation of "every open slot is one cook, or the
leftover of one claiming cook", rounded down, and it gives the one-slot discount to the best
claimers. With an empty `claiming` pool it equals today's bound.

### Search wiring

- Build the bound with `targets=target_of`, `claimers=library.has_leftover`.
- `claim(target)` / `unclaim(target)` replace the meal arguments in `_step`, and `unclaim(depth)` /
  `claim(depth)` in the leftover branch of `run`.
- In the candidate loop, compute the points ahead twice per node, once as now and, when a claim is
  possible, once with `target` claimed (claim, `upper(depth + 1)`, unclaim). Use the second for
  candidates that claim. Without this every claiming candidate passes the pre-check and costs a
  node in `_step` before being pruned.
- `claimed_bound` and the reuse bound are unchanged. `plan_meals` keeps its signature.

## Approach

Two changes address the two QA issues. The order makes the first dive, which is always completed,
reach a high points total; the tighter bound then prunes branches that add leftover slots at the
cost of points, so the budget goes on reuse. Ranking by points per slot is chosen over a plain
"non-claiming first" tie-break because the latter still takes a 4-point claiming recipe over a
3-point one that leaves the next slot free (criterion 2).

Files affected:

- `src/mealie_manager/domain/planner.py`
- `src/mealie_manager/domain/pointsbound.py`
- `tests/unit/test_planner_points.py`
- `tests/integration/test_planner_performance.py`

`run` is already long; put the sort key and the "points ahead" pair in small helper methods.

## Slices

1. Add the tests for criteria 1 and 2 to `tests/integration/test_planner_performance.py`, run them
   and confirm both fail on the current code. If one passes, change its library (size, ingredient
   overlap, seed) until it fails before touching `domain/`; keep the asserted totals.
2. Change the candidate order. Criteria 1 and 2 should now pass.
3. Tighten `PointsBound` and wire it into `_Search`. Update the one existing test that calls
   `claim(Meal.DINNER)` to the slot-index form, giving the same assertions.
4. Add the bound unit tests and the longer brute-force cases.
5. Run `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1 | `test_planner_performance.py`: about 200 recipes, all 2 points, half serving 2 and half 4, random ingredients from a fixed seed; `people=2`, `SAME_MEAL`, 14 dinners, `monotonic=lambda: 0.0`, `max_nodes=20_000`. Assert points 28, empties 0. |
| 2 | Same file and setup: serves-4 recipes 4 points, serves-2 recipes 3 points. Assert points 43. |
| 3 | `test_planner_points.py`: the existing 3000-case comparison unedited, plus a second one over longer leftover cases (5 and 6 dinners `same_meal`; 3 days of lunch and dinner and 2 days of all three meals `next_day_lunch`; 3 to 4 recipes; `no_repeat_days` 0, 1, 2). Make the case builder local to this test (for example `dataclasses.replace` on `_case` for slots and leftovers) so `_case` output does not change. |
| 4 | `test_no_points_leave_the_plan_and_the_search_unchanged` unedited. It compares new code with new code, so before slice 2 record `(slots, reuse, nodes)` for the `_case` range and check them once after slice 3 (a temporary check, not committed). |
| 5 | `test_planner_points.py`: the existing cap test unedited, and a bound with `targets` set but no claimer gives the old value. |
| Bound (3) | `test_planner_points.py`, small direct cases: four same-meal slots with only 2-point claimers gives 4 (two cooks), plus one more claim-free slot where the count of slots is odd; with enough plain cooks it stays 2 per slot; `next_day_lunch` with breakfast and dinner claimers counts them as one slot in their own meal; claim then unclaim restores the value. Work out each expected number from the rule in Design. |
| 6 | `test_planner_performance.py`, existing four cases unedited. |
| 7 | `factory/validate all`. |

## Risks

- `upper` now walks the remaining slots (at most 42) on each call. The node and time budgets cap the
  cost, but fewer nodes may be searched in 5 s. The 500-recipe tests cover the time limit.
- An inadmissible bound would silently lose the best plan. The longer brute-force cases guard it.
- The order is a heuristic for the first dive. On mixed libraries where the search hits a budget,
  points can still be below the maximum; a complete search is exact.
- Preference plans will have fewer leftovers (ADR-029, expected).
- A seed with a preference and leftovers may give a different plan than before. Only the
  no-preference path must be unchanged.
- The tighter bound is still loose where few claim-free recipes remain across several meals, so
  reuse pruning can stay weak there.

## Decisions

1. Candidates sort by (avoided, points per slot used, non-claiming first, reuse gain), not ADR-029's
   (avoided, points, gain): a claiming cook uses two slots, so raw points overrate it. This applies
   only when points can be earned.
2. The points bound is a fractional per-slot relaxation in half points: it is admissible, reuses
   `_top`, costs one pass over the open slots, and equals today's bound when nothing can claim. An
   exact matching of cooks to slots is not needed.
3. `PointsBound.claim`/`unclaim` take a slot index, so one T083 unit test of this internal interface
   is updated: which targets are still open cannot be derived from a count per meal.
