# T013 QA Review: Provider settings

Run: RUN-2026-11-30-T013-QA. Range: a567fa5..d4c040e.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test pass (923 passed, 41 skipped, 3 deselected). All 12 criteria are met. The issues below are non-blocking.

## Acceptance Criteria Review

1. Key never rendered in full: met. The template renders only `provider.masked_key` (from `mask()`), and key inputs have `value=""`. `test_saved_key_is_masked_everywhere`, `test_key_inputs_render_empty_and_short_keys_show_bullets_only` and `test_stored_key_is_encrypted` cover it.
2. Test makes one `check_key` call and writes nothing: met. `ProviderService.test` never commits. It handles the typed key, the stored key, no key (422 `error-api_key`) and an unreadable key (200 with message). Covered by `test_valid_key_shows_valid_and_writes_nothing`, `test_two_test_presses_make_two_checks`, `test_test_with_blank_key_*` and `test_test_with_unreadable_stored_key`.
3. Valid, rejected and unavailable results: met. Only `LlmError` is caught, and its `user_message` goes to a 200 status. Covered by `test_rejected_key_is_a_200_result` and `test_unavailable_provider_is_a_200_result`.
4. Save: met. It encrypts, never calls `check_key`, keeps the stored key on a blank key, stores NULL for a blank or default model, and returns `key_missing` (422) when there is no key and nothing stored.
5. Set active: met. A linked provider is set. An unlinked one gives 422 `error-provider`. `active-provider` shows the display name or "No active provider".
6. Delete: met. It removes the row, clears the active provider when it matches, and gives a 200 for an unlinked provider.
7. Unknown name gives 404: met, for all four routes and for the `/active` field (parametrised test).
8. Guests redirected: met. The routes are under the guarded router, and `test_guest_is_redirected_from_provider_routes` covers all four.
9. `active_finder`: met. It returns None for no active provider, a missing row or an unreadable key. Otherwise it calls the factory with `(name, key, row.model or default)`.
10. `Overrides.finder_factory`: met. `create_app` falls back to `create_finder`. The `app` fixture wires `fake_finder`. The fake raises the real `LlmAuthError` and records `key_checks`.
11. First three F02 acceptance tests pass with markers removed locally: taken from the build record, not re-run by me. The diff range touches no file in `tests/acceptance`, so the markers are intact.
12. `factory/validate all`: reproduced, pass.

I could not read the diff of `.github/` (the shell hook blocks it). The diff stat of the whole range lists no `.github` file, so the workflows are unchanged. No earlier acceptance test file was touched, so there is no contract regression to check.

## Correctness Pass Findings

1. providers.py:296, Test with blank model checks the default rather than the stored model. Rejected as a defect. Blank-means-default is the same rule Save applies, and the form always shows the stored model. `check_key` does not use the model.
2. providers.py:303, `delete` always reports "Removed". Confirmed as a minor inconsistency, but it follows the plan: criterion 6 says "quiet 200", and the plan's route table says status "Removed". Spec question, non-blocking. I could not append this to `factory/decisions.md` (no edit tool in this session); the proposed entry is under Follow-ups.
3. `error-api_key` collision and missing button testids. Rejected. The template renders `error-api_key` only when that provider has an error, and `_provider_entry` empties errors for every provider except the one acted on. A response can carry that testid from the Mealie section or from one provider, not both. The design standard requires no testids on the buttons.
4. `/settings/providers/active` depends on declaration order. Confirmed as fragile but not a defect. The plan decided this order, and `test_set_active_and_switch` and `test_set_active_for_unlinked_provider_is_422` would fail if it were reversed, because "active" would be read as a provider name and the request would go to save. Non-blocking, Low.
5. `active_finder` re-reads `active_provider` rather than calling `active_name()`. Rejected as a defect. The behaviour is the same in effect, and the plan (criterion 9, decisions) chose None for an unreadable key. The settings page shows the unreadable-key message. Non-blocking, Low.

The Anthropic default model constant is past end of life. The planner recorded it as out of scope for this task, and T020 or T017 owns it. I did not count it against T013.

## Issues

All non-blocking.

1. Low: `ProviderService.delete` discards the repository's bool, so the route cannot tell "removed" from "was not linked" and says "Removed" both times. Not blocking: it matches the plan's quiet-200 decision.
2. Low: `/settings/providers/active` must stay declared before `/settings/providers/{provider}`. Existing route tests catch a reorder indirectly. Not blocking: behaviour is correct and tested.
3. Low: `active_finder` could use `active_name()` and share one path with `views`. Not blocking: a tidy-up only.
4. Low: `ProviderService.test` and `save` both treat a blank model as the default. A comment saying so would help a reader. Not blocking.

## Test Coverage Review

Every criterion has a test that fails without the change: 25 service tests, 31 route tests, new fake and migration tests. Route tests cover success, 422 with the exact message, 404 and the guest redirect. The migration test covers the no-autogenerate-diff check and a row roundtrip. Masking is tested across the GET page and the save, test, delete and active responses.

Gaps, all non-blocking: no test directly pins the `/active` route order (it is pinned indirectly), and I did not separately re-verify the log-capture claim for secrets. Criterion 11 relies on the build record plus the clean diff.

## Follow-ups

Candidate follow-up task: small provider cleanups. Have `delete` return whether anything was removed, and show a quiet message for an unlinked provider. Have `active_finder` call `active_name()`. Add a comment or a direct test that pins the `/active` route order. Low priority.

Proposed `factory/decisions.md` entries (not written, see above):
- T013 (RUN-2026-11-30-T013-QA): Delete of an unlinked provider answers "Removed" because the plan chose a quiet idempotent 200 with that status; the route docstring ("changes nothing") is slightly at odds. Spec question, non-blocking.
- T013 (RUN-2026-11-30-T013-QA): Test with a blank model checks `model or default`, the same rule Save applies to a blank model. Consistent by design, and `check_key` does not use the model.
