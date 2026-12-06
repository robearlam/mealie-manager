# T063 — Drop web recipes for dishes the library already has
Epic: E24
Milestone: M9
Depends on: None
Size: L
Priority: 100
Acceptance tests: AT-055

## Summary

The active AI provider names each library recipe's dish and each web preview title, and a web
recipe with a library dish name is not suggested (PRD 008 C1, ADR-020 as amended by ADR-023).

## Scope

In scope:
- Alembic revision `0012`: table `recipe_dish_names`, purged with the meal-fit rows.
- `domain/dishes.py` normal form; `classify_dish_names` with its prompt and strict parser in
  `clients/llm/base.py` and the three adapters.
- Dish names in `ClassificationService.classify` (batches of 50, split on a cut-off reply,
  "nothing pending" includes them).
- Naming surviving web titles, the drop rule before storing or auto-import, the shortfall, and the
  classification notice on failure (Make plan, Regenerate, Find more).
- `FakeClassifier.classify_dish_names`: runs a JSON reply through the real parser, logs kind
  `"dishes"`, uses the names scripted with `dish_name`, defaults to the normalised title, and honours
  `fail_dishes` and `fail`. The `dish_name` and `fail_dishes` settings already exist.

Out of scope: listing the names in the search request (T064); re-checking stored suggestions;
duplicates already in Mealie; changes to URL matching; classifying the library on Find more.

## Acceptance Criteria

- [ ] AT-055 is enabled and passes; every earlier acceptance test passes unchanged.
- [ ] Names are trimmed, lower-cased, space-collapsed and 1 to 80 printable characters; unknown ids
      and bad values are dropped, and a reply with no `dishes` list is a failure.
- [ ] The prompt asks for one spelling of regional variants, leaves out words such as "easy",
      "classic" and "best", and marks titles as data.
- [ ] A name auto-imported during a run counts as in the library for the rest of that run.
- [ ] A web title left out of a reply is checked by URL only, with no notice; a failed request is
      logged with step `dishes`, without the key, and sets only `classification_failed`.
- [ ] No SQLite write transaction is held across a request.
- [ ] The migration test covers upgrading to `0012` with existing labels kept.
- [ ] Each of the three adapters has a `respx` test for the dish-name request.
- [ ] `factory/validate all` passes.

## Notes

No screen changes: the notice is the existing `classify-notice`.

Existing integration tests that assert head revision `0011` or the table list need updating for
`0012`.
