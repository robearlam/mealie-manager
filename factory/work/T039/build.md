# Build — T039: Smoke tests and settings browser flow

Task: T039
Run: RUN-2026-12-02-T039-BUILD
Status: DONE (fix pass). The 375 px layout bug found by the first pass is fixed, as allowed by
factory/decisions.md. `factory/validate all` is green.

## Fix pass

Added `flex-wrap: nowrap` to the `.summary-card, .confirm-prompt, .summary-actions,
.confirm-actions` rule in the phone media query of `src/mealie_manager/web/static/app.css`. No
colours, sizes or radii were added. After it, `test_settings_card_states_fit_at_width[375]` passes
with no further layout issues: no horizontal scroll and all controls at least 44 px for every state.

Evidence: `uv run pytest tests/browser/test_settings_cards.py`: 5 passed.
`factory/validate all`: lint PASS, typecheck PASS, test PASS (1453 passed, 18 skipped for contract
without `MEALIE_TEST_URL`, 9 smoke deselected). RESULT: PASS (3/3).

The "Blocking issue" and failing-validate sections below describe the first pass and are now
resolved. `app.css` is also a changed file in this pass.

## Summary

Added tests only. The smoke module is rewritten to nine parametrised tests (3 kinds x 3 providers).
A new browser file covers the Mealie and AI-provider card flows, card states at 1280 and 375 px, and
the no-external-request check. Four of the five new browser tests pass.

`test_settings_card_states_fit_at_width[375]` fails and exposes a real bug (see Blocking issue).
Per the plan ("do not fix it here ... mark nothing as passing") I did not touch `app.css`.

The planner could not run `factory-verify`. I ran `factory-verify headings build.md`; the headings
it expects are Summary, Files Changed, Validation Evidence, Acceptance Tests Enabled, and this
record uses them. I did not check plan.md's headings against a template.

### Blocking issue

On the phone (max-width 639px) the Mealie summary card puts the status line off to the right and
the page scrolls sideways (scrollWidth 571 > clientWidth 375, offender `mealie-status`).
Cause: in `src/mealie_manager/web/static/app.css`, `.summary-card` is `flex-wrap: wrap` and the
phone rule sets `flex-direction: column`, while `.summary-card [role="status"]` has
`flex: 1 0 100%`. In a wrapped column the 100% basis forces the status into a second column
(measured: summary-main and summary-actions at x 50-284, status at x 296-571). Likely fix, for a
follow-up task: in the phone media query add `flex-wrap: nowrap` to `.summary-card` and
`.confirm-prompt`, or `flex: 0 0 auto` on the status. The 44 px target check and the provider and
remove-prompt states after the Mealie card were not reached at 375, so they are unverified there.

## Files Changed

- `tests/smoke/test_llm_providers.py`: rewritten. Docstring documents running, the three env vars,
  billing, and the PREFERRED_MODELS expectation. "Best guesses until T039" comments in config and
  smoke are left alone (human key run).
- `tests/browser/test_settings_cards.py`: new (Mealie flow, provider flow, card states at width,
  origins).
- `tests/unit/test_smoke_layout.py`: the T020 guard on the smoke module assumed three hand-named
  tests and an import allow-list. Updated to allow `domain.ingredients` and to assert three test
  functions, each parametrised over `PROVIDERS`. This was needed for `validate` and was not in
  the plan.

No production code, `pyproject.toml` or CI change.

## Validation Evidence

- `uv run pytest tests/smoke --collect-only -m smoke -q`: 9 tests collected.
- `factory/validate lint`: PASS.
- `factory/validate typecheck`: PASS (195 source files).
- `factory/validate all`: FAIL (2/3). Test step: 1 failed, 1452 passed, 18 skipped (contract, no
  `MEALIE_TEST_URL`), 9 deselected (smoke). The one failure is
  `tests/browser/test_settings_cards.py::test_settings_card_states_fit_at_width[chromium-375]`.
  Round 1 fixes: wrong model assertion (the openai test model is `o1`, not `m1`), a long line, and
  the T020 layout test. After those, only the CSS bug remains.
- Passing new browser tests: `test_mealie_connection_card_flow`, `test_ai_provider_card_flow`,
  `test_settings_card_states_fit_at_width[1280]`, `test_settings_flows_make_no_external_requests`.
  The typed Mealie key and the typed provider key both survive Test.

## Acceptance Tests Enabled

None (the task file says "None"). `factory/backlog/acceptance.toml` is unchanged.

## Assumptions and Follow-ups

- The provider flow uses `openai`, so the card model is the test preferred model `o1`.
- Follow-up: fix the phone layout of `.summary-card` status (above), then re-run the 375 test.
- Follow-up (human): run the smoke tests with real keys, compare `settings.png` at both widths,
  and correct `config.PREFERRED_MODELS` if the check fails.

## Standards Additions

None.
