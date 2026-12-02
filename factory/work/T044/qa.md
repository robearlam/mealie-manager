# T044 QA — Model picker browser flow and smoke tests

Run: RUN-2026-12-02-T044-QA. Base: 22b8545f614498f236ffcdd150bc69eceac3f4e4.

## Verdict

Pass With Minor Issues

No blocking issue was found. Two checks could not be run and are not counted as passed:

- The keyless smoke run, "9 skipped" (plan criterion 10; task criterion "skip without them").
- The screenshot comparison with the mockup (plan criterion 11; task criterion "matches its mockup").
  `factory/validate screens` reports `not configured in factory.toml [validate]`.

A human should confirm both.

## Acceptance Criteria Review

`factory/validate all` was re-run: PASS (3/3), 1523 passed, 18 skipped, 9 deselected.

| # | Result | Evidence |
|---|---|---|
| 1 | Met | `_check_picker_key`: `provider-save` disabled and `provider-model-select` count 0 before the check. |
| 2 | Met | Same helper: status text, selected value is the non-newest `mini` id, option reads `<id> (recommended)`, Save enabled. |
| 3 | Met | `_choose_and_save` saves `gpt-8`, which is not the default selection, and asserts `Model: gpt-8`. |
| 4 | Met | `_open_change_model`: stored model selected, `provider-model-save` and `provider-model-cancel` visible. |
| 5 | Met | Choose `gpt-9`, Cancel, `_expect_card_model("gpt-8")` before and after reload. |
| 6 | Met | Choose `gpt-9`, Save, `_expect_card_model("gpt-9")` before and after reload. |
| 7 | Met | `_check_fits` at every state, at 1280 and 375; the selector now includes `main select` and `#ai-providers input`. |
| 8 | Met | `_assert_same_origin` records requests from before setup, and asserts the list is not empty. |
| 9 | Met by code review | `_recommended_model` asserts that chat models and a recommendation exist, naming the provider; all three tests use it; no fallback and no model name. Live behaviour is the human run. |
| 10 | **Not run** | Import and collection are shown by `9 deselected` in the full run, and `tests/unit/test_smoke_layout.py` is unchanged and passes within it. "9 skipped" was not executed. By reading the code, `_key` is unchanged, is the first statement of all three tests and calls `pytest.skip` before any provider call. |
| 11 | **Visual comparison not run** | Checked only by code: card, field order (label above control), primary Save, secondary Check key, quiet Cancel and token-only CSS match the plan's Design list. The 560px control width follows `factory/design/design.md` ("Forms are one column, max 560px"). Spacing defects are listed under Issues. Build reports reviewing screenshots; QA did not see them. |
| 12 | Met | `factory/validate all` PASS. |

Design and standards: the only production change is `flex: none` below 640px for `.summary-main`,
`.confirm-prompt p` and `.summary-card [role="status"]` in `app.css`. It addresses the cause (row
flex bases becoming heights in a column), adds no literal values and changes no behaviour or
markup, as the plan requires. The diff touches no workflow file and no acceptance test.

## Correctness Pass Findings

1. `tests/browser/test_settings_cards.py:122`, spill check can fail on a correct layout —
   **confirmed** by code reading (not reproduced in a run). An empty status is `display: none`, so
   its rect is all zeros, and `0 > card.bottom` holds once the card is scrolled above the viewport.
   It can only cause a false failure, never a false pass, and the suite passes now. Medium (Q1).
2. `tests/browser/test_settings_cards.py:123`, selects by class and role — **confirmed**. A class
   rename would make the check match nothing and pass. Low (Q2).
3. `src/mealie_manager/web/static/app.css:764`, add form and Mealie form controls touch —
   **confirmed** by code: `.panel form, .panel .field {margin: 0}` with no gap on the form.
   Pre-existing. Medium (Q3).
4. `src/mealie_manager/web/static/app.css:1075`, Save and Cancel align with the label in Change
   model — **accepted** as consistent with the CSS and Build's screenshot observation; not seen by
   QA. `.summary-actions` sets no alignment for its field and actions row. Pre-existing. Low (Q4).
5. `tests/smoke/test_llm_providers.py:68`, classification smoke test passes with empty labels —
   **confirmed**: the subset checks and loops all pass on empty dicts. The plan keeps these
   assertions and the code is pre-existing. Medium (Q5).

Build's other observations:

- Inputs stop short of the panel width at desktop: **rejected**; `design.md` sets a 560px maximum
  and the T026 plan decision allows that literal.
- Remove prompt's confirm button is green: noted, Low (Q6).

## Issues

Blocking: none.

Non-blocking:

- **Q1 (Medium)** Spill check counts hidden status lines. Skip elements with
  `getClientRects().length === 0`. Does not block: it passes now and cannot hide a defect.
- **Q2 (Low)** Spill check depends on `.summary-card`. Select through `data-testid`
  (`provider-card`, `mealie-card`) and assert that something was matched. Does not block: the
  class exists today and the check is effective.
- **Q3 (Medium)** No vertical gap between fields and buttons in the add form and Mealie form (also
  the model select and Save after a check, by the same rules). The mockup shows a clear gap. Does
  not block: pre-existing, the layout and components named in the plan's Design list are present,
  and no control is shown to be overlapped, clipped or unusable.
- **Q4 (Low)** Change model's Save and Cancel do not line up with the select at desktop width. Does
  not block: pre-existing and cosmetic.
- **Q5 (Medium)** The classification smoke test accepts a model that labels nothing. Requiring a
  label for the sent recipe and ingredients would make the live check meaningful. Does not block:
  the plan keeps these assertions, with "completes" meaning no `LlmError`. Until this is changed,
  a human run should not read a pass as proof that the model produces labels.
- **Q6 (Low)** The remove prompt's confirm button uses the primary style. Does not block:
  pre-existing and outside the four picker states.
- **Q7 (Low)** The blank-gap part of the CSS fix has no regression assertion of its own; only the
  status spill is asserted. Does not block: no criterion requires it.
- **Q8 (Medium)** Verification gaps: the keyless smoke run and the mockup screenshot comparison
  were not run, and `factory/validate screens` is not configured (as noted at T034 QA). Does not
  block: the skip code is unchanged and no mismatch beyond those above is evidenced.

### Follow-ups

Candidate follow-up task, "Settings form polish and test hardening": Q1, Q2, Q3, Q4, Q5, Q7.

For a human: run the keyless smoke command from the plan (expect 9 skipped), look at the AI
providers section at both widths, and configure `factory/validate screens`.

## Test Coverage Review

- Criteria 1 to 8: `test_model_picker_flow[1280]` and `[375]`. The task changes no behaviour, so
  these pin existing behaviour and would not fail without the diff, except through `_check_fits`.
- CSS fix: Build reports the spill assertion failing on 2 tests at 375px before the fix; QA did not
  reproduce this. The blank gaps are not asserted (Q7).
- Criterion 9: no automated test of the helper; the smoke tests are run by hand.
- Criterion 10: `tests/unit/test_smoke_layout.py` guards imports, markers and the three
  parametrised tests; nothing in the default run asserts the skips.
- Criterion 11: no automated or QA visual check.
- The existing `test_settings_flows_make_no_external_requests` now uses `_assert_same_origin`,
  which is stricter (it also requires a non-empty request list).
