# T046 build record (RUN-2026-12-02-T046-BUILD)

## Summary

All six plan slices are implemented.

- The three adapters raise `LlmTruncatedError` from `_complete_text` before parsing.
- `ClassificationService` halves a cut-off recipe batch, ingredient batch or suggestion key request,
  storing and committing each piece. `INGREDIENT_BATCH_SIZE` is 80.
- The result carries `recipes_failed` and `ingredients_failed`. The plan stores both, and the plan
  page shows the matching message in `classify-notice`.
- Each classification failure logs one warning with provider, model, step and error class name.
- Revision `0009` adds `plans.ingredients_failed` and `plans.discovery_status` (schema only).

Carry-forward: `factory-verify headings task-plan.md` lists Goal, Acceptance Criteria, Design,
Approach, Slices and Test Plan. The plan has all of them.

CI: no change. No new dependency.

Commit: `86bb625`.

## Files Changed

Source (under `src/mealie_manager/`):

- `clients/llm/base.py`, `anthropic.py`, `openai.py`, `gemini.py`
- `services/classification.py`, `services/planning.py`
- `db/models.py`, `db/repositories.py`
- `db/migrations/versions/0009_ingredients_failed_discovery_status.py` (new)
- `messages.py`, `web/routes/pages.py`

Tests and backlog:

- `tests/fakes/fake_llm.py`, `tests/unit/test_fake_classifier.py`
- `tests/integration/test_llm_anthropic.py`, `test_llm_openai.py`, `test_llm_gemini.py`
- `tests/integration/test_classification_service.py`, `test_classification_plan.py`,
  `test_migrations.py`
- `tests/acceptance/test_f35_ingredient_batches.py` (skip markers removed only)
- `factory/backlog/acceptance.toml`

## Validation Evidence

One round, no fixes needed.

`factory/validate all`: PASS (3/3)

- lint (`ruff check`, `ruff format --check`): PASS, 216 files already formatted
- typecheck (`mypy`): PASS, no issues in 211 source files
- test (`pytest`): PASS, 1575 passed, 27 skipped, 9 deselected, 3 warnings. The skips shown in the
  output tail include contract tests (`MEALIE_TEST_URL` not set).

`factory/validate screens`: did not run. It exits 1 with "not configured in factory.toml
[validate]".

Not verified:

- Criterion 12 (the notice at desktop and phone width) was not checked visually. No screenshot test
  was added, because the screens check is not configured. No template or CSS changed: the new text
  uses the existing `role="status"` `classify-notice` element. QA should view it.
- The providers' cut-off signals are tested against mock transports only. The live smoke tests were
  not run.

## Acceptance Tests Enabled

- AT-036 (`tests/acceptance/test_f35_ingredient_batches.py`): markers removed, `enabled = true`,
  passing in the run above.
- AT-028 (`test_f27_classification.py`) is unchanged and was part of the same passing run.

## Assumptions and Follow-ups

- `set_classification_failed` takes `ingredients_failed` as a required argument.
- `factory/decisions.md` was already modified and `factory/work/T046/` untracked before this pass.
  Neither is in the commit.

## Standards Additions

- Error class `LlmTruncatedError`.
- Classification failure log format: `Classification failed: provider=… model=… step=… error=…`.
