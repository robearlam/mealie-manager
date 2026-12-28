# ADR-032: Meals already in Mealie count towards reuse

Date: 2026-12-28

## Status

Accepted (RUN-2026-12-28-PROJECT-ARCHREV)

Amends ADR-006 (variety), ADR-008 (form field), ADR-010 (insights) and ADR-012 (reuse).

## Context

PRD 014 N4: recipe entries already in Mealie's meal plan on the plan's dates add their
ingredients to reuse and count as cooks, but are not bought, saved or changed.

## Decision

**Form.** `reuse_existing` checkbox, value `on`. `GET /` ticks it when the query has no `start`;
a POST without it is unticked. `PlanRequest.reuse_existing: bool = False`.

**What counts** (pure function in `domain/`): a Mealie entry with a `recipe_id` that is in the
library cache, dated on a plan date, whose (date, entry type) is not one of the plan's slots. The
same recipe twice is two meals. Fetched with `MealieClient.mealplans` over the plan's dates when
the box is ticked, apart from the history fetch; a failure behaves like a history failure.

**Data** (revision `0014`): `plans.reuse_existing` bool default false, and `plans.counted_meals`
JSON list of `{date, meal, recipe_id, name}`, default `[]`. Regenerate reads Mealie again.

**Planner.** `plan_meals(..., counted: Sequence[tuple[str, date]] = ())`. Counted recipes seed
the name counts and the reuse score, never the slots or the points. When `no_repeat_days` is above
0, a recipe may be cooked on a day only if it is at least that far, before or after, from every
counted date of it. At 0 they block nothing. The reuse bound is unchanged.

**Elsewhere.** Swap options apply the same date rule to the stored counted meals (only when
`no_repeat_days` is above 0). Placement and the search's ingredient list include the counted
names.

**Insights.** `plan_insights` takes the counted recipe ids. `×N` counts include them; "shared
across meals" is the names that at least one planned recipe uses and that are used twice or more
overall. "To buy" and the suggestion saving look at planned recipes only. Suggestion cards mark
counted ingredients as shared.

**Page.** `Counting N meals already in Mealie: <names>` under the grid (`1 meal`); nothing when
none.

## Consequences

- With the box unticked no extra request is made and plans are as before.
- The stored list can go out of date until Regenerate.

## Alternatives Considered

- **Treat them as fixed slots:** they would be saved, bought and scored for points.
- **Re-read Mealie on each page view:** chips would change between edits.
