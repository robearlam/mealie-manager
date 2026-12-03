# T061 — Drop same-dish web recipes
Epic: E23
Milestone: M8
Depends on: None
Size: L
Priority: 90
Acceptance tests: AT-051

## Summary

A web recipe for a dish the library already has is not suggested or imported (PRD 007 C1,
ADR-020).

## Scope

In scope:
- `RecipeClassifier.classify_dish_names`, its prompt and strict parser, for all three providers.
- The normal form in `domain/dishes.py`.
- Revision `0012`: table `recipe_dish_names`, purged with the meal-fit rows.
- Dish names in the classification step (batches, cut-off split, failure notice).
- Naming web preview titles, the drop rule, and `dish_names` in the search request and prompt.
- `FakeClassifier` and `FakeUrlFinder` as listed in the docstring of
  `tests/acceptance/test_f50_same_dish.py`; the default dish name is the normalised title.
- The live provider smoke tests also ask for a dish name.

Out of scope: duplicates already inside the library; re-checking pending suggestions; classifying
the library on Find more; storing web titles' dish names.

## Acceptance Criteria

- [ ] AT-051 is enabled and passes.
- [ ] A dropped duplicate counts towards the shortfall and is excluded from later searches.
- [ ] A recipe imported during a run counts as in the library for the rest of that run.
- [ ] Existing meal-fit and ingredient labels are kept; after the upgrade only dish names are asked
      for.
- [ ] Find more matches against stored names; a failure to name a web title sets the plan's
      classification notice and checks that page by URL only.
- [ ] Unit tests cover the normal form and the parser; the migration test covers `0012`.
- [ ] The existing active acceptance tests pass unchanged.
- [ ] `factory/validate all` passes.

## Notes
