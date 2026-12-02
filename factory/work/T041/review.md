# QA Review — T041: Change model on the provider card

Task: T041
Run: RUN-2026-12-02-T041-QA
Base: ff73d3a

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint PASS, typecheck PASS, test PASS (1503 passed, 21 skipped for contract with no `MEALIE_TEST_URL`, 9 smoke deselected). No blocking issues. I did not run the screens check (the task names no mockup that covers the picker).

## Acceptance Criteria Review

- AT-031 enabled: met. The diff removes only the seven skip markers and the now-unused `import pytest`; assertions are unchanged. `acceptance.toml` is set to enabled. All pass in the full run.
- GET opens the picker: met. `open_model_picker` calls `choices_for_stored`, which selects the stored model when it is still listed and otherwise uses the default. It writes nothing. `test_open_model_picker_never_shows_the_key` checks the DB is unchanged.
- Rejected, unreadable or empty-list stored key: met. A `LlmError` renders the resting card with the error in `provider-<name>-status`, with no select. AT-031 and the POST rejected-key test assert the exact "Anthropic rejected the API key".
- POST revalidates against a fresh list: met. `set_model` updates the existing row only, and the build record says a test checks the key blob is byte-identical. An unlisted or empty model gives 422 with `error-model` and the dropdown open, and the stored model stays.
- Next search and classification use the new model: met, by the AT-031 save test (`fake_finder.calls[-1].model`).
- Cancel: met. It uses the existing `GET /settings/providers`.
- Choose model flow: met. AT-031 covers `model-notice` going away, and the card test covers `provider-choose-model`.
- Key never rendered: met. Both GET and POST route tests assert the raw key is absent and `••••1234` is present.
- Auth redirect and unknown provider 404: met. Both are tested for GET and POST.
- Layout at desktop and phone width: not verified. Build did not eyeball it, and there is no screenshot test. The editing form is `<form class="summary-actions">` and reuses the existing field, actions and btn classes. This check could not be run, so I am not counting it as passed. T044's browser flow is the planned cover. See Issue 4.
- `factory/validate all`: met.

## Correctness Pass Findings

1. `settings.py:571`, rejected (unlisted) model re-render. **Confirmed, non-blocking (Low/Medium).** `change_model` builds its choices with `check_key(provider, "")`, so `selected` is the recommended model and not the stored one. The status text is the add-flow "Key accepted" wording. The failure needs a model that is not in the list, which the dropdown cannot produce, so it takes a stale tab or a tampered POST. It also needs a second click on Save. It breaks no criterion, because the 422 and the `error-model` text are as specified. The fix is small: use `choices_for_stored` in `change_model`, and give this branch neutral status text.
2. `settings.py:712`, opening the picker for an unlinked provider (stale tab). **Confirmed behaviour, but it is the plan's recorded decision** ("renders the section unchanged (200)"). Non-blocking. It is a minor UX gap with no feedback, and no criterion requires any.
3. `providers.py:193`, `change_model` key-check failure. **Rejected as a defect.** An `LlmError` returns `ProviderResult(False, message)`, with `model_invalid`, `key_missing` and `refused` all false and `choices` None. `_provider_response` falls through to the final branch. That branch renders the resting card (no select) with the error status and `data-status="error"`, and returns HTTP 200. The card keeps its model, its mask and its Change model and Remove actions, so it stays usable. `test_save_model_with_a_rejected_key_shows_the_error` covers this path.

## Issues

Blocking: none.

Non-blocking:
1. (Low/Medium) The unlisted-model 422 re-render preselects the recommended model, not the stored one, and shows "Key accepted" as the status. Reason it does not block: it is unreachable through the normal UI and no criterion breaks. See finding 1.
2. (Low) The stale-tab GET for an unlinked provider gives no feedback. Reason it does not block: it follows the plan's decision.
3. (Low) POST to an unlinked provider returns the 422 add-form with the "enter API key" message. Reason it does not block: it is an edge case outside normal use, and nothing is created.
4. (Low) Layout of the editing form was not checked at desktop or phone width. Reason it does not block: it reuses existing styles with no new colours, and T044 covers it.

Spec question: none. Nothing contradicts a criterion or a recorded decision, so I did not touch `factory/decisions.md`.

Follow-ups (one candidate task): make `change_model` build its invalid-model choices from `choices_for_stored`, so the stored model stays selected. Give that branch neutral status text instead of "Key accepted". Add an assertion for the selected model in the 422 test. Check the editing form's layout at desktop and phone width when T044's browser flow runs.

## Test Coverage Review

- Service: nine integration tests cover `choices_for_stored` and `change_model`. They cover save, key blob unchanged, unlisted, rejected key, stored model missing from the list, and nothing linked.
- Routes: nine integration tests cover guest redirect, 404, the key never shown, HTMX section only, unlinked, save, 422, rejected key, and Choose model.
- Acceptance: all seven AT-031 tests are enabled and would fail without the change, because the routes did not exist.
- Gap: the 422 test does not assert which option is selected, so finding 1 is untested. The shared dropdown partial is guarded by the existing AT-029 and T040 tests, which pass unchanged.
- No `.github/workflows` changes. No earlier acceptance assertions were weakened.
