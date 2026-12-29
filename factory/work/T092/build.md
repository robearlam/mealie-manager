# Build Record — T092: Fill in the plan form from a description

Task: T092
Run: RUN-2026-12-29-T092-BUILD
Date: 2026-12-29
Commit: 6071db6

## Summary

The plan form has a **Describe your plan** box and a **Fill in** button. `POST /plans/describe` sends
one AI request with no tools and puts the values that pass the form's limits into the form. It plans
and stores nothing. All six slices of the plan were done as written.

- A new `PlanDescriber` port, `DescriberMixin`, prompt and parser; all three adapters use it through
  their existing `_complete_text`. `registry.create_describer`, `ProviderService.describer()`,
  `Overrides.describer_factory` and `services/describe.py` wire it up.
- `apply_description` in `web/forms.py` applies the limits.
- The form has the ADR-031 wiring and the hidden default submit button, so Enter still makes the plan.
- `/plans` renders `plan-list` only when there are plans, as the plan intends for AT-082.

No schema change, no new dependency, no CI change.

## Files Changed

Source (`src/mealie_manager/`):
- `clients/llm/base.py`, `anthropic.py`, `openai.py`, `gemini.py`, `registry.py`
- `domain/models.py` (`PlanDescription`)
- `services/describe.py` (new), `services/providers.py`
- `main.py`, `messages.py`
- `web/deps.py`, `web/forms.py`, `web/routes/pages.py`
- `web/templates/partials/plan_form.html`, `web/templates/pages/plan_list.html`, `web/static/app.css`

Tests:
- New: `tests/unit/test_llm_description_parser.py`, `tests/integration/test_describe_routes.py`,
  `tests/browser/test_describe.py`, `tests/smoke/test_llm_describe.py`
- Extended: `tests/unit/test_forms.py`, `test_llm_layering.py`, `test_llm_registry.py`,
  `tests/integration/test_llm_{anthropic,openai,gemini}.py`, `tests/fakes/fake_llm.py`
  (`FakeDescriber`), `tests/conftest.py` (`fake_describer`)
- Existing assertions changed, as the plan lists: `tests/integration/test_run_routes.py` (no
  `plan-list` when empty), `tests/integration/test_plan_routes.py` (the two `hx-trigger`
  assertions, plus one new `hx-params` assertion), `tests/browser/test_run_flows.py` (tap targets
  14 to 16)
- `tests/acceptance/test_f81_describe_plan.py`: skip markers removed, nothing else

`factory/backlog/acceptance.toml`: AT-082 `enabled = true`.

## Validation Evidence

| Run | lint | typecheck | test |
|---|---|---|---|
| `factory/validate all` (1) | FAIL: one PT018 in the new smoke test | PASS | FAIL: 2428 passed, 1 failed, 37 skipped, 15 deselected |
| `factory/validate all` (2) | PASS | PASS | FAIL: 2428 passed, 1 failed, 37 skipped, 15 deselected |
| `factory/validate all` (3) | PASS (304 files formatted) | PASS (298 source files) | PASS: 2429 passed, 37 skipped, 15 deselected |

Both test failures were in the new browser test. In run 1 it passed a built-in method to `page.on`.
In run 2 it pressed Enter before htmx had wired up the swapped-in button, so the form posted
natively; the test now waits for the swap to settle.

The skips are the contract tests (`MEALIE_TEST_URL` unset) and T091's pending `test_f82` tests,
which were not touched. The smoke tests are deselected and were not run.

The disabled state of the new-plan screen was checked in the `new-plan-1280.png` and
`new-plan-375.png` screenshots from the browser tests. The task names no mockup.

## Acceptance Tests Enabled

- **AT-082**, `tests/acceptance/test_f81_describe_plan.py`: all cases run and pass.

## Assumptions

- A number given as a string of thousands of digits is treated as failing the limits, so it cannot
  cause a server error.

## Follow-ups

- htmx wires up swapped-in content a moment (about 20 ms) after showing it. Enter or a click in that
  gap submits the form natively. Make plan already behaved this way; it still works, as a full page
  load.
- The live smoke test `tests/smoke/test_llm_describe.py` is to be run by hand.

## Standards Additions

None. The `data-testid` names and the fake's names are already in the standards.
