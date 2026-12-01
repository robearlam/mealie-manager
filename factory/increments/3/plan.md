# Increment Plan — Increment 3

Date: 2026-12-01

## Overview

The change PRD (003, fixes from first real use) has one milestone, so it becomes **M4** after M3. It
is delivered in eight tasks (T032 to T039), ordered by dependency and risk.

1. **T032** lays the foundation everything else needs: the single Alembic revision (ADR-011) with
   all schema changes, one linked provider with an app-chosen model (`PREFERRED_MODELS`,
   `list_models`, `pick_model`), the `LlmModelNotFoundError` mapping, and the test-support updates
   (`link_provider` helper, `FakeUrlFinder.available_models` and `model_missing`, the test app's
   preferred list `m1, m2`). It removes the two AT-009 examples that C3 removes.
2. **T033** adds the classification layer: the `RecipeClassifier` port in each adapter,
   `FakeClassifier`, the `classification` service with its cache and batching, the plan-page notice
   and labels-only storage. It turns on AT-022; AT-028 waits for T038.
3. **T034** rebuilds the settings sections as cards with confirmed Remove and status-line-only Test
   responses (ADR-013). It can run in parallel with T035 once T033 is done.
4. **T035** adds Mealie tags and categories and the meal-fit rule, including manual swap options.
5. **T036** rewrites the planner objective to reuse and moves matching to canonical names.
6. **T037** (Regenerate) and **T038** (suggestion swaps and canonical figures) follow T036.
7. **T039** updates the live smoke tests and adds the settings browser flow.

Existing routes and test ids stay (intake Conflict 2), so the unchanged AT-001 and AT-009 examples
keep passing throughout.

## Acceptance Test Changes

- **New** (all `increment = 3`, milestone M4, in new files, pending until their task):
  - AT-019 C1 input retention, T034
  - AT-020 C2 Mealie card, T034
  - AT-021 C3 one provider, T034
  - AT-022 N1 model choice, T033
  - AT-023 C4 meal fit, T035
  - AT-024 C5 reuse planning, T036
  - AT-025 C5b reuse suggestions and canonical figures, T038
  - AT-026 C6 Regenerate, T037
  - AT-027 C7 model errors, T032
  - AT-028 N2 and C8 classification, T038 (T033 builds the service; the test also needs meal fit
    and suggestion classification)
- **Superseded:** AT-009 (`test_f02_llm_providers.py`) is superseded by AT-021, allowed by the C3
  row of the change intake's Behaviour Changes table. Only two of its tests are removed
  (`test_f02_edited_model_is_used_for_searches` and `test_f02_active_provider_is_the_one_used`). Its
  other tests (valid key, rejected key, masked key, AI-disabled notice) share the file, stay and
  keep passing; T032 removes only the two superseded tests' assertions.
- AT-003's registry title is reworded from "minimise distinct" to "maximise reuse" (C5). T036
  rewords the two stale docstrings in `test_f04_shared_ingredients.py` and changes no assertion.

## Tasks

M4: T032 Single provider and app-chosen model; T033 AI classification; T034 Settings cards and input
retention; T035 Meal fit; T036 Reuse planner; T037 Regenerate; T038 Suggestion swaps and canonical
figures; T039 Smoke tests and settings browser flow. Nothing is carried over from earlier
milestones.
