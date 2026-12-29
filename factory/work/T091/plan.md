# Task Plan — T091: Show counted meals in chips, swaps and the web search

Task: T091
Run: RUN-2026-12-29-T091-PLAN
Date: 2026-12-29

## Goal

The meals already in Mealie that a plan counted also show in its shared-ingredient chips and
figures, block and rank its swap options, and influence web suggestion placement, card highlighting
and the web search. They are still never bought, saved or changed (PRD 014 N4, ADR-032).

## Acceptance Criteria

PRD acceptance test: AT-083 (`tests/acceptance/test_f82_reuse_mealie_meals.py`, all ten skip
markers removed, assertions unchanged).

1. `×N` on a slot chip counts each planned recipe slot and each counted meal that uses the name (the
   same recipe counted twice is two).
2. A name is shared only if at least one planned recipe uses it and planned plus counted uses are
   2 or more. A name used only by counted meals gets no chip and is not in `summary-shared`.
3. "To buy", the suggestion saving, the leftovers figure, the preference figures and level chips,
   and the shopping list ignore counted meals.
4. With `no_repeat_days` above 0, a recipe is not a swap option (and a POST swap of it is refused)
   for a slot closer than that to any stored counted date of it, before or after. At 0, counted
   meals block nothing.
5. On a plan with preferences, the swap-option reuse score includes counted meals' ingredients.
6. Suggestion placement scores reuse with the counted names included, both for the current plan and
   for each candidate swap.
7. The ingredient list given to `find_recipe_urls` includes counted names (resolved, staples
   dropped).
8. A suggestion card marks an ingredient as shared when a planned or a counted recipe uses it.
9. None of the above reads Mealie on a page view or an edit: it all uses `plans.counted_meals`.
10. A plan with no counted meals shows and behaves as before, and `factory/validate all` passes.

## Design

No new pages, routes, form fields, markup, styles, data model or migration. Existing chips, figures,
cards and the `counted-meals` line carry the change. The `find_recipe_urls` signature does not
change. Internal signatures:

- `domain/insights.py`:
  `plan_insights(slots, recipe_keys, staples, counted: Sequence[str] = ())`, where `counted` is one
  recipe id per counted meal, repeats kept. Count planned names as now; `to_buy` is the number of
  planned names. Then add each counted recipe's names (minus staples) to the counts of names already
  planned only. `shared_counts` is the planned names with a total of 2 or more. An id not in
  `recipe_keys` adds nothing. Update the `PlanInsights` and function docstrings.
- `domain/suggestions.py`:
  `place(..., locked=..., points=..., counted: Sequence[Collection[str]] = ())`, one collection of
  resolved names per counted meal. `score()` appends them to the cooked names in both the current
  and the swapped case. They are never slots, never targets and add no points. Weights stay as now
  (counted recipes are library recipes, so they are already in `resolved`).
- `db/repositories.py`: `stored_counted(plan: Plan) -> tuple[CountedMeal, ...]`, the inverse of
  `_counted_rows` (`date.fromisoformat`). Services use this rather than reading the JSON keys.
- `suggestion_saving` and `preference_figures` are unchanged.

## Approach

Read the stored list once per use and pass it down to the three pure functions that already do the
work (`plan_insights`, `swap_options` via `plan_cooks`, `place`). Nothing is re-implemented and no
Mealie call is added.

- `services/planning.py`
  - `PlanService.get`: `counted = stored_counted(plan)`; pass the ids to `plan_insights` and to
    `_suggestion_views`. `PlanView.counted` can be built from the same tuple's names.
    `_shared` needs no change: it reads `insights.shared_counts`.
  - `_suggestion_views`: the set given to `shared_ingredients` is `plan_keys` plus the union of
    `recipe_keys.get(id, frozenset())` over the counted ids. `suggestion_saving` still gets only
    `states`.
- `services/plan_editing.py`
  - `_allowed`: **only when `no_repeat_days > 0`**, append each counted meal's date to
    `plan_cooks[recipe_id]`. The guard is required: `swap_allowed` treats any cook as blocking when
    N is 0, so adding them unguarded would block at 0.
  - `_rank`: extend `others` with `names[meal.recipe_id]` for each counted meal whose id is in
    `names`. It still returns None without preferences.
- `services/suggestion.py`
  - `_Run`: add `counted: tuple[Mapping[str, int], ...] = ()`.
  - `_start`: build it from `stored_counted(plan)` through `resolved` (skip ids not there). Add its
    names to `plan_keys`. Keep `cooked` as planned ids only, because `_library_points` uses it.
  - `_consider`: pass `counted=run.counted` to `place`. `_Run.reload` and `extend` need no change.

Discovery runs after the plan is committed, on create and on Regenerate, so it sees the fresh list.
Approval and auto-import swap through `PlanEditService`, so they get the date rule with no extra
code.

## Slices

1. `plan_insights` counted argument, with unit tests; `stored_counted`; wire `PlanService.get`
   (insights and card highlighting).
2. `place` counted argument with a unit test; wire `SuggestionService` (placement and search list).
3. Swap options: date rule and reuse score in `PlanEditService`, with integration tests.
4. Remove the ten `@pytest.mark.skip` lines from the F82 acceptance file (and the then unused
   `import pytest` only if nothing else uses it; the `parametrize` marker does). Run
   `factory/validate all`.

## Test Plan

Unit (`tests/unit/test_insights.py`):
- counted meals raise `×N` (including the same id twice) and make a once-planned name shared;
  `to_buy` is unchanged (criteria 1, 2, 3)
- a name used only by two counted meals is not shared; a counted staple is ignored; an unknown
  counted id adds nothing (2, 10)
- `suggestion_saving` for a FILL with an ingredient that only a counted recipe has is still +1, with
  that recipe present in `recipe_keys` (3)

Unit (`tests/unit/test_suggestions.py`): `place` returns NONE without `counted` and SWAP with it,
for the same suggestion and slots (6).

Integration (`tests/integration/test_plan_counted.py`, through routes):
- swap option blocked by a counted date: counted "Chicken salad" at dinner, `no_repeat_days=7`, a
  lunch plan with at least two other recipes. `GET .../options` omits the salad and a POST swap of it
  changes nothing. After `set_planning(no_repeat_days=0)` the options include it (4)
- swap ranking: a plan with a preference and recipes with no levels (equal points); the option that
  shares with the counted meal is listed before one that sorts earlier by name (5)
- placement with a counted name: library "Lentil soup" (lentils, carrot) and "Stir-fry" (peppers,
  rice), Stir-fry counted at dinner on the plan date, `no_repeat_days=7`, one lunch. A web URL with
  peppers and rice gets `data-placement="<date>-lunch"`, and its chips have `data-shared="true"`
  although no planned recipe uses them (6, 8)
- the same plan view reads Mealie's meal plan no more times than before (`_reads`) (9)

Acceptance: AT-083, which covers `shared-chicken` `×2` with `summary-to-buy` 3, the unticked case,
save, and the search ingredient list (1, 3, 7).

Regression: the existing insights, suggestion, swap and plan tests pass unchanged (10).

## Risks

- `no_repeat_days=0` trap in `_allowed`, described above; the integration test covers it.
- Passing counted ids into `cooked` in `SuggestionService._start` would let counted meals affect
  preference points; keep the two lists apart.
- The stored list can be out of date until Regenerate. This is expected (ADR-032).

## Decisions

- Swap options without plan preferences stay in name order; counted ingredients enter the reuse
  score only where options are already ranked by it. ADR-032 adds counted names to the score and
  does not add a new ordering.
- A stored counted meal whose recipe has left the library cache adds no ingredients to chips,
  ranking, placement or search, and still blocks its dates by recipe id. Ingredients are not stored
  with the plan, and Regenerate refreshes the list.
