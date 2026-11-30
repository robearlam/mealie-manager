# T005 Plan: Planner with shared ingredients

Run: RUN-2026-11-30-T005-PLAN. Task base commit: 98a8096. Task: `factory/backlog/tasks/T005-planner-shared-ingredients.md` (Epic E3, Milestone M1, depends on T004).

## Goal

Fill the plan's slots from the cached library so the number of distinct non-staple ingredients over all cooked slots is as small as possible (PRD feature 4), with seeded tie-breaking. `POST /plans` now stores recipe slots instead of all-empty slots. In this task a recipe is cooked at most once per plan, there is no variety history (T006) and there are no leftovers (T007). Planning needs no LLM. The variety-rule amendment from the checkpoint (`x - c >= N`) belongs to T006 and is not touched here.

## Acceptance Criteria

1. AT-003: the five `@pytest.mark.skip` lines in `tests/acceptance/test_f04_shared_ingredients.py` are deleted (nothing else edited) and all tests pass: two dinners choose A+D or A+B for seeds 1-6 and never C; the same seed gives the same plan; three dinners choose A, B and D for seeds 1-3; a `salt` in every recipe changes nothing; planning works with no provider linked.
2. After `POST /plans`, each slot is `data-kind="recipe"` with `data-recipe-id` and the recipe name as its text, or `data-kind="empty"` with `No recipe — find more or leave empty`. Stored rows carry `kind`, `mealie_recipe_id` and `recipe_name` to match.
3. The result minimises, in order, (number of empty slots, number of distinct ingredient keys over cooked slots). Staples are removed from every recipe's key set before counting.
4. A recipe appears in at most one slot of a plan. With fewer recipes than slots the surplus slots are `empty`, and an empty library gives all `empty` slots (a slot is empty only when no unused recipe remains).
5. Staples come from `app_settings.staples` (default `salt, pepper, black pepper, olive oil, vegetable oil, water`) and are normalised like ingredient keys (strip, lowercase, collapse inner whitespace).
6. Same inputs and seed give the identical plan. Different seeds only change which of the tied optimal plans is returned: for a small library, every seed's result is one of the brute-force optima.
7. The search stops after an exhaustive finish, 200 000 nodes, or 5 s on an injectable monotonic clock, and returns the best plan found. The first dive is always completed, so a plan is always returned.
8. `tests/integration/test_planner_performance.py`: a synthetic 500-recipe library, 7 days x 3 meals (21 slots), no leftovers, finishes in under 10 s wall clock.
9. `domain/planner.py` is pure: standard library only, no `datetime.now()`, randomness only through `random.Random(seed)`.
10. Existing tests that assumed all-empty slots are updated; `factory/validate all` passes.

PRD acceptance tests turned on: AT-003 (F04).

## Design

### UI

No template change is needed. `partials/plan_grid.html` already renders `data-kind`, `data-recipe-id` (recipe slots only), the recipe name and the empty text from `SlotView`. The plan page for a freshly generated plan simply now has `recipe` slots. Slot notes (`slot-note`) and leftover rendering are T007.

### HTTP routes

No new route and no changed form field. `POST /plans` keeps its fields, status codes and Mealie-failure behaviour (200 re-render with `plan-status`); only the stored slot content changes.

### Data model

No schema change, no migration. `plan_slots.kind`, `mealie_recipe_id` and `recipe_name` already exist (revision 0001) and `app_settings.staples` already holds the list as JSON. `leftover_of_slot_id` stays NULL.

### Integration contracts

None added. Mealie is still read only through `LibraryService.refresh()`.

### Planner API (`domain/planner.py`)

```python
MAX_NODES = 200_000
MAX_SECONDS = 5.0

@dataclass(frozen=True, slots=True)
class PlannedSlot:
    slot: Slot
    recipe: Recipe | None          # None = empty slot

@dataclass(frozen=True, slots=True)
class PlanOutcome:
    slots: tuple[PlannedSlot, ...] # same order as the input slots
    empties: int
    distinct: int
    exhaustive: bool               # False when a budget stopped the search
    nodes: int

def plan_meals(
    recipes: Sequence[Recipe], slots: Sequence[Slot], staples: Collection[str], seed: int,
    *, monotonic: Callable[[], float] = time.monotonic,
    max_nodes: int = MAX_NODES, max_seconds: float = MAX_SECONDS,
) -> PlanOutcome:
    """Fill ``slots`` minimising (empty slots, distinct ingredient keys) (F04)."""
```

`domain/ingredients.py` gains `staple_set(names: Iterable[str]) -> frozenset[str]` (strip, lowercase, collapse whitespace, drop empties).

## Approach

Layering follows ADR-002 and ADR-006: the service gathers inputs, the pure planner decides, the repository stores.

Algorithm in `plan_meals` (ADR-006):

- Pre-index: sort recipes by id (so the DB order cannot affect the result), give each an int index, and map every key (minus staples) to an int so each recipe is a `frozenset[int]`.
- `random.Random(seed)` is created once. Depth-first recursion over slots in the given order (depth is at most 42). At each slot the candidates are the unused recipes. They are shuffled with the shared rng, then stably sorted by the number of keys not yet in the chosen set, so the first leaf is the greedy plan and ties fall to the seeded order.
- No candidate means the slot is `empty` and the search moves on (empties + 1). A slot is never left empty while an unused recipe exists.
- Prune when the partial (empties, distinct) is not strictly lexicographically better than the best found. Both numbers only grow along a branch, so this is safe. A leaf that is strictly better replaces the best.
- Budgets: count a node per slot assignment. After the best plan exists (that is, after the first dive), stop when `nodes >= max_nodes` or `monotonic() - started >= max_seconds`. Stopping unwinds the recursion with a flag; `exhaustive=False`.
- The chosen-key set is a mutable `set[int]` with a per-assignment undo list, to avoid copying a set at every node.

Files:

- `domain/planner.py` (new): the above.
- `domain/ingredients.py`: add `staple_set`.
- `db/repositories.py`: `PlanRepository.add` takes `slots: Sequence[PlannedSlot]` instead of `Sequence[Slot]` and writes `kind`, `mealie_recipe_id`, `recipe_name` per slot (`recipe` when a recipe is set, otherwise `empty`). `SettingsRepository` already has `get()`, which carries `staples`.
- `services/planning.py`: `PlanService.__init__` is unchanged apart from building a `SettingsRepository(session)`. `create` does: refresh (returns the `Recipe` tuple), resolve the seed, `build_slots`, `plan_meals(recipes, slots, staple_set(settings.staples), seed)`, store, commit. An optional constructor argument `monotonic` is not added; the budgets are exercised in the planner unit tests.
- `tests/acceptance/test_f04_shared_ingredients.py`: delete the five skip lines only.
- `tests/integration/test_plan_routes.py`: the test at about line 118-144 adds one recipe ("Soup") and asserts four slots all `empty`; change it to assert one `recipe` slot and three `empty` slots, with `mealie_recipe_id`/`recipe_name` set on the recipe row. Other assertions stay.

## Slices

1. Domain: `staple_set` and `domain/planner.py` with unit tests (`tests/unit/test_planner.py`, `tests/unit/test_ingredients.py` additions).
2. Persistence and service: `PlanRepository.add` takes planned slots; `PlanService.create` calls the planner with settings staples; update `tests/integration/test_plan_routes.py`.
3. Performance test `tests/integration/test_planner_performance.py`.
4. Enable AT-003 by deleting the skip lines; run `factory/validate all`; fix lint and types.

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | `tests/acceptance/test_f04_shared_ingredients.py` with skips removed. |
| 2 | Integration (`test_plan_routes.py`): with 4 recipes and 2 days the page has `data-kind="recipe"`, a `data-recipe-id` that is a library id and the recipe name as text; empty slots keep the NO_RECIPE text and have no `data-recipe-id`; stored `PlanSlot` rows match. |
| 3 | Unit: the PRD library (A, B, C, D) for 2 and 3 slots, and the exact `distinct` value (5 and 7); staples removed from the count (`salt` everywhere gives the same `distinct`); an empty-vs-distinct case where a plan with fewer empties beats one with fewer ingredients. |
| 4 | Unit: 3 slots with 2 recipes gives 1 empty and no repeated recipe; an empty library gives all `empty`; `days=1` with one recipe. |
| 5 | Unit: `staple_set([" Salt ", "Black  Pepper", ""])`; a recipe whose key is `black pepper` ignores it. Integration: a changed `app_settings.staples` row changes the plan outcome (a recipe whose only distinguishing key is made a staple). |
| 6 | Unit: same seed twice gives equal outcomes; for a small tie-heavy library, itertools brute force enumerates all optimal assignments and every seed in `range(20)` returns one of them; more than one distinct outcome appears across the seeds. |
| 7 | Unit: a fake `monotonic` that jumps past `max_seconds` after the first dive, and `max_nodes=1`, both return a full plan with `exhaustive=False` and slot count equal to the input; a tiny library returns `exhaustive=True`. |
| 8 | `tests/integration/test_planner_performance.py`: 500 `Recipe` objects built with a fixed `random.Random(0)` over a pool of ~150 keys (5-10 keys each); 21 slots from `build_slots`; real `time.perf_counter` asserts under 10 s; also asserts a full plan with no empty slots. |
| 9 | Review check: only standard library imports in `domain/planner.py`; `time.monotonic` is a default argument, not called at import. |
| 10 | `factory/validate all`; `tests/integration/test_auth_routes.py` and the F03 acceptance tests still pass unchanged. |

## Risks

- A 500-recipe library cannot be searched exhaustively, so the result is the best within budget (ADR-006 accepts this). The first leaf is the greedy plan, so quality never falls below greedy.
- Per-node cost is a shuffle and sort of up to 500 candidates (about 1 ms or less). 200 000 nodes could exceed the 5 s budget, so the time check runs on every node; the time budget, not the node budget, is what bounds the run at 500 recipes. The 10 s test leaves a 5 s margin. If CI is slow, the safe fix is to check the clock every node and keep `MAX_SECONDS` at 5 s; the budgets are constants in one place.
- Slots are interchangeable until T006 and T007, so the search revisits permutations of the same recipe set. This only wastes budget on large libraries; exact results on the PRD examples are unaffected (4 recipes, 3 slots). Symmetry breaking is deliberately left out because variety and leftovers will make slot order matter.
- A shared rng consumed across the search makes results depend on traversal order. That is deterministic for a given seed and input, which is all the requirement needs, but a later change to traversal order changes seeded plans.
- Changing `PlanRepository.add`'s signature affects any caller or test that passes bare `Slot` values; the plan routes tests are the only known ones and are updated in slice 2.

## Decisions

- The planner sorts recipes by id before indexing, so the result depends only on the seed and the library content, not on cache row order.
- A node is counted per slot assignment (including an empty-slot step). The first dive is exempt from the budgets, so a plan always exists even with `max_nodes=1`.
- `plan_meals` takes `monotonic` as a keyword argument defaulting to `time.monotonic`; the service does not inject it. Budget behaviour is tested at the planner level only.
- Staples are normalised by strip, lowercase and whitespace collapse (`staple_set`), the same form `ingredient_key` produces, because ADR-006 says "same normalisation" and the key function lowercases and strips parsed food names too.
- `PlanRepository.add` receives `PlannedSlot`s from the domain (db may import domain), rather than a second call to update slots, so a plan is stored in one pass.
- The existing `test_plan_routes.py` test that expected an all-empty plan is changed to match the new behaviour, because T004's "all empty" was a placeholder for this task.
- No UI, route or schema change: the grid template already renders recipe slots.
