# ADR-029: Recipe levels and plan preferences

Date: 2026-12-28

## Status

Accepted (RUN-2026-12-28-PROJECT-ARCHREV)

Amends ADR-004 (tables), ADR-005 (Mealie client carries nutrition), ADR-011 (recipe
classification also returns levels), ADR-012 (objective, swap order, placement) and ADR-010 (new
figures). Where they conflict, this ADR wins.

## Context

PRD 014 C1, C2, C3, N1 and N2: every library recipe and web preview has a calorie, protein and
cost level, the user ticks preferences, and the planner ranks by preference points before
ingredient reuse. Calorie and protein come from Mealie's nutrition text when it has a number,
otherwise from the AI; cost is always from the AI. With nothing ticked, the plan for a seed must
not change.

## Decision

**Domain** (`domain/levels.py`, pure). `Level` (`low|medium|high`), `Preference`
(`lower_calorie|higher_protein|lower_cost`, in that order), `LevelSource` (`mealie|ai`), and
`RecipeLevels` (per measure a level and source, or none). It holds, and only it holds:

- the first number in a nutrition value (a comma followed by three digits is a thousands
  separator; no number means missing);
- the calorie thresholds (400 or less low, over 400 to 650 medium, over 650 high) and protein
  thresholds (25 g or more high, 10 g to under 25 g medium, under 10 g low);
- the merge: Mealie's level wins over the AI's, measure by measure;
- preference points: per ticked preference 2 at the wanted level, 1 at medium or not known, 0 at
  the unwanted level.

**Mealie client.** `RecipeDetail` and `ScrapePreview` gain
`nutrition: Nutrition = Nutrition()` (`calories: str | None`, `protein: str | None`), read from
`nutrition.calories` and `nutrition.proteinContent`. A number is accepted as its text. Any other
shape means missing. The figures are never written to Mealie or stored; only levels are.
`Recipe` (planner input) gains the Mealie-derived levels, defaulting to none.

**Data** (revision `0013`):

| Table / column | Change |
|---|---|
| `recipe_cache.calorie_level`, `protein_level` | new nullable: Mealie's levels |
| `recipe_ai_levels` | new: `mealie_id` PK, `calorie`, `protein`, `cost` (nullable), `source_updated`, `classified_at`; purged with the other labels |
| `app_settings.nutrition_reread_done` | new bool, default false |
| `plans.preferences` | new JSON list, default `[]` |

The table or column a level is in says where it came from.

**One-off re-read.** `PlanService` reads every recipe's detail while either `tags_reread_done` or
`nutrition_reread_done` is false, and sets both after a read with no failed detail. One detail read
serves both.

**Classification.** `RecipeClassifier.classify_recipes` keeps its name and arguments and returns
`dict[str, RecipeLabels]` (`meals`, `levels`). The one recipe request asks for `meals`, `calorie`,
`protein` and `cost`, and states the calorie and protein ranges and what cost means. An entry with
bad `meals` is dropped, as today. A level that is missing or not one of the three words is not
known; the rest of the entry is kept. A recipe needs classification when its meal-fit row **or**
its `recipe_ai_levels` row is missing or stale, so a library classified before the upgrade is
classified once more. A row of unknown levels counts as done. A failed batch writes nothing, so
the stored meal fit stays. Without a provider with a model, AI levels are not read.

**Planner.** `plan_meals(..., points: Mapping[str, int] | None = None)` (recipe id to points).
`PlanOutcome` gains `points`. The objective is: fewest empties, fewest avoided, **most points over
cooked slots**, most reuse, seeded order. Candidates sort by (avoided, points descending, gain
descending). A branch is pruned on points only when its bound is below the best, and on reuse only
when the points bound equals the best. The points bound must be admissible and must not count a
recipe more often than the variety rule allows it in the plan (once when `no_repeat_days` is 0),
less the uses already made; a looser bound leaves reuse unable to prune. With no points every
value is 0 and the search, node for node, is today's.

**Service.** `PlanRequest` gains `preferences: tuple[Preference, ...] = ()`. `lower_cost` is
dropped on Make plan when no provider with a model exists. A stored `lower_cost` stays on
Regenerate and scores 1 (not known).

**Swap options.** `swap_options` takes a keyword-only rank per recipe id. With preferences on the
plan: points descending, then the plan's reuse score with that recipe in the slot, descending,
then name. With none: name order, as today.

**Placement.** `SuggestionFit` gains `points: int = 0` and `place` takes the library's points. A
swap is chosen on (total points, reuse) and only when strictly better than the plan's now; ties go
to the earlier slot. Filling an empty slot is unchanged.

**Figures and chips** (`domain/insights.py`). One function gives a recipe's chips for the ticked
preferences (nothing for a level not known), one gives `N of M` per preference, M being the cooked
slots. Text: `Low|Medium|High calorie|protein|cost`, plus ` (est.)` when the source is the AI.
Leftover and empty slots have none. The plan page shows the preferences in their own element beside
the heading; the heading text does not change.

**Suggestions.** Levels are stored on the suggestion (revision `0014`, ADR-030). On import the
suggestion's AI levels are written to `recipe_ai_levels` with the read-back recipe's
`date_updated`, so the slot shows them at once. The next classification may replace them.

## Consequences

- The first run after the upgrade reads every recipe and classifies every recipe again.
- With a preference ticked the planner favours more cooked slots over leftovers, as the PRD says.
- Recipe replies are longer, so batches may be cut off and split more often.
- Mealie's figures are taken as per serving; kJ values or recipe totals give wrong levels.

## Alternatives Considered

- **Add points to the reuse score:** the PRD ranks them strictly.
- **A separate request for levels:** doubles the requests for the same input.
- **Level columns on `recipe_classifications`:** an imported recipe has no meal fit yet, and a
  stale or missing levels row is a clearer "needs levels" mark than a flag.
- **Store Mealie's figures:** the PRD stores levels only.
- **A new method `classify_recipe_levels`:** two methods for one request.
