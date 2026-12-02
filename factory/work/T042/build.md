# Build Record — T042: Model error messages

Task: T042
Run: RUN-2026-12-02-T042-BUILD
Date: 2026-12-02

## Summary

- `LlmModelNotFoundError` now reads "<Provider> no longer offers <model>. Choose another model in
  Settings."
- New `LlmModelRejectedError(model)` reads "<model> can't be used to search the web. Choose another
  model in Settings."
- All three adapters map a 400 to the new error only when a model was passed (search and
  classification). `list_models` and `check_key` are unchanged, and Gemini's bad-key 400 is still
  checked first.
- `FakeUrlFinder.model_missing` is replaced by `missing_models` and `rejected_models`;
  `FakeClassifier` honours them through its `finder`.
- The superseded f26 404 test (and the unused `slots` import) is removed.
- Existing adapter tests that asserted the old 404 wording or "400 is unavailable" were updated, as
  the plan lists. No service, route or template changed. No CI change, no new dependency.

## Files Changed

- `src/mealie_manager/clients/llm/base.py`
- `src/mealie_manager/clients/llm/anthropic.py`
- `src/mealie_manager/clients/llm/openai.py`
- `src/mealie_manager/clients/llm/gemini.py`
- `tests/fakes/fake_llm.py`
- `tests/acceptance/helpers.py` (docstring)
- `tests/acceptance/test_f26_model_errors.py`
- `tests/acceptance/test_f31_model_errors.py`
- `tests/integration/test_llm_anthropic.py`
- `tests/integration/test_llm_openai.py`
- `tests/integration/test_llm_gemini.py`
- `tests/integration/test_classification_plan.py`
- `tests/unit/test_fake_llm.py`
- `tests/unit/test_fake_classifier.py`
- `factory/backlog/acceptance.toml`

## Validation Evidence

`factory/validate all` (first round): RESULT PASS (3/3)

- lint (`ruff check`, `ruff format --check`): PASS, 208 files formatted
- typecheck (`mypy`): PASS, no issues in 203 source files
- test (`pytest`): PASS, 1521 passed, 18 skipped, 9 deselected, 3 warnings

The contract tests skip because `MEALIE_TEST_URL` is not set.

## Acceptance Tests Enabled

- AT-032, `tests/acceptance/test_f31_model_errors.py` (3 tests): skip markers and the unused
  `import pytest` removed, `enabled = true` set. They pass.

Assumptions and follow-ups: none beyond the risks in the plan (a provider's 400 for an unrelated
reason also shows the "can't be used to search the web" message).
