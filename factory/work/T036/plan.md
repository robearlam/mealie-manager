# Plan — T036: Reuse planner

Task: T036
Run: RUN-2026-12-01-T036-PLAN
Date: 2026-12-01

## Goal

The planner maximises weighted ingredient reuse instead of minimising distinct ingredients. With an
AI provider linked, ingredients are compared by canonical name and perishables weigh 2. One shared
resolver in `domain/ingredients.py` and one scorer in `domain/reuse.py` serve the planner and the
plan page's figures, so they agree (ADR-012, PRD C5). Suggestion swaps (T038) and Regenerate's avoid
list (T037) are out of scope.

## Acceptance Criteria

- [ ] AT-024 (`tests/acceptance/test_f23_reuse_planning.py`): all `@pytest.mark.skip` lines removed,
      nothing else changed, all cases pass; `factory/backlog/acceptance.toml` AT-024 `enabled = true`.
- [ ] AT-003 (assertions unchanged), AT-004 and AT-008 still pass.
- [ ] `resolve(keys, labels, staples)` returns name -> weight (2 if any key resolving to the name is
      perishable, else 1); the name is the label's canonical name if the key is classified, else the
      key; a key is dropped when the key or its canonical name is a staple; empty `labels` gives the
      key set with weight 1.
- [ ] `reuse_score` = sum over names used by k cooked recipes of `(k - 1) * weight`; a recipe in two
      slots counts twice; leftover and empty slots are not cooked.
- [ ] Planner objective: fewest empties, then highest reuse, then the seeded order. Unit examples:
      A + D (3) beats A + B (2) with no AI; with chicken and peppers perishable, A + D and A + B tie at 4;
      A, B, D score 8 (5 with no AI); X + Y (reuse 8) beats P + Q (0); `2 chicken breasts, diced` and
      `chicken breast` match through a canonical name; staples match by key or canonical name.
- [ ] Budgets (200 000 nodes, 5 s, injectable clock) and `exhaustive=false` surfacing unchanged. The
      500-recipe performance tests pass.
- [ ] The plan page figures (`to_buy`, `shared-<name>` chips, suggestion saving) use resolved names;
      "to buy" still counts distinct names; insights signatures unchanged.
- [ ] Docstrings in `test_f04_shared_ingredients.py` no longer quote distinct counts or the tie; no
      assertion changed.
- [ ] `factory/validate all` passes.

PRD acceptance tests turned on: AT-024. Kept passing: AT-003, AT-004, AT-008 (and AT-002 to AT-023
as a whole).

## Design

No UI, route, data model or CLI change. Domain and service contracts only.

`domain/ingredients.py` (`IngredientLabel` already exists there):

```python
def resolve(keys: Iterable[str], labels: Mapping[str, IngredientLabel],
            staples: frozenset[str]) -> dict[str, int]:
    """name -> weight for the non-staple ingredients of one recipe (C5)."""
```

- name = `" ".join(label.canonical_name.lower().split())` when the key has a label with a non-empty
  canonical name, else the key. Drop when `key in staples or name in staples` (staples are already
  normalised by `staple_set`). Weight 2 if a label is perishable, kept as the max per name.

`domain/reuse.py` (new, pure, standard library and `domain` only):

```python
def name_weights(recipes: Iterable[Mapping[str, int]]) -> dict[str, int]:
    """Max weight seen per name over the given resolved recipes: one weight per planning call."""

def reuse_score(recipes: Iterable[Collection[str]], weights: Mapping[str, int]) -> int:
    """sum((k - 1) * weights.get(name, 1)) over names used by k >= 1 cooked recipes (C5)."""
```

`domain/planner.py`:

- `plan_meals(..., labels: Mapping[str, IngredientLabel] | None = None)` added after `meal_fit`.
  The existing `meal_fit` mapping stays.
- `PlanOutcome(slots, empties, reuse, exhaustive, nodes)`: `distinct` is replaced by `reuse`.

`services/planning.py`: `_generate` passes `labels=classification.ingredients`. `get()` builds
`recipe_names = {id: frozenset(resolve(keys, labels, staple_set(staples)))}`, where `labels` comes
from `self._classification.labels().ingredients` (empty with no service or provider), and passes it
to `plan_insights`, `_shared` and `_suggestion_views` in place of raw keys. A suggestion's
ingredients are passed through `resolve` the same way before `suggestion_saving` and the
`shared_keys` intersection.

`domain/insights.py`: signatures unchanged; docstrings say the mappings hold resolved names.

## Approach

Search (`_Search`, same depth-first branch and bound, same budget mechanics and leftover claiming):

1. Preprocess in `plan_meals`: `staples = staple_set(staples)`; per ordered recipe
   `resolved = resolve(recipe.ingredient_keys, labels or {}, staples)`; `weights = name_weights(all
   resolved)`; map names to int ids; per recipe a frozenset of name ids and a `total weight`.
2. State: `counts[name_id]`, `reuse` (running). Placing recipe `r`: `gain = sum(w[n] for n in
   names[r] if counts[n] >= 1)`; `reuse += gain`; then increment counts. Undo recomputes the gain
   after decrementing and subtracts it (or stores it on the stack).
3. Candidates for a cooked slot: variety-allowed and `meal in fits[i]` (as T035). Shuffle with
   `Random(seed)`, then a stable sort by gain descending (`sort(key=..., reverse=True)` is stable),
   so the first dive is greedy and seed order breaks ties.
4. Bound. Precompute `best_total[meal]` = max `total weight` over recipes fitting that meal, and
   `slot_bound[d]` for each slot (0 if the slot meal has no fitting recipe), `suffix[d]` = sum from
   `d`. Keep `claimed_bound`, increased by `slot_bound[t]` when a leftover claims target `t > depth`
   and undone on unclaim. `ub(d) = suffix[d] - claimed_bound`. Admissible: a recipe's gain never
   exceeds its total weight, leftover slots add nothing.
5. Pruning with one helper `_not_better(empties, reuse_ub)`: with a best `(b_e, b_r)`, true when
   `empties > b_e`, or `empties == b_e and reuse_ub <= b_r`. T037 inserts the avoided count into this
   one comparison. In the candidate loop, because candidates are sorted by gain descending, `break`
   when `reuse + gain + ub(depth + 1)` cannot beat the best. A leaf is better when `empties < b_e` or
   `empties == b_e and reuse > b_r`. Ties keep the first found, so the seed decides.
6. A slot with no allowed candidate is still `_step(depth, empties + 1, -1)`.
7. Rename `LEFTOVER_MARK` handling and `_planned` unchanged. Module docstring and `plan_meals`
   docstring state the new objective.

Files affected: `src/mealie_manager/domain/ingredients.py`, `domain/reuse.py` (new),
`domain/planner.py`, `domain/insights.py` (docstrings), `services/planning.py`,
`factory/backlog/acceptance.toml`. Not changed: `services/suggestion.py` and
`domain/suggestions.py` (T038), `plan_editing`.

## Slices

1. `resolve` in `domain/ingredients.py` and `domain/reuse.py` with unit tests.
2. Rework `domain/planner.py` (objective, state, bound, `labels`, `PlanOutcome.reuse`). Update
   `tests/unit/test_planner.py`, `test_planner_leftovers.py`, `test_planner_mealfit.py`,
   `test_variety_swap.py` and any other `.distinct` user (grep `distinct` under `tests/`, ignoring
   insights tests that count to-buy names). Run the performance tests.
3. Wire `services/planning.py` (labels into the planner; resolved names into insights, chips and
   saving). Add the integration test.
4. Enable AT-024: remove the skip markers, set `enabled = true`; reword the two registry-visible
   docstrings in `test_f04_shared_ingredients.py` (lines about "5 distinct ... 8 distinct ... the tie"
   and "7 distinct"). Run `factory/validate all`.

## Test Plan

Unit (`tests/unit/`):
- `test_ingredients_resolve.py`: no labels gives keys at weight 1; perishable gives 2; two keys
  with one canonical name merge, perishable if either is; canonical casing and spacing normalised;
  staple by key, by canonical name, and a staple that is not in the recipe; empty canonical name
  falls back to the key; `ingredient_keys` of `2 chicken breasts, diced` and `chicken breast` both
  resolve to `chicken breast` via labels.
- `test_reuse.py`: `name_weights` max across recipes; `reuse_score` for A + D (3), A + B (2), A, B, D
  (5 no AI, 8 with chicken and peppers perishable), the same recipe twice counts twice, empty and
  single recipes score 0, X + Y 8 versus P + Q 0.
- `test_planner.py` updates: the two-slot test asserts `{A, D}` for every seed and `reuse == 3`; the
  three-slot test asserts `reuse == 5`; staple tests assert `reuse == 3`; brute-force test maximises
  `reuse_score` over permutations (and over several seeds, with the optimum set unique where it is);
  tie-handling asserts the allowed set (the perishable tie `{A, D}` or `{A, B}`, reuse 4);
  `test_history_blocks_the_cheapest_recipe...` asserts the blocked recipe is absent (one slot ties on
  reuse 0); `test_history_still_minimises...` becomes "maximises reuse" with Q + R, reuse 1;
  `distinct` assertions become `reuse`; node and time budget tests unchanged.
- `test_planner_reuse.py` (new): labels give canonical matching (E + F over G, H); with no labels E
  and F gain nothing and the plan has no empties; perishables weigh 2; X + Y over P + Q; leftover
  slots add nothing (4 dinners, same meal, 4-serving recipes gives 2 cooked and `reuse` of the two
  cooked); `outcome.reuse == reuse_score` of the cooked recipes on random small libraries (fixed
  seeds); a cooked-twice recipe (`no_repeat_days=1`) counts twice; exhaustive true on small inputs
  and false at `max_nodes=1`; `meal_fit` interacts (an unfit high-reuse recipe is not used).
- `test_planner_leftovers.py`: `distinct` becomes `reuse` (assert `(0, 0)`); behaviour unchanged.
Integration:
- `tests/integration/test_planner_performance.py` unchanged and passing (both tests).
- `tests/integration/test_reuse_planning.py` (new): with a linked provider and `fake_classifier`
  mapping two keys to one canonical name, `PlanService.get()` insights `shared_counts` carries the
  canonical name and `to_buy` counts it once; with no provider the raw keys are used.
Acceptance: `test_f23_reuse_planning.py` (all nine tests, parametrised seeds) enabled and passing;
`test_f04_*`, AT-004 and AT-008 files run unchanged except the docstring reword.
Gate: `factory/validate all`.

## Risks

- Reuse is not monotone, so the bound is looser than the old distinct bound; large libraries may
  stop at a budget with `exhaustive=false`. Mitigation: first dive is greedy, budgets unchanged,
  performance tests rerun. If a 500-recipe run is too slow per node, tighten only the candidate
  construction (do not change the budgets).
- A name's weight is the library-wide maximum, so a perishable variant in an unused recipe raises
  the weight of that name in every plan. Intended by the ADR; `reuse_score` takes the same weights.
- The plan page uses resolved names while `SuggestionService.place` still uses raw keys until T038;
  figures and placement may differ for classified suggestions until then.
- Existing unit tests encode the old objective; each changed assertion must keep its intent (the
  optimum, not a specific tie winner).
- `get()` now reads ingredient labels per page view when a provider is linked; one query, accepted.

## Decisions

Recorded in `factory/decisions.md` under "T036 Plan (RUN-2026-12-01-T036-PLAN)":

- `reuse_score(recipes, weights)` takes one library-wide `name_weights` mapping, so every caller agrees.
- `resolve` normalises canonical names (lower-case, collapsed spaces) before comparing.
- `plan_meals` gains `labels` and keeps T035's `meal_fit` mapping.
- `PlanOutcome.distinct` becomes `reuse`.
- No `avoid_recipe_ids` yet; one comparison helper is the single place T037 extends.
- `SuggestionService` placement stays on raw keys until T038.
- Upper bound: per-meal maximum recipe weight summed over remaining slots, less leftover-claimed slots.
- AT-024 is flipped to `enabled = true` in `acceptance.toml`.
- One-slot history tests assert the blocked recipe is absent, not a specific winner (all tie at 0).
