# QA Review — T042: Model error messages

Task: T042
Run: RUN-2026-12-02-T042-QA
Date: 2026-12-02
Base commit: 614f721d8f00a62b82af45403343b46b2c859bfe

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was re-run in this review: RESULT PASS (3/3), with lint,
format check and mypy clean and pytest at 1521 passed, 18 skipped, 9 deselected. The contract tests
skip because `MEALIE_TEST_URL` is not set. No acceptance criterion of this task depends on them. The
smoke tests (real providers) are deselected, so real provider responses were not checked; the
adapters are verified against respx mocks only. The task names no mockup, so no screen comparison
applies. `.github/` is not touched.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| AT-032 enabled, only skips removed, passes | Met | `test_f31_model_errors.py`: three skip lines and the then-unused `import pytest` removed, assertions unchanged; `acceptance.toml` `enabled = true`; suite passes |
| 404 on search and classification raises `LlmModelNotFoundError` with the exact wording, all adapters | Met | `base.py` message; `_translate` in each adapter, called with `model` from both request paths; respx tests per provider |
| 400 on search and classification raises `LlmModelRejectedError` with the exact wording | Met | New `model is not None` 400 branch in each adapter; respx tests cover search, `classify_recipes` and `classify_ingredients` |
| Gemini bad-key 400 stays `LlmAuthError` | Met | `_is_bad_key` branch is ahead of the 400 branch; new classification test and existing search and `check_key` tests. `list_models` goes through the same first branch |
| 400 and 404 from `list_models` / `check_key` unchanged | Met | These pass `model=None`; parametrised tests per provider for both methods and statuses |
| Other statuses, timeouts and connection errors unchanged | Met | 500 and 429 tests and the existing transport tests pass |
| Neither message carries the key or response body | Met | Messages are built from provider name and model only; tests assert `KEY` and `BODY_MARKER` absent |
| Search 404/400 shows in `discovery-status`, plan filled, no suggestions | Met | `SuggestionService.discover` returns `exc.user_message`; AT-032 tests 1 and 2 |
| Classification 400 sets `classification_failed` and shows `classify-notice` | Met | `test_a_model_rejected_for_classification_still_gives_a_full_plan_with_a_notice` |
| `test_f26_web_search_uses_the_chosen_model_and_returns_suggestions` unchanged and passing | Met | Diff removes only the superseded test and the unused `slots` import |
| `FakeUrlFinder.model_missing` gone, replaced by the two sets | Met | No code uses it; one stale mention in a docstring (Issue 2) |
| `factory/validate all` passes | Met | Re-run, PASS (3/3) |

The superseded f26 test is the one the increment 4 intake and the task name. No assertion of an
active acceptance test was changed or removed. The edits to existing adapter tests (new 404
wording, 400 no longer "unavailable") follow ADR-014 and are listed in the plan.

## Correctness Pass Findings

1. Every 400 on search or classification becomes `LlmModelRejectedError` (`anthropic.py:112`,
   `openai.py:90`, `gemini.py:119`). The behaviour is as described, but it is what PRD C3 ("The
   provider rejects the request as invalid (400) during web search or classification") and ADR-014
   require, and the plan's reading is correct. The PRD calls a missing web-search tool the
   "commonest cause", not the only one, and still gives one message. Spec question, non-blocking
   (Issue 3).
2. `FakeClassifier` raises model errors with the finder's provider name (`fake_llm.py:152`).
   Confirmed by reading: `reject_model` uses `self.finder._display_name()`, so a classifier with a
   different `provider` from its finder names the wrong one. Test double only (Issue 1).
3. The f26 module docstring still names `fake_finder.model_missing`
   (`test_f26_model_errors.py:4`). Confirmed (Issue 2).

## Issues

No blocking issues.

1. Low, non-blocking: `tests/fakes/fake_llm.py:152` — `FakeClassifier` model errors take the
   provider name from the finder, not the classifier. For example,
   `FakeClassifier(provider="openai", finder=FakeUrlFinder(missing_models={"o1"}), model="o1")`
   raises "Anthropic no longer offers o1...". It doesn't block because production code is
   unaffected, no current test asserts this message, and classification errors are not shown to
   the user by their text.
2. Low, non-blocking: `tests/acceptance/test_f26_model_errors.py:3-5` — the module docstring still
   says to set `fake_finder.model_missing = True`. The dataclass is not slotted, so setting it would
   silently do nothing. It doesn't block because no test sets it, and the plan limited the edit to
   this file to the superseded test and its import.
3. Low, non-blocking (spec question): a 400 unrelated to the model (for example an exhausted credit
   balance) also reads "<model> can't be used to search the web...", and the status code is not
   shown. It doesn't block because PRD C3 and ADR-014 require this mapping, and the plan records it
   as an accepted risk.

   Resolution: keep the mapping; do not send back to Build. This is **not yet recorded** in
   `factory/decisions.md`, because this QA session had no Edit tool. Entry to append:

   > ## T042 QA (RUN-2026-12-02-T042-QA)
   >
   > - T042 (RUN-2026-12-02-T042-QA): Every 400 on a web-search or classification request keeps mapping to `LlmModelRejectedError`, including 400s unrelated to the model (such as low credit) — PRD C3 and ADR-014 require it; the correctness-pass finding is not sent back to Build.

## Test Coverage Review

- Each new behaviour has a test that would fail without the change: exact 404 wording and the new
  400 error per provider for search and both classification calls, AT-032 for the page, the
  classification-plan integration test for `classify-notice`, and unit tests for the new fake
  switches.
- The "unchanged" criteria are guarded by the `list_models` / `check_key` 400 and 404 tests, the
  500 and 429 tests and the Gemini bad-key tests.
- AT-032 test 3 asserts only status and slot count; the integration test covers the notice and the
  `classification_failed` flag.
- The classification 404 tests check the message for `classify_recipes` only; for
  `classify_ingredients` they check the type. Both use the same `_complete_text` path, so this is
  adequate.

## Follow-ups

Candidate follow-up task, "Tidy the model-error test doubles":

- Make `FakeClassifier` raise model errors with its own provider name (Issue 1).
- Update the f26 module docstring to drop `model_missing`, and its outdated preferred-list
  contract line, without touching the test (Issue 2). This is a docstring-only edit to an
  acceptance file and needs to be allowed explicitly by that task.
