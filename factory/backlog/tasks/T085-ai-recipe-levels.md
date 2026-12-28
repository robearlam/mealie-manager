# T085 — Give recipes levels from the AI, including cost
Epic: E34
Milestone: M17
Depends on: T084
Size: M
Priority: 30
Acceptance tests: AT-080

## Summary

With a provider linked, recipe classification also returns calorie, protein and cost levels, so
recipes without nutrition figures have levels and "Lower cost" works (PRD 014 C3, N1, ADR-029).

## Scope

In scope:
- `classify_recipes` keeps its name and arguments and returns `RecipeLabels` (`meals`, `levels`);
  the one request asks for the three levels and states the calorie and protein ranges and what
  cost means, for all three adapters.
- Levels stored in `recipe_ai_levels`; a recipe needs classification when its meal-fit row or its
  levels row is missing or stale; a row of unknown levels counts as done; a failed batch writes
  nothing; levels are purged with the other labels and not read without a provider with a model.
- Mealie's level wins, measure by measure; AI levels reach the planner, swap options and chips.
- `FakeClassifier.levels` as the testing standard names it.

Out of scope: web preview levels and the drop rule (M18), a separate request for levels, storing
any other AI text.

## Acceptance Criteria

- [ ] AT-080 is enabled and passes.
- [ ] respx tests for each adapter assert that the recipe request states the calorie and protein
      ranges and what cost means.
- [ ] Unit tests cover parsing: a level missing or not one of the three words is not known and the
      rest of the entry is kept; an entry with bad `meals` is dropped as before.
- [ ] A failed re-classification keeps the stored meal fit.
- [ ] The live smoke tests expect levels in the recipe reply.
- [ ] The earlier classification tests pass unedited, and `factory/validate all` passes.

## Notes

Longer replies may be cut off more often; the existing batch splitting must still apply.
