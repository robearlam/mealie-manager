# T042 — Model error messages
Epic: E13
Milestone: M5
Depends on: T040
Size: S
Priority: 20
Acceptance tests: AT-032

## Summary

Because the user chose the model, the errors tell them to choose another. A 404 on the model gives
"<Provider> no longer offers <model>. Choose another model in Settings." and a 400 during web search
or classification gives "<model> can't be used to search the web. Choose another model in Settings."
The plan is still shown from the library. (ADR-014; PRD C3.)

## Scope

In scope:
- `LlmModelNotFoundError` message changes to the new 404 wording. New `LlmModelRejectedError(model)`
  (an `LlmError`) with the 400 wording, raised by the three adapters for web-search and
  classification requests only. `list_models` and `check_key` keep their existing errors for 400
  and 404.
- Both go through the existing provider-error notice (`discovery-status`). A classification 400 also
  sets `classification_failed` as any failed batch does. The plan is always produced.
- `FakeUrlFinder.missing_models` and `rejected_models` (sets of model ids) for web search and
  classification, replacing the `model_missing` flag. Respx adapter tests for each provider's 404
  and 400.
- In `test_f26_model_errors.py` remove only
  `test_f26_missing_model_gives_a_clear_message_and_the_plan_still_shows` (superseded by AT-032).
  Move any other user of `model_missing` onto `missing_models`.

Out of scope: checking in advance whether a model supports web search (PRD out of scope).

## Acceptance Criteria

- [ ] AT-032 is enabled (`skip` markers removed, nothing else changed) and passes.
- [ ] `test_f26_web_search_uses_the_chosen_model_and_returns_suggestions` still passes, assertions
      unchanged.
- [ ] Adapter respx tests show a 404 maps to `LlmModelNotFoundError` and a 400 on a search or
      classification request maps to `LlmModelRejectedError`, while 400 and 404 from `list_models`
      keep their old errors.
- [ ] Other statuses keep "<Provider> returned an error (<status>)".
- [ ] `factory/validate all` passes.

## Notes

The 400 wording says "search the web" even for classification; this is the PRD's wording.
