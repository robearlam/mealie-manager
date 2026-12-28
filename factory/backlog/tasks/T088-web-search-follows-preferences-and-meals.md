# T088 — Tell the web search the preferences and meals, and drop bad matches
Epic: E35
Milestone: M18
Depends on: T085
Size: M
Priority: 30
Acceptance tests: None

## Summary

The web search asks for recipes that match the plan's preferences and meals, every preview gets
levels, and a preview that matches badly is dropped and asked for again (PRD 014 C4, N1, ADR-030).

## Scope

In scope:
- `RecipeUrlFinder.prefer(preferences, meals)` beside `find_recipe_urls`, whose signature and call
  do not change; `FinderMixin` for all three adapters; `build_prompt` gains the fixed words "low in
  calories", "high in protein", "cheap to make" and the meal names. `SuggestionService` calls
  `prefer` before every search, from Make plan, Regenerate and Find more.
- `ScrapePreview.nutrition`, read by `MealieClient.test_scrape` from `nutrition.calories` and
  `nutrition.proteinContent`.
- Preview levels: Mealie's figure wins, else the levels of the same `classify_suggestion` request
  that gives the meal fit.
- The drop rule: 0 points on any ticked preference, after the meal-fit drop and before placement and
  auto-import. An unknown level is kept.
- Revision `0014`: `suggestions.levels`, JSON, default `{}`.
- `FakeUrlFinder.prefer`, `FinderCall.preferences` and `FinderCall.meals`, as the testing standard
  names them.

Out of scope: chips on cards, placement by points, levels on an imported recipe (all T089).

## Acceptance Criteria

- [ ] respx tests for each adapter assert the fixed words and meal names in the search request, and
      that nothing ticked adds only the meals.
- [ ] Integration tests: a high-calorie preview with "Lower calorie" is not stored or imported, its
      URL is excluded from the next search, and the shortfall is asked for; an unknown level is
      kept; a Mealie figure wins over the AI's; no preference drops nothing.
- [ ] A unit test feeds `test_scrape` a preview with a schema.org `nutrition` object, and one
      without.
- [ ] The migration test upgrades existing suggestions to `0014` with empty levels.
- [ ] The live smoke test for Make plan reports whether real previews carried nutrition.
- [ ] The earlier search tests, including the `find_recipe_urls` stand-in of AT-044, pass unedited,
      and `factory/validate all` passes.

## Notes

There is no contract test for preview nutrition: Mealie v2.8.0 refuses to scrape local addresses
(ADR-017, `tests/contract/test_mealie_scrape.py`), so CI cannot produce a preview. Do not add
`nutrition` to the recorded reply by hand. ADR-030 already makes the AI the fallback.
AT-081 stays skipped until T089.
