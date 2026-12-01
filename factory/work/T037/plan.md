# Plan — T037: Regenerate gives a different plan

Task: T037
Run: RUN-2026-12-01-T037-PLAN
Date: 2026-12-01

## Goal

Regenerate builds a new plan that uses the recipes cooked in the plan being replaced only where
nothing else can fill a slot. The planner gets a second objective priority: after fewest empty
slots and before reuse, the fewest cooked slots whose recipe is in an avoid set. Regenerate passes
the recipe ids cooked in the old plan as that set. Variety, meal fit and leftovers apply as
before, a new seed is drawn, classification runs first and recomputes `plans.classification_failed`,
and web suggestions are found again (ADR-012, PRD C6). No UI change.

## Acceptance Criteria

- [ ] `plan_meals` accepts `avoid_recipe_ids` (default empty). Order of objective: fewest empties,
      then fewest cooked slots using an avoided recipe, then highest reuse, then seeded order.
- [ ] Unit: 4 eligible recipes, 3 slots, avoid = 3 of them: the plan holds the 4th plus two of the
      avoided three, and no slot is empty (empties outrank avoidance).
- [ ] Unit: 6 recipes, 3 slots, avoid = 3 of them: the plan is exactly the other three.
- [ ] Unit: 3 recipes, 3 slots, avoid = all three: all three are used, no empties.
- [ ] Unit: avoidance outranks reuse (an avoided recipe sharing ingredients loses to a non-avoided
      one that shares nothing), and reuse still decides among equal avoidance.
- [ ] Unit: with an empty avoid set the outcome equals today's for the same seed and library.
- [ ] Unit: variety and meal fit still exclude recipes; an avoided recipe is never used in place of
      leaving a slot empty only when no other recipe is allowed (empties first).
- [ ] `PlanService.regenerate` passes the distinct `mealie_recipe_id`s of the old plan's cooked
      (`recipe` kind) slots. Leftover and empty slots contribute nothing.
- [ ] A plan stored before the upgrade regenerates under the new rules (no migration; the avoid set
      is read from its stored slots).
- [ ] Regenerate still draws a new seed (or uses the explicit one), runs classification first,
      recomputes `classification_failed`, clears and re-runs discovery.
- [ ] AT-026 (`tests/acceptance/test_f25_regenerate.py`, 4 tests) is enabled by removing the
      `@pytest.mark.skip` lines and nothing else, and passes.
- [ ] Existing regenerate integration tests pass or are updated (see Test Plan).
- [ ] The 500-recipe performance test still passes.
- [ ] `factory/validate all` passes.

PRD acceptance tests turned on: AT-026 (C6). Flip `enabled = true` for AT-026 in
`factory/backlog/acceptance.toml` if the delivering task is expected to (follow what T036 did for
AT-025).

## Design

No UI, route, or data-model change (the Regenerate button, route and form fields are unchanged).

Planner API (domain, pure):

```python
def plan_meals(..., avoid_recipe_ids: Collection[str] = frozenset()) -> PlanOutcome

@dataclass(frozen=True, slots=True)
class PlanOutcome:
    ...                      # existing fields unchanged, same order
    avoided: int = 0         # cooked slots that used an avoided recipe (new, last, defaulted)
```

Service: `PlanService.regenerate` builds `avoid = {row.mealie_recipe_id for row in
self._plans.slots(plan_id) if row.kind == "recipe" and row.mealie_recipe_id}` before the slots are
replaced, and `_generate` gains a keyword `avoid: frozenset[str] = frozenset()` forwarded to
`plan_meals`.

## Approach

Files: `src/mealie_manager/domain/planner.py`, `src/mealie_manager/services/planning.py`; tests
only elsewhere. `PlanRequest` is left alone (see Decisions).

`domain/planner.py`:

- `_Library` gains `avoided: list[bool]`, set in `_library()` from `recipe.id in avoid`.
- `_Search` tracks `self.avoided` (running count) and `self.best` becomes
  `(empties, avoided, reuse)`.
- `_not_better(empties, avoided, reuse_bound)`: with a best, true when `(empties, avoided)` is
  greater than the best pair, or equal and `reuse_bound <= best_reuse`. This is the ADR's pruning
  rule; both counts only grow along a branch.
- Leaf comparison: better when `(empties, avoided)` is lower, or equal with higher reuse.
- Candidate order: shuffle with the seeded rng, then stable sort by
  `(lib.avoided[i], -gains[i])`. The first dive is therefore greedy on both.
- The loop's `break` on "sorted by gain, so the rest cannot be better" is no longer valid across
  avoid groups, so it becomes `continue` (a cheap check per candidate). `_step` takes the new
  `avoided` argument (`avoided + 1` when the chosen recipe is avoided and the slot is cooked) and
  updates/restores the running count. Leftover slots add nothing and are not counted.
- The upper bound for reuse is unchanged (still admissible; avoidance does not change it).
- `plan_meals` passes `frozenset(avoid_recipe_ids)` into `_library`; the outcome carries `avoided`
  from `search.best`. `PlanOutcome` positional use elsewhere is unaffected because the new field is
  last and defaulted.

`services/planning.py`: as in Design. `create` passes no avoid set. Classification already runs
first in `regenerate` (`_classify`) and `set_classification_failed` is already called, so that
requirement is verified by test, not new code. Suggestion discovery is already re-run by the route.

## Slices

1. Planner: add the avoided priority (library flag, search state, pruning, ordering, outcome
   field) with unit tests; confirm every existing planner unit test and the performance test pass.
2. Service: compute the avoid set in `regenerate`, thread it through `_generate`; integration test
   that it takes effect and that an old stored plan regenerates.
3. Enable AT-026 (remove four skip markers); run the acceptance file.
4. Update existing regenerate integration tests that break; run `factory/validate all`.

## Test Plan

Unit (`tests/unit/test_planner.py`, new tests; use existing helpers and `build_slots`):

- `test_avoid_list_yields_to_fewer_empties`: 4 recipes, 3 slots, avoid 3; assert the 4th is used,
  exactly two avoided, zero empties, `outcome.avoided == 2`, over seeds 1-3.
- `test_avoid_list_picks_the_other_recipes_when_enough`: 6 recipes, avoid 3, assert the other three.
- `test_avoid_list_may_repeat_when_nothing_else`: 3 recipes, avoid all, all used.
- `test_avoidance_outranks_reuse` and `test_reuse_decides_among_equal_avoidance`.
- `test_empty_avoid_set_changes_nothing`: same outcome with and without `avoid_recipe_ids=()`.
- `test_avoid_respects_variety_and_meal_fit`: a history-blocked and a not-for-this-meal recipe stay
  excluded when avoid is set.
- Extend the brute-force optimum test (or add a sibling) to cover the lexicographic
  (empties, avoided, reuse) objective on a small library with an avoid set, across seeds.

Integration (service/route, `FakeMealie`, seeded):

- `tests/integration/test_plan_editing.py`: add a regenerate test using a library where the avoid
  rule is observable (old plan recipes not reused when others exist); keep the existing seed,
  request-kept, HTMX, unreachable and 404 tests passing and adjust only where recipe choice changed.
- `tests/integration/test_plan_routes.py` (`test_regenerate_reevaluates_the_flag` and neighbours)
  and `tests/integration/test_plan_discovery_routes.py` (regenerate clears and reruns discovery):
  re-check against the new ordering; adjust fixtures only if the recipe selection changed.
- A test that inserts a plan through the repository the way pre-upgrade plans were stored (no new
  columns exist, so any stored plan qualifies) and regenerates it under the new rules.
- `tests/integration/test_classification_plan.py` already covers classification first and the flag;
  keep it green.

Acceptance: remove the four `@pytest.mark.skip(reason="pending: F25 regenerate")` lines in
`tests/acceptance/test_f25_regenerate.py` and change nothing else; all four pass.

Performance: `tests/integration/test_planner_performance.py` stays; run it.

## Risks

- Replacing `break` with `continue` in the candidate loop could slow the 500-recipe search. The
  per-candidate cost is one comparison, and the node and time budgets remain the safety net;
  verified by the performance test.
- Pruning on the pair `(empties, avoided)` before reuse changes which plans survive; the
  brute-force unit test guards correctness of the lexicographic optimum.
- AT-026 "six recipes" and "four recipes" depend on `Dinner 1-3` sharing ingredients so that the
  first plan is deterministic; avoidance must then beat reuse on regenerate, which the ordering
  guarantees.
- Existing regenerate integration tests may have relied on the old plan's recipes being chosen
  again; they may need fixture adjustments, not assertion weakening.
- `_Search.best` is a tuple whose shape changes; any other reader of it (tests poking internals)
  would break. A search for other uses should be done in Slice 1.

## Decisions

- The avoid set is a keyword argument of `plan_meals`, not a field added to `PlanRequest`: Regenerate
  does not build a `PlanRequest` and `create` never needs it, so a new field would be unused there.
- Only `recipe`-kind slots contribute to the avoid set: leftover slots reuse a cooked recipe already
  counted, and empty slots have no recipe.
- `PlanOutcome.avoided` is added last with a default so existing constructors and tests are
  unaffected, and so the unit tests can assert the count.
- No migration and no stored avoid list: the avoid set is derived from the old plan's rows at
  regenerate time, so pre-upgrade plans work unchanged.
- `PlanService.create` passes no avoid set: first generation has none (ADR-012).
