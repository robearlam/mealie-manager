# Task Plan — T042: Model error messages

Task: T042
Run: RUN-2026-12-02-T042-PLAN
Date: 2026-12-02

## Goal

Because the user chose the model, a model that can't do the job gets a message that says to choose
another (PRD C3, ADR-014). A 404 on the model reads "<Provider> no longer offers <model>. Choose
another model in Settings." A 400 on a web-search or classification request reads "<model> can't be
used to search the web. Choose another model in Settings." The plan is still produced and shown from
the library.

## Acceptance Criteria

- [ ] AT-032 (`tests/acceptance/test_f31_model_errors.py`, 3 tests) is enabled: the three
      `@pytest.mark.skip(reason="pending: F31 model errors")` lines are removed and all pass. The
      only other change allowed is removing `import pytest` if ruff then reports it unused (it will).
- [ ] In all three adapters, a 404 on `find_recipe_urls`, `classify_recipes` or
      `classify_ingredients` raises `LlmModelNotFoundError` with exactly
      "<Provider> no longer offers <model>. Choose another model in Settings."
- [ ] In all three adapters, a 400 on those same three calls raises `LlmModelRejectedError` with
      exactly "<model> can't be used to search the web. Choose another model in Settings." (the same
      wording for classification).
- [ ] Gemini's 400 with reason `API_KEY_INVALID` still raises `LlmAuthError` on search,
      classification and `list_models`.
- [ ] 400 and 404 from `list_models` / `check_key` still raise `LlmUnavailableError`
      "<Provider> returned an error (<status>)" (Gemini bad key excepted, above).
- [ ] Other statuses (for example 429, 500) keep "<Provider> returned an error (<status>)";
      timeouts and connection errors keep "<Provider> is unavailable".
- [ ] Neither new message contains the API key or the provider's response body.
- [ ] A search 404 or 400 shows its message in `discovery-status`; the plan has all its slots filled
      from the library and no suggestions.
- [ ] A classification 400 leaves the plan produced with `classification_failed` set, so the
      existing `classify-notice` shows.
- [ ] `test_f26_web_search_uses_the_chosen_model_and_returns_suggestions` passes with its assertions
      unchanged.
- [ ] `FakeUrlFinder.model_missing` no longer exists; `missing_models` and `rejected_models` replace
      it.
- [ ] `factory/validate all` passes.

PRD acceptance tests turned on: AT-032 (change PRD 004, C3). It supersedes the 404 test of AT-027.

## Design

No UI, route, data model or CLI change. The messages reach the page through the existing paths:
`SuggestionService.discover` turns any `LlmError` into its `user_message` (`discovery-status`), and
`ClassificationService` turns any `LlmError` into `failed=True` (`classify-notice`). Neither service,
nor any route or template, needs editing.

### Integration contract (LLM errors)

In `clients/llm/base.py`:

```python
class LlmModelNotFoundError(LlmError):
    def __init__(self, provider_name: str, model: str) -> None:  # signature unchanged
        # f"{provider_name} no longer offers {model}. Choose another model in Settings."

class LlmModelRejectedError(LlmError):
    def __init__(self, model: str) -> None:
        # f"{model} can't be used to search the web. Choose another model in Settings."
```

Update the `LlmModelNotFoundError` docstring: the model is the user's choice, not the app's.

Status mapping in each adapter's `_translate(exc, model)`. `model is None` means `list_models`;
a model is passed only by search and classification.

| Order | Condition | Result |
|---|---|---|
| 1 | bad key (Anthropic/OpenAI: authentication or permission error; Gemini: 401, 403, or 400 with `API_KEY_INVALID`) | `LlmAuthError` |
| 2 | `model` set and 404 | `LlmModelNotFoundError(PROVIDER_NAME, model)` |
| 3 | `model` set and 400 | `LlmModelRejectedError(model)` |
| 4 | any other status | `LlmUnavailableError(PROVIDER_NAME, status)` |
| 5 | transport error | `LlmUnavailableError(PROVIDER_NAME)` |

- Anthropic: 400 is `isinstance(exc, anthropic.BadRequestError)`.
- OpenAI: 400 is `isinstance(exc, openai.BadRequestError)`.
- Gemini: 400 is `exc.code == 400`, checked after the existing `_is_bad_key` branch.

Add `LlmModelRejectedError` to each `_translate` return type annotation (mypy strict).

### Fakes (`tests/fakes/fake_llm.py`)

- `FakeUrlFinder`: replace `model_missing: bool` with
  `missing_models: set[str]` and `rejected_models: set[str]` (`field(default_factory=set)`).
- Add one method, for example `reject_model(model: str | None) -> None`, that raises
  `LlmModelNotFoundError(self._display_name(), model)` when the model is in `missing_models`, or
  `LlmModelRejectedError(model)` when it is in `rejected_models`; `None` raises nothing.
- `find_recipe_urls` calls it with `self.model` where `model_missing` is checked now (after the bad
  key check, before recording the call, so a failed search is not recorded, as today).
- `FakeClassifier._attempt`: after appending to `requests`, if `self.finder is not None`, call
  `self.finder.reject_model(self.model)`. It must use the classifier's own `model`. A classifier
  without a finder has no model switches. `check_key` and `list_models` are not affected.
- Update the module docstring.

## Approach

Change the error class and add one in `base.py`, then add one branch to each adapter's `_translate`.
The existing catch-all handling of `LlmError` in the services does the rest.

Files:

- `src/mealie_manager/clients/llm/base.py`
- `src/mealie_manager/clients/llm/anthropic.py`
- `src/mealie_manager/clients/llm/openai.py`
- `src/mealie_manager/clients/llm/gemini.py`
- `tests/fakes/fake_llm.py`
- `tests/acceptance/helpers.py` (module docstring only, lines 29-31: `model_missing` becomes
  `missing_models` / `rejected_models`)
- `tests/acceptance/test_f26_model_errors.py` (delete
  `test_f26_missing_model_gives_a_clear_message_and_the_plan_still_shows`, and drop `slots` from the
  import because only that test uses it; nothing else)
- `tests/acceptance/test_f31_model_errors.py` (remove skips)
- `tests/integration/test_llm_{anthropic,openai,gemini}.py`
- `tests/unit/test_fake_llm.py`, `tests/unit/test_fake_classifier.py`
- `tests/integration/test_classification_plan.py`

## Slices

1. `base.py` and the three adapters, with their respx tests. Existing tests that must change because
   the behaviour changed:
   - the three `test_search_404_is_a_missing_model` message assertions (new wording);
   - the three `test_error_statuses_are_unavailable` parametrisations: drop `400`, keep 500 and 429;
   - `test_other_400_is_unavailable` in `test_llm_gemini.py`: now expects `LlmModelRejectedError`
     with the new wording (rename the test to match).
2. Fakes: `missing_models`, `rejected_models`, the classifier hook, their unit tests, and the
   `helpers.py` docstring.
3. Remove the superseded f26 test (and the `slots` import); enable AT-032.
4. Add the classification integration test; run `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 404 on search | respx, each provider: updated `test_search_404_is_a_missing_model`; AT-032 test 1 |
| 404 on classification | respx, each provider: existing `test_classification_404_is_a_missing_model` (add a message assertion) |
| 400 on search | respx, each provider: new test, exact message, no key or body marker, one request; AT-032 test 2 |
| 400 on classification | respx, each provider: new test covering both `classify_recipes` and `classify_ingredients` |
| Gemini bad key stays auth | existing `test_invalid_key_400_is_an_auth_error` and `..._on_check_key`; new case for a bad-key 400 on classification |
| `list_models` 400 and 404 unchanged | respx, each provider: `GET` models parametrised over 400 and 404, expects `LlmUnavailableError` "returned an error (<status>)" and neither new class |
| Other statuses unchanged | `test_error_statuses_are_unavailable` (500, 429); existing timeout and connect tests |
| Plan still shows on search errors | AT-032 tests 1 and 2 |
| Classification 400 | AT-032 test 3 (plan shown); new test in `test_classification_plan.py`: with `rejected_models` set, create a plan and assert 200, slots filled, `classify-notice` shown |
| Fakes | `test_fake_llm.py`: each set raises the real error for that model only, and no call is recorded; `test_fake_classifier.py`: the same for both classify methods, other models unaffected |
| C7 still holds | `test_f26_web_search_uses_the_chosen_model_and_returns_suggestions`, unchanged |

## Risks

- A provider can answer 400 for reasons unrelated to the model (for example Anthropic's low credit
  balance, or a Gemini region precondition). The user will see the "can't be used to search the web"
  message. The PRD and ADR-014 map every 400 on these requests to it, so this is accepted.
- A classification-only 400 shows `classify-notice` (existing generic wording), not the new message;
  the new message appears in `discovery-status` only when the search also fails. This matches the
  task: classification errors are a failed batch.
- An approval or auto-import path that classifies a suggestion swallows `LlmError`; unchanged.
- The follow-ups in the T040 and T041 notes (picker edges, editing layout) are not part of this task.
  The layout check is T044's.

## Decisions

- The 400 and 404 mapping is keyed on `model is not None` inside the existing `_translate`, because
  only search and classification pass a model, so `list_models` and `check_key` keep their errors
  without a second translator.
- Gemini's bad-key check stays ahead of the 400 branch, so a revoked key is never reported as an
  unsuitable model.
- Existing adapter tests that assert the old 404 wording or "400 is unavailable" are updated, because
  ADR-014 changes exactly that behaviour.
- Besides deleting the superseded f26 test, its now-unused `slots` import is removed (lint requires
  it); likewise `import pytest` in f31 once the skip markers go.
- `FakeClassifier` reads the model switches from its `finder`, so one setting covers search and
  classification as the f31 contract describes.
