# T033 — AI classification
Epic: E9
Milestone: M4
Depends on: T032
Size: L
Priority: 20
Acceptance tests: AT-022

## Summary

When an AI provider is linked, generating or regenerating a plan first classifies the recipes and
ingredient keys that aren't classified yet (or whose Mealie updated time changed). The labels are
cached, a failure never blocks planning, and only labels and the chosen model are ever stored.
(ADR-011; PRD N2, C8, and the test of N1.)

## Scope

In scope:
- `RecipeClassifier` port in `clients/llm/base.py` beside `RecipeUrlFinder`:
  `classify_recipes(recipes) -> dict[id, frozenset[Meal]]` and
  `classify_ingredients(keys) -> dict[key, IngredientLabel]`, implemented by the Anthropic, OpenAI
  and Gemini adapters (no web-search tool; the chosen model). Strict parsing in `base.py`: meals in
  {breakfast, lunch, dinner}; canonical names trimmed, lower-case, at most 80 characters, no control
  characters; `perishable` a JSON boolean; unknown ids or keys, wrong types and extra fields
  dropped; an unparseable reply raises `LlmUnavailableError`. Recipe text is never kept.
- `services/classification.py`: load cached labels; a recipe needs classification when it has no
  row or its `source_updated` differs from Mealie's `date_updated`; an ingredient key when it has
  no row. Batches of at most 50 recipes or 200 keys, one request per batch. Upsert only parsed
  labels; a failed batch stores nothing and sets `failed`. Cached items are never re-requested.
  With no provider it returns empty labels and does not read the cache. Rows for recipes missing
  from Mealie are purged on library refresh. A recipe is sent as `(id, name, stored ingredient
  keys)`.
- Wire it into plan generation and regeneration (planning receives `ClassificationResult`; for now
  the labels are stored and made available, the planner uses them in T035 and T036). A failure
  sets `plans.classification_failed`, recomputed on regenerate; the plan page shows
  `Couldn't classify some recipes with <Provider>; they can fill any meal for now.` in
  `data-testid="classify-notice"`.
- `FakeClassifier` in `tests/fakes/fake_llm.py` and a `fake_classifier` fixture wired into the
  test `app` fixture. Contract (see the module docstring of `test_f27_classification.py`):
  `requests` (each with `kind`, `items`, `provider`, `model`), `meal_fit(name, *meals)`,
  `label(substring, canonical, perishable)`, `fail`, `hostile` and `hostile_text`. Unscripted
  recipes fit every meal; unscripted keys are their own canonical name, not perishable. Its models
  list works with `FakeUrlFinder.available_models`.
- Unit tests for parsing with hostile replies; integration tests for batching (50 and 200), the
  cache, the updated-time trigger, failure, and provider removal keeping the cache unused.

Out of scope: using labels in the planner, meal fit and figures (T035, T036, T038); classifying web
suggestions (T038); the settings UI.

## Acceptance Criteria

- [ ] AT-022 is enabled (`skip` markers removed, nothing else changed) and passes.
- [ ] AT-028 stays pending: it also needs meal fit (T035) and suggestion classification (T038),
      which turn it on. Its first-request, cache, edited-recipe, failure-notice and hostile-reply
      behaviours are covered here by integration tests with the same fake, and must already pass
      when T038 removes the markers.
- [ ] One classification request covers a 10-recipe library; a second Generate makes none.
- [ ] A classifier error gives a plan and the notice; hostile replies store labels only (test over
      every table).
- [ ] With no provider linked there are no classification requests and no cache reads.
- [ ] `factory/validate all` passes.

## Notes

Classification runs on the plan path, so keep it one transaction per batch and never let an
exception other than a handled `LlmError` escape.
