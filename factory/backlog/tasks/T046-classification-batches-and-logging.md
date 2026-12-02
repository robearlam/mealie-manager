# T046 — Classification batches, failure message and logging
Epic: E16
Milestone: M6
Depends on: None
Size: M
Priority: 90
Acceptance tests: AT-036

## Summary

Ingredient classification finishes on a real library, an ingredient-only failure has its own
message, and classification failures are logged (PRD 005 C3, ADR-016).

Design: factory/design/screens/plan-review.png

## Scope

In scope:
- `LlmTruncatedError`, raised by all three adapters before parsing (respx tests for each).
- `ClassificationService` halves a cut-off batch and retries each half, down to one item, for
  recipe batches, ingredient batches and a suggestion's keys. `INGREDIENT_BATCH_SIZE = 80`.
- `recipes_failed` and `ingredients_failed` on the result; Alembic revision `0009` adds
  `plans.ingredients_failed` and `plans.discovery_status` (used by T050) with a migration test.
- The message "Couldn't sort some ingredients with <Provider>; shared ingredients may be missed
  for now." in `classify-notice`.
- One warning log per classification failure: provider, model, step, error class. Never the key,
  response body or reply text.
- `FakeClassifier.cut_off_above` and `fail_ingredients` (contract in
  `tests/acceptance/test_f35_ingredient_batches.py`).

Out of scope: the reply format and parsers, web-search logging (T047).

## Acceptance Criteria

- [ ] AT-036 is enabled and passes; AT-028 still passes unchanged.
- [ ] A single item that is still cut off counts as a failure of its step and does not loop.
- [ ] A recipe-step failure still ends the run and shows only today's message.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes
