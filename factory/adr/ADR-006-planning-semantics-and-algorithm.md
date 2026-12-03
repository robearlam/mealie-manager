# ADR-006: Planning semantics and algorithm

## Status

Accepted (RUN-2026-11-29-PROJECT-ARCH); the Objective, Algorithm, Seed and manual-swap paragraphs are superseded by ADR-012 (RUN-2026-12-01-PROJECT-ARCHREV). Slots, Leftovers, Variety and Edits stand. ADR-019 (RUN-2026-12-03-PROJECT-ARCHREV) makes the local default start date explicit in the clock.

## Context

Features 3, 4, 5 and 12 define slots, a distinct-ingredient objective, leftovers and a hard
no-repeat window. The PRD's small examples expect exact optima; the NFR asks for < 10 s on a
7-day, 3-meal plan over 500 recipes. The intake resolved several ambiguities; this ADR fixes
them as binding rules and records the remaining choices.

## Decision

**Slots.** Days `start .. start+days-1`; meals ordered `breakfast < lunch < dinner`; slots are
processed in (date, meal) order. Leftover slots replace cooked slots, so the slot count is
`days × len(meals)` (intake). `start` defaults to `clock.today() + 1 day` in the server's
local timezone.

**Leftovers.** For a cooked slot with recipe servings `s` (missing/zero → `people`):
portions `p = s − people`. If `p ≥ people`, exactly one leftover slot is created; surplus is
dropped (intake). Target: `same_meal` → (date+1, same meal); `next_day_lunch` → (date+1,
lunch), offered only when lunch is chosen; `none` → never. No target is created if date+1 is
outside the plan or the target slot is already decided (earlier slots win). Any cooked meal,
including breakfast, can feed next day's lunch. Leftover slots never produce leftovers. When
`s < people` the slot carries the note "serves S, cooking for P" (no scaling).

**Variety (hard rule).** With `N = no_repeat_days`:
- **One rule for both checks:** a recipe may be cooked on day `x` only if at least `N` days
  have passed since it was last cooked, i.e. its last cook date `c` satisfies `x − c ≥ N`.
- History: Mealie meal-plan entries dated `start−N+1 .. start−1` that have a `recipeId`; note
  entries (including "Leftovers: …") never count. `N = 0` skips the history fetch. (So a cook
  exactly N days before start does not block day 1.)
- In-plan: a recipe cooked on day `d` may be cooked again only on day `d + N` or later, and
  only if `N > 0`. With `N = 0` a recipe is cooked at most once per plan. Leftover slots are
  not cooks.
- Amended at the checkpoint (human decision): history and in-plan checks use the same
  `x − c ≥ N` rule, replacing intake question 2's default, which differed by one day. All PRD
  examples still hold (12-05 blocked and 11-30 allowed for a 12-15 start with N=14; day 8 allowed
  after day 1 with N=7).
- Confirmed at the checkpoint: feature 12 wins over feature 4's "not used twice in one plan";
  repeats within a plan are allowed at distance ≥ N when N > 0. The PRD is amended to match.
- A web suggestion whose normalised URL equals a cached recipe's `org_url` is treated as that
  recipe for variety.
- Manual swaps offer only recipes the rule allows for that slot.

**Objective.** Ingredient key sets come from `recipe_cache.ingredient_keys` minus the
configured staples (same normalisation). Minimise, lexicographically, (number of empty
slots, number of distinct ingredient keys over all cooked slots). Leftovers get no extra weight
(intake question 3 default).

**Algorithm** (`domain/planner.py`, pure). Depth-first branch and bound over cooked slots in
order. At each slot the candidates are the recipes the variety rule allows; they are shuffled
with `random.Random(seed)` and then stably sorted by the number of new keys they add, so the
first leaf is the greedy plan and ties fall to the seeded order. A branch is pruned when its
(empties, distinct) is not strictly better than the best found; if no candidate exists, the slot
becomes `empty` and the search continues. Assigning a recipe immediately places its leftover
slot. The search stops at an exhaustive finish, after 200 000 nodes, or after 5 s
(`time.monotonic`, injectable), returning the best plan found. Recipes are pre-indexed to
integer ids and key sets to `frozenset[int]` for speed.

**Seed.** Each generation draws a 32-bit seed (`secrets.randbits(32)`) stored on the plan; the
plan form accepts an optional hidden `seed` field (used by tests). "Regenerate" draws a new seed.

**Edits.** Swap, clear and regenerate are service calls on a stored plan. After any edit
leftovers are recomputed in one forward pass; a leftover slot whose source is gone becomes
`empty`. Empty slots render "No recipe — find more or leave empty".

## Consequences

- Exact on the PRD-sized examples; anytime (best found within budget) on large libraries, so
  the 500-recipe case may not be the true minimum. The budget constants live in
  `domain/planner.py` and are covered by a performance test with a synthetic 500-recipe library.
- Pure and seeded, so every PRD example in features 3, 4, 5 and 12 is a fast unit or
  acceptance test.

## Alternatives Considered

- **Pure greedy:** fast but misses the 3-dinner example's optimum in some orders.
- **ILP / CP-SAT solver (e.g. OR-Tools):** exact, but a heavy native dependency for a
  self-hosted image and awkward with leftovers that move slots.
- **Simulated annealing / local search:** good on large inputs but non-exhaustive on small ones,
  where the PRD expects exact answers.
- **Uniform window (block only gaps < N in both history and plan):** cleaner, but contradicts
  the intake's accepted reading of the history window.
