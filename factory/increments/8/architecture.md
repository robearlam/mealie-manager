# Architecture Review — Increment 8

Date: 2026-12-04

## Summary

The architecture holds, with one change. ADR-020 already designs C1 (never built) and its data,
classification step, web-title naming, drop rule and Find more choices are confirmed against the
current code. Its one fault is the finder signature, which would break AT-044. ADR-023 replaces it:
`find_recipe_urls` is unchanged and the library's dish names reach the search through a new
`avoid_dishes` method on `RecipeUrlFinder`. There are no stack changes; the one schema change is
Alembic revision `0012` (ADR-020).

| Behaviour | Decision |
|---|---|
| Stored dish name per library recipe, reclassified on change, purged with the recipe | ADR-020 (Data, Classification step) |
| Dish-name request and strict parser, normal form | ADR-020 (Port, Normal form) |
| Web title named and duplicate dropped before storing or auto-import; counts as dropped | ADR-020 (Web titles, Drop rule) |
| Search request lists the library's dish names | ADR-023 (replaces ADR-020 Search) |
| Failure: URL matching only, classification notice | ADR-020, clarified by ADR-023 |
| Find more matches stored names only | ADR-020 (Find more) |

Notes for planning:

- `ClassificationService.classify` still stops at the first failed step, so a recipe or ingredient
  failure leaves library dish names for the next run, and that run shows that step's notice.
- "Nothing pending" must include dish names, or the first run after the upgrade would skip them.
- Integration tests that assert head revision `0011` or the table list need updating.

## ADR Changes

- New: `ADR-023-pass-library-dish-names-beside-the-finder-call.md`. Amends ADR-020 and ADR-007.
- ADR-020: Status notes the amendment; still Accepted. Nothing is superseded.

## Contract Impact

- `tests/acceptance/test_f43_find_more.py` — `find_recipe_urls`: design keeps it working — signature and call unchanged; names go through the new `avoid_dishes`, which the test does not replace
- `tests/acceptance/test_f38_progress_overlay.py` — `find_recipe_urls`: design keeps it working — signature and call unchanged
- `tests/acceptance/test_f38_progress_overlay.py` — `classify_recipes`: design keeps it working — unchanged; dish names use the new `classify_dish_names`, requested after recipes and ingredients
- `tests/acceptance/test_f02_llm_providers.py` — `FakeUrlFinder.calls`: design keeps it working — `FinderCall` only gains `dish_names` with a default
- `tests/acceptance/test_f20_single_provider.py` — `FakeUrlFinder.calls`: design keeps it working — only a defaulted field is added
- `tests/acceptance/test_f26_model_errors.py` — `FakeUrlFinder.calls`: design keeps it working — only a defaulted field is added
- `tests/acceptance/test_f28_model_picker.py` — `FakeUrlFinder.calls`: design keeps it working — `avoid_dishes` records no call
- `tests/acceptance/test_f30_change_model.py` — `FakeUrlFinder.calls`: design keeps it working — only a defaulted field is added
- `tests/acceptance/test_f34_suggestion_target.py` — `FakeUrlFinder.calls`: design keeps it working — one entry per search as today; default dish names are the titles, so no unrelated page is dropped
- `tests/acceptance/test_f27_classification.py` — `FakeClassifier.requests`: design keeps it working — dish requests have their own kind `"dishes"`; stored library names are not requested again
- `tests/acceptance/test_f35_ingredient_batches.py` — `FakeClassifier.requests`: design keeps it working — filtered by kind `"ingredients"`; `fail_ingredients` and `cut_off_above` do not affect dish requests
- `tests/acceptance/test_f20_single_provider.py` — `FakeClassifier.requests`: design keeps it working — dish requests carry the same provider
- `tests/acceptance/test_f28_model_picker.py` — `FakeClassifier.requests`: design keeps it working — dish requests carry the same model, and none are made without one

## Stack Changes

None.

## Standards Changes

- `testing-standard.md`: dish requests are logged in `requests` with kind `"dishes"`,
  `fail_dishes`, and `FakeUrlFinder` records the names (ADR-023).
- `design-standard.md`: dish names reach a search through `avoid_dishes` (ADR-023).
- `AGENTS.md`: the same-dish convention names `avoid_dishes`.
