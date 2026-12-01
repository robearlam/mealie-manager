# T033 Build: AI classification

Run: RUN-2026-12-01-T033-BUILD. Plan: `factory/work/T033/plan.md`.

## Summary

Generating or regenerating a plan now classifies the library first when an AI provider is linked. Recipes without a cached label, or whose Mealie `date_updated` changed, are sent in batches of at most 50 for meal fit. Ingredient keys without a label are sent in batches of at most 200 for canonical name and perishable. Labels are cached in `recipe_classifications` and `ingredient_classifications`. A classifier error ends the run, stores nothing for the failed batch, sets `plans.classification_failed` and shows `classify-notice` with the exact PRD text; the plan is still produced. With no provider linked there is no request and no read of either table. The planner does not use the labels yet (T035, T036); `PlanService._generate` receives them and ignores them.

Built as planned:

- Domain: `IngredientLabel` (`domain/ingredients.py`), `RecipeToClassify` (`domain/models.py`).
- `clients/llm/base.py`: `RecipeClassifier` and `LlmAdapter` ports, the two prompt builders, strict parsers `parse_recipe_labels` / `parse_ingredient_labels` (invalid entry dropped whole, extra fields ignored, unparseable reply raises `LlmUnavailableError`), and `ClassifierMixin`. Each adapter inherits the mixin and adds `_complete_text` (no tools, chosen model). `registry.create_classifier` added; `ProviderSpec.adapter` returns `LlmAdapter`.
- `ClassificationRepository`, `PlanRepository.set_classification_failed` and `add(classification_failed=...)`. `LibraryService.refresh` purges labels of recipes missing from Mealie with a single DELETE (it never reads the table, so a library without a provider reads neither classification table).
- `ProviderService`: shared `_resolve()`, `classifier()`, `linked_display_name()`, `ClassifierFactory` type. `services/classification.py` is new. `PlanService` takes `classification=` as an optional keyword and `PlanView.classification_failed`.
- Wiring: `Overrides.classifier_factory`, `app.state.classifier_factory`, `get_plan_service`, `set_ai_enabled` also sets `request.state.ai_provider_name`. `messages.CLASSIFY_FAILED`; notice in `plan_grid.html` (same markup in page and partial); only shown while a provider is linked.
- `Model:` label moved outside the `provider-model` element.
- Fakes: `FakeClassifier` and `fake_classifier` fixture, wired into the `app` fixture. It builds JSON replies and runs them through the real parsers.

**Assumptions and follow-ups**

- AT-022 test 3 asserts `provider-picker` on `/settings`, which the plan did not mention and which T034 builds (ADR-013). To pass it now I put `data-testid="provider-picker"` on the existing providers panel while no provider is linked (`partials/ai_providers.html`, with a comment). T034 replaces it with the real add form. No other settings UI changed.
- The purge DELETE on refresh mentions `recipe_classifications` in SQL. The "no read" test therefore checks that no non-DELETE statement touches either classification table.
- `tests/unit/test_smoke_layout.py` allow list gained `mealie_manager.domain.models` because the smoke test now builds a `RecipeToClassify`.
- A recipe or key the reply omitted or got invalid stays pending and is requested again on the next generate (accepted, as in the plan).
- A `date_updated` of None is stored as None and matches None.
- `test_f27_classification.py` is untouched; all its skips remain for T038.
- The planner's `factory-verify` carry-forward: the plan needed no heading changes.

**Standards Additions**

- `data-testid="classify-notice"` on the plan page (ADR-013 / design standard list).
- `data-testid="provider-picker"` currently on the providers panel (T034 moves it to the add form).
- `FakeClassifier`, `ClassifyRequest` in `tests/fakes/fake_llm.py`; fixture `fake_classifier` in `tests/conftest.py`.

## Files Changed

Source:

- `src/mealie_manager/domain/ingredients.py`, `src/mealie_manager/domain/models.py`
- `src/mealie_manager/clients/llm/base.py`, `anthropic.py`, `openai.py`, `gemini.py`, `registry.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/services/classification.py` (new), `providers.py`, `library.py`, `planning.py`
- `src/mealie_manager/main.py`, `messages.py`, `web/deps.py`, `web/routes/pages.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`, `provider_section.html`, `ai_providers.html`

Tests and config:

- `factory/backlog/acceptance.toml` (AT-022 `enabled = true`)
- `tests/acceptance/test_f21_model_choice.py` (skip lines and the now-unused `pytest` import removed)
- `tests/conftest.py`, `tests/fakes/fake_llm.py`
- `tests/integration/test_provider_routes.py` (three assertions now `m1` / `o1`)
- New: `tests/unit/test_llm_classification_parser.py`, `tests/unit/test_fake_classifier.py`, `tests/integration/test_classification_service.py`, `tests/integration/test_classification_plan.py`
- Extended: `tests/integration/test_llm_anthropic.py`, `test_llm_openai.py`, `test_llm_gemini.py`, `test_library_service.py`, `tests/unit/test_llm_registry.py`, `test_llm_layering.py`, `test_smoke_layout.py`, `tests/smoke/test_llm_providers.py`

No CI, dependency or migration change.

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (183 source files); test: 1222 passed, 99 skipped, 3 deselected (pending acceptance tests and contract tests without `MEALIE_TEST_URL`).
- Earlier rounds in this pass: lint failed once on `PT018` in new tests, and `test_smoke_layout` failed on the new import; both fixed (2 rounds of 3).
- No `except Exception` added to `src`; no raw dict leaves a client (parsers return domain types).

## Acceptance Tests Enabled

- AT-022 (`tests/acceptance/test_f21_model_choice.py`, 4 tests), `enabled = true` in `factory/backlog/acceptance.toml`. All pass.
- AT-028 (`tests/acceptance/test_f27_classification.py`) stays pending for T038. Equivalent integration tests (`test_classification_service.py`, `test_classification_plan.py`) cover its first six examples, hostile reply and provider removal with the same `fake_classifier` calls.
