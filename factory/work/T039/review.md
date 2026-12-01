# QA Review — T039: Smoke tests and settings browser flow

Task: T039
Run: RUN-2026-12-02-T039-QA
Base commit: 9eff30543442a1181e29d699a515dfa32acd8904

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint PASS, typecheck PASS, test PASS (1453 passed, 18 skipped for
contract, 9 smoke deselected). No blocking issues. `factory/validate screens` is not configured in
`factory.toml`, so the `settings.png` comparison was not run (see below).

## Acceptance Criteria Review

- Smoke tests: three test functions, each parametrised over anthropic, openai and gemini. They check
  every `PREFERRED_MODELS` entry against `list_models()` (the failure names the missing entries),
  classification subset and type checks, and at most `count` http(s) URLs. A missing env var skips.
  Met. Evidence: `tests/smoke/test_llm_providers.py`. Build collected 9 tests with `-m smoke`, and
  the full run shows 9 deselected.
- Smoke docstring covers how to run, the three env vars, billing, and the PREFERRED_MODELS
  expectation. The "best guesses" comments are untouched, as decided. Met.
- Mealie browser flow: Test shows "Connected" with the typed values kept, Save shows the card and
  mask, Remove then Cancel keeps the card, Remove then confirm returns the empty form
  (`test_mealie_connection_card_flow`). Met.
- Provider browser flow: picker swap, Test shows "Valid" with the key kept, Save shows the card, name,
  mask and model, Cancel keeps the card, confirm restores the picker and form
  (`test_ai_provider_card_flow`). Met.
- Card states at 1280 and 375: visible, no horizontal scroll, and 44 px controls at 375
  (`test_settings_card_states_fit_at_width`). Passes. The `settings.png` pixel comparison is a manual
  step per the plan and the recorded decision. NOT RUN by this review (screens validation is not
  configured). The criteria it covers (visual match of the settings cards) are unverified here.
- No external request (`test_settings_flows_make_no_external_requests`). Met.
- `factory/validate all` passes. Met.
- Out of scope "any behaviour change": the one CSS line (`flex-wrap: nowrap` in the phone media
  query) is covered by the recorded T039 BUILD decision, uses no new colours, sizes or radii, and
  only applies at max-width 639px. Accepted. `tests/unit/test_smoke_layout.py` was updated for the
  parametrised layout and still guards imports, markers and env vars. It does not weaken any active
  acceptance assertion.

## Correctness Pass Findings

1. `test_llm_providers.py:44` (every preferred model must be listed): rejected. The task scope,
   the plan and the decisions file say the check covers every entry, because F21 falls back through
   the list. This is a spec question, not a defect. Recorded in `factory/decisions.md`.
2. `test_llm_providers.py:56` (classification passes on empty or garbage results): confirmed as
   non-blocking, Low. Subset and type checks accept empty output, so a provider that returns nothing
   is not caught. The plan chose bounds and types over exact counts because live output varies. It
   does not break a criterion as written.
3. `test_settings_cards.py:53` (hard-coded "o1"): confirmed, Low, non-blocking. It couples the test
   to the openai entry in `TEST_PREFERRED_MODELS`. It is correct today and fails loudly if that
   changes.
4. `test_settings_cards.py:100` (measure timing and the 44 px selector): rejected as a defect. The
   checks run after `to_be_visible`, wait for `document.fonts.ready`, and skip invisible controls.
   They passed in two runs (Build and QA). Scope over all `main` controls matches the plan ("every
   button/a.btn in the settings sections"). Residual flake risk is hypothetical.
5. `test_settings_cards.py:165` (any URL on the live origin plus data:/blob:): rejected. The plan and
   criteria specify exactly this rule (no netloc other than the live server's, except data/blob).
   Anything on the live origin is the app itself.

## Issues

Blocking: none.

Non-blocking:

- Low: classification smoke test accepts empty results (finding 2). It does not block because a
  human reads the run and the plan chose tolerance for live output variance.
- Low: `_provider_save` hard-codes "o1" (finding 3). It does not block because it passes and fails
  clearly if the fixture changes.
- Low: the `settings.png` comparison is not automated and `factory/validate screens` is not
  configured. It does not block because the plan, the task note and a recorded decision make it a
  human release step.

## Test Coverage Review

- Each criterion has a test that fails without the change. The 375 px test failed before the CSS
  fix and passes after. The Test-keeps-typed-values assertions fail if the swap clears the inputs.
- Smoke tests are not executed in validation (no keys, and they are deselected). A wrong
  `PREFERRED_MODELS` name is still unconfirmed until a human runs them with real keys.
- The correct-model check passes only by hand. This is documented in the module docstring.

## Follow-ups

Candidate task: tighten the smoke classification assertions (require at least one returned label
and the sent ids), derive the expected model in `_provider_save` from `TEST_PREFERRED_MODELS`, and
configure `[validate] screens` so the `settings.png` comparison can be run.

Human steps before release: run the smoke tests with real keys and fix `config.PREFERRED_MODELS` if
the check fails. Compare `settings.png` at 1280 and 375.
