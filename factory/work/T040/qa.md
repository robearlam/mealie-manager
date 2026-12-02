# QA Review — T040: Model list, recommendation and Check key

Run: RUN-2026-12-02-T040-QA
Base: d798b7d12da5a021f824febd8741d401aabf9630

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test all pass (1467 passed, 31 skipped, 9 deselected). No blocking issues. The non-blocking issues are listed below.

## Acceptance Criteria Review

- AT-029 (9 tests) and AT-030 (5 tests) are enabled. The diff removes only the `@pytest.mark.skip` lines and the unused `pytest` import. No assertion changed. `test_f30_*` is still skipped. Met.
- Six superseded tests were deleted, exactly the six named in the plan: `test_f02_valid_key_shows_valid`, `test_f18_provider_valid_key_keeps_the_typed_values`, and the four in `test_f21_model_choice.py`. The `acceptance/` diff shows no other removal or weakening of an active assertion. `helpers.link_provider` changed to Check key and then Save with the selected option. Met.
- Add form before a check has `provider-picker` and `provider-check`, no `model` input, and `provider-save` rendered `disabled`. Met.
- Good check: the status is "Key accepted — choose a model". The `provider-model-select` (`name="model"`) lists models newest first with `(recommended)` and one `selected`, and Save is enabled. Covered by `domain/modelchoice.py` and the f28/f29 tests. Met.
- Rejected key, no chat models, or unreachable provider: the status is shown with no select and Save disabled. Met.
- `link()` always runs `check_key` first, so a no-model save still checks the key (the human's intake rule). A rejected key or an unlisted model stores nothing (`model_invalid` gives 422 with `error-model`). A blank model stores `NULL`. Met.
- A provider with no model has AI off. `active_name()` is None, so `finder()` and `classifier()` return None, and no calls or cache reads happen. The card shows "Model: none chosen" with `provider-choose-model`. The plan page shows `model-notice`. Met.
- A provider with a stored model shows "Model: <model>" and `provider-change-model`. Existing rows are untouched and there is no migration. Met.
- `PREFERRED_MODELS`, `pick_model` and `preferred_models` are removed. No model-name constants remain in `src/`, and a unit test covers this. Met.
- Screen match: the mockup has no picker. The build reuses `.field`, `.btn` and status styles, adds no CSS, and the browser test checks 1280 and 375 widths. I did not compare screenshots because the task names no mockup; visual fidelity beyond the browser test is not counted as checked.

## Correctness Pass Findings

1. `provider_card.html:7`: the Choose/Change model link goes to `GET /settings/providers/{p}/model`, which has no route (404). Confirmed but not blocking. The plan says T040 adds no handler and T041 delivers the route. No T040 criterion needs the click to work. Recorded as a spec note.
2. `providers.py:187`: `link()` with a blank model overwrites a stored `chosen_model` with None. Confirmed. Not blocking: the add form only renders when no provider is linked and the card has no key form, so only a hand-crafted POST reaches it. Low.
3. `modelchoice.py:214`: for Gemini with no created time, "newest" is a text comparison of ids. Rejected as a defect. PRD N1 says "otherwise the id compared as text, highest first (assumed)". The `gemini-10` versus `gemini-2` ordering is a spec question for a human.
4. `modelchoice.py:205`: the OpenAI filter is a prefix match plus the denylist. Rejected. It is exactly the PRD table.
5. `gemini.py:68`: if `supported_actions` is None, no model counts as chat. Confirmed, and it follows the PRD wording ("models that support content generation"). Non-blocking (Low).
6. `provider_status.html:15`: the wrapper is inside the form (`provider_add_form.html:19` is within `<form>`), so the select and Save submit. Rejected.

Build deviation: `active_name()` does not check that the key is readable. Non-blocking (Low). An unreadable key keeps its earlier behaviour (`_resolve` returns None, so no calls are made), but the plan page may show AI as on.

## Issues

No blocking issues.

Non-blocking:
- Medium: Choose model and Change model link to a 404 until T041 lands. By design in the plan; T041 is the next dependent task.
- Low: `link()` with no model clears an existing `chosen_model`. Reachable only by a crafted POST.
- Low: Gemini "newest" by id text, so `gemini-10` sorts below `gemini-2`. This is the PRD's assumed rule.
- Low: `active_name()` ignores an unreadable key.
- Low: `supported_actions` of None filters out every Gemini model.

## Test Coverage Review

- Each criterion has a test that fails without the change: the 14 acceptance tests, `tests/unit/test_modelchoice.py`, the rewritten `test_provider_service.py`, three updated adapter respx tests, and the browser test at 1280 and 375 widths.
- Gaps: no test covers `link()` with a blank model while a model is stored, or a Gemini response with `supported_actions` None.
- The unauthenticated redirect is covered by the guarded-router test.
- Contract tests were not run (no `MEALIE_TEST_URL`); `FakeMealie` is untouched, so no criterion depends on them. Smoke tests were not run (real keys; T044 owns them).
- `.github/` was not changed.

## Follow-ups

Candidate task: tidy the model-picker edges. (1) Keep the stored `chosen_model` when a re-link posts no model. (2) Compare Gemini ids with a numeric-aware sort. (3) Require a readable key in `active_name()`. (4) Handle a Gemini model with no `supported_actions` with a clearer message. Items 2 and 4 contradict the PRD wording, so they need a human decision first.
