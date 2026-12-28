# ADR-012: Meal fit, ingredient matching and the reuse planner

## Status

Accepted (RUN-2026-12-01-PROJECT-ARCHREV)

Amends ADR-006 (Objective, Algorithm, Seed, "Manual swaps offer only recipes the rule allows"),
ADR-007 pipeline steps 6 and 7 (placement), and ADR-010 (what feeds the insight functions). Where
they conflict, this ADR wins. The rest of those ADRs stands.

Amended by ADR-019 (RUN-2026-12-03-PROJECT-ARCHREV): the upper bound uses the library-wide name
weights.

Amended by ADR-029 (preference points rank above reuse; swap order and placement) and ADR-032
(meals already in Mealie count towards reuse) (RUN-2026-12-28-PROJECT-ARCHREV).

## Context

PRD 003 C4, C5, C5b and C6: a cooked slot only takes a recipe that suits its meal; the plan maximises
weighted ingredient reuse instead of minimising distinct ingredients; ingredients match by canonical
name when classified; swaps follow reuse; Regenerate prefers recipes not in the plan being replaced.
The planner must stay pure and seeded, with the 500-recipe, 5 s performance budget. The figures on
the page (ADR-010) must agree with the planner.

## Decision

**Meal fit** (`domain/mealfit.py`, pure).

- `tag_meal_fit(tags) -> frozenset[Meal] | None`: looks at the recipe's `tags` for `breakfast`,
  `lunch`, `dinner`, `not a meal` (already lower-case). `None` when none is present; an empty set when
  `not a meal` is present (it wins); otherwise the set of meals named.
- `effective_meal_fit(tag_fit, ai_fit) -> frozenset[Meal]`: tag fit if not `None`, else the AI fit if
  there is one, else all three meals. An empty set means "not a meal".
- The planning service resolves it once per recipe and passes it to the planner as
  `PlannerRecipe.meal_fit`. With no provider and no tags every recipe fits everything, so existing
  behaviour is unchanged.
- Applies to cooked slots only. A leftover slot is filled by its source recipe whatever the target
  meal (ADR-006 stands). The manual-swap options (`plan_editing`, `GET .../options`) filter on the
  same fit for the slot's meal, as well as on variety.

**Ingredient matching** (`domain/ingredients.py`, extended). One function builds a resolver used by
the planner, `insights` and `suggestions`, so figures cannot disagree:

```python
@dataclass(frozen=True, slots=True)
class IngredientLabel:  # a stored classification
    canonical_name: str
    perishable: bool

def resolve(keys: Iterable[str], labels: Mapping[str, IngredientLabel],
            staples: frozenset[str]) -> dict[str, int]:
    """name -> weight for the non-staple ingredients of one recipe."""
```

- Name = the label's `canonical_name` if the key is classified, else the key itself.
- A key is dropped as a staple if the key or its canonical name is in `staples`.
- Weight = 2 if any key resolving to that name is perishable, else 1 (so a name has one weight in
  a recipe; across recipes the weight of a name is the maximum seen, computed once per planning
  call).
- With empty `labels` the result is exactly today's key set with weight 1.
- Inputs `labels` is empty when no provider is linked (ADR-011).

**Reuse score** (`domain/reuse.py`, pure). `reuse_score(recipes) = sum((k - 1) * w)` over each name
used by `k >= 1` cooked recipes in the plan. A recipe in two slots counts twice. Leftover and empty
slots are not cooked. Both the planner and the suggestion placement call this one function.

**Objective** (replaces ADR-006's). Lexicographic, best first:
1. fewest empty slots;
2. fewest cooked slots whose recipe is in `PlanRequest.avoid_recipe_ids` (empty for a first
   generation);
3. highest reuse score;
4. the seeded candidate order.

The number of distinct ingredients no longer matters. Leftovers still get no weight.

**Algorithm** (`domain/planner.py`). Same depth-first branch and bound, same budgets (200 000
nodes, 5 s, injectable monotonic clock), same variety checks and leftover placement. Changes:

- Candidates for a cooked slot are the variety-allowed recipes whose `meal_fit` contains the slot's
  meal.
- State carries `count[name]`. The marginal gain of placing recipe `r` is the sum of `w(name)` over
  `r`'s names with `count[name] >= 1`. Candidates are shuffled with `Random(seed)`, then stably
  sorted by (avoid-set membership ascending, marginal gain descending), so the first leaf is greedy.
- A branch is pruned when its (empties, avoided) is worse than the best, or equal and
  `reuse_so_far + upper_bound(remaining slots)` cannot beat the best reuse. The upper bound must
  be admissible: for each remaining cooked slot, the largest total weight of any one eligible
  recipe's names, summed. (A tighter bound is allowed if it stays admissible.) Empties and avoided
  are monotone non-decreasing along a branch, so they prune directly.
- `exhaustive` on the plan keeps its meaning: false when a budget stopped the search.
- The 500-recipe performance test stays and is rerun on the new search; the budgets are the safety
  net, as before.

**Seed and Regenerate.** The seed only breaks ties after reuse. Regenerate still draws a new seed,
and now also passes `avoid_recipe_ids` = the distinct `mealie_recipe_id`s of cooked slots in the plan
it replaces. Web suggestions are found again, as today. Regenerating an old stored plan uses the same
rules. Examples: 6 recipes give the other 3; 4 recipes give the 4th plus 2 of the old (the slot is
never left empty to avoid an old recipe, because empties rank first); 3 recipes may repeat.

**Suggestion placement** (`domain/suggestions.py`, replaces ADR-007 step 7).
1. An empty slot the suggestion may fill (variety and meal fit allow) is `fill`, as before.
2. Otherwise, for each cooked slot whose meal the suggestion fits and that variety allows, compute
   the `reuse_score` of the plan with that slot's recipe replaced. The best slot (earliest on a
   tie) is `swap` if its score is strictly higher than the current plan's.
3. Otherwise `none` (an extra option, `no change to the shopping list`).

ADR-007 step 6 (must share a non-staple key with the plan, or fill an empty slot) now compares
resolved names. Before step 6 the suggestion service classifies the suggestion (ADR-011): not a meal,
or fit that includes none of the plan's meals, drops it. A classification failure leaves it fitting
every meal.

**Insights** (ADR-010 amendment). `plan_insights` and `suggestion_saving` keep their signatures
and wording but receive per-slot resolved name sets (from `resolve`) instead of raw keys; the
`shared-<key>` testid carries the resolved name (so `shared-chicken breast`). The service builds the
resolver from the cache when a provider is linked. `suggestion_saving` is still
`new_to_buy - current_to_buy`.

## Consequences

- With no provider and untagged recipes, only the objective's ordering changes (A + D now beats
  A + B, no tie). AT-002 to AT-018 assertions hold, as the intake checked.
- Reuse is not monotone the way "distinct" was, so pruning relies on the bound; on large libraries
  the result stays anytime and `exhaustive=false` is possible.
- One resolver means a mixed plan (some keys classified, some not) still counts consistently.
- Meal fit never changes stored plans; it applies at the next generate, regenerate or swap.

## Alternatives Considered

- **Keep minimising distinct ingredients with perishable weights:** the PRD rejects it (five small
  unrelated recipes beat mains that share half their ingredients).
- **Local search or an ILP solver for the reuse objective:** same objections as ADR-006.
- **Penalise old recipes inside the reuse score:** blurs two priorities; the PRD orders them strictly.
- **Filter ineligible recipes at the repository layer:** hides rules from the pure planner and the
  unit tests.
