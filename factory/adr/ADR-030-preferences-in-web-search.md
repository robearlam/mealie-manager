# ADR-030: Preferences and meals in the web search

Date: 2026-12-28

## Status

Accepted (RUN-2026-12-28-PROJECT-ARCHREV)

Amends ADR-007 (finder protocol, pipeline) and ADR-023 (something else is passed beside the call).

## Context

PRD 014 C4: the search request states the ticked preferences and the meals planned, previews get
levels, and a preview that matches badly is dropped. An earlier active acceptance test replaces
`find_recipe_urls` with a stand-in that takes exactly its four parameters (ADR-023).

## Decision

**Finder.** `find_recipe_urls` keeps its signature and call. `RecipeUrlFinder` gains, beside
`avoid_dishes`:

`prefer(preferences: Sequence[Preference], meals: Sequence[Meal]) -> None`

It replaces what later searches say, and makes no request. `FinderMixin` implements it for the
three adapters. `build_prompt` gains `preferences=()` and `meals=()`; it adds the fixed words
"low in calories", "high in protein", "cheap to make" for the ticked ones, and names the meals.
`SuggestionService` calls it before every search.

**Preview levels.** From `ScrapePreview.nutrition`, else from the levels that
`classify_suggestion` returns (`SuggestionLabels.levels`), by the merge in ADR-029. It is the same
single request that gives the meal fit. A failed request leaves the levels not known.

**Drop rule.** After the meal-fit drop and before placement and any auto-import: a preview with 0
points on any ticked preference is dropped. It is not stored, its URL stays in the run's `seen`,
and it counts towards the shortfall like any other drop. A level not known is kept.

**Data** (revision `0014`): `suggestions.levels`, a JSON object, default `{}`, of measure to
`{"level", "source"}`. Cards show chips from it through `domain/insights.py`.

**Fake.** `FakeUrlFinder.prefer` keeps both values and `find_recipe_urls` copies them into
`FinderCall.preferences` and `FinderCall.meals` (default `()`).

## Consequences

- With nothing ticked, the only change to the request is the meals line.
- If Mealie's test-scrape returns no nutrition, previews use AI levels only; the contract test
  settles this and the outcome is recorded as a decision.

## Alternatives Considered

- **New arguments to `find_recipe_urls`:** breaks the earlier stand-in.
- **Ask the provider to filter and trust it:** the app could not apply the drop rule.
