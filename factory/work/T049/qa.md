# T049 QA — Check key and Save row

Run: RUN-2026-12-02-T049-QA-REV2. Base: 5349cf842c50b51582f81cb4d7535765a18dd359. Code under review:
7a46c87 (f2e4a88 only adds the build record). First QA round for this task.

## Verdict

Pass With Minor Issues

No blocking issue was found. One check could not be run and is not counted as passed: the
screenshot comparison with `factory/design/screens/settings.png` (task criterion 3, plan AC5 in
part). `factory/validate screens` reports `FAIL  screens: not configured in factory.toml
[validate]`. A human should look at the AI providers section at 1280px and 375px.

## Acceptance Criteria Review

`factory/validate all` was re-run: RESULT PASS (3/3). Lint passes (215 files formatted), mypy finds
no issues in 210 files, and pytest reports 1529 passed, 36 skipped, 9 deselected. This matches the
build record.

Task criteria:

| # | Criterion | Result | Evidence |
|---|---|---|---|
| T1 | AT-038 enabled and passes; AT-029, AT-031 pass unchanged | Met | The three skip markers and the unused `import pytest` are removed, with no assertion touched (diff). `acceptance.toml` AT-038 `enabled = true`. `test_f28_model_picker.py` and `test_f30_change_model.py` are not in the diff and pass in the full run. |
| T2 | Check key still posts the typed key; Enter and Save behave as before | Met (normal use) | `test_check_key_and_save_row[1280/375]`: first click, second click on the swapped button and Enter in the key field each record `PROVIDER_KEY` in `fake_finder.key_checks` (1, 2, 3). Enter does not link a provider (`provider-card` count 0), and Save then links it. Integration: the full-page `provider-check` keeps `formaction` and `hx-post` = `/settings/providers/anthropic/test`. There is a timing edge case right after a swap (Q1). |
| T3 | Screen matches the mockup at desktop and phone | **Visual comparison not run** | Checked by code and browser geometry only. Check key (`btn-secondary`) and primary Save sit in one row with equal top edge, Check key on the left, at 1280 and 375. The dropdown is above the row. `_check_fits` covers no sideways scroll and 44px targets. CSS adds only token variables (`--space-4`). The mockup predates the model picker, so it binds for styling only (T044 decision). Build compared screenshots by eye in its first run. QA did not see them. |
| T4 | `factory/validate all` passes | Met | See above. |

Plan criteria:

| # | Result | Evidence |
|---|---|---|
| AC1 | Met | `test_f37_check_key_and_a_disabled_save_share_a_row`: picker, key input, status, then Check key, with Save next and disabled. |
| AC2 | Met | `test_f37_after_a_good_check_status_and_model_are_above_the_row`. |
| AC3 | Met | The good-key, rejected-key (new test) and 422 blank-key HTMX replies start with the wrapper. They contain `provider-check` and `provider-save` and have no `<form>`, `<input>` or key. Save is disabled and there is no select in the failure cases. |
| AC4 | Met | See T2. Check key comes before Save in tree order, so it stays the form's default button for Enter. `formaction` is kept. |
| AC5 | Met, except visual | Browser `_assert_one_row` checks both rows at both widths. The Change model dropdown is above the row at 375. `_check_fits` passes. |
| AC6 | Met | No `data-testid` renamed or removed (template diff). |
| AC7 | Met | See T1, T4. |

Design and standards: the markup follows the plan exactly. Check key moved with every attribute plus
`id="provider-check-key"`. The old `.actions` div was deleted, and `actions-row` was added in both
places. Nothing sits between the paired buttons. The CSS matches the plan's rule list.
`.actions.actions-row` (two classes) beats the phone `.actions { flex-direction: column }`
regardless of order. `flex: 1 1 0` overrides the card's `width: 100%`. `display` is not set on
`#provider-test-result > *`, so `[role="status"]:empty` stays hidden. The plain `.actions` rule is
unchanged. No route, service, message, dependency, ADR or `tokens.css` change. There is no
`.github/` change, and no previously active acceptance test was edited.

One small deviation: the plan records "the Change model form's desktop arrangement is left as it
is". Build reports that Save and Cancel are now 40px high and centred beside the dropdown field
instead of stretched. This comes from the plan's own `.actions.actions-row { align-items: center }`
rule, so it is consistent with the plan's Design section, though not with the wording of that
decision (Q3).

## Correctness Pass Findings

1. `src/mealie_manager/web/templates/partials/provider_status.html:7`, the settle window:
   **confirmed**, with Build's account of the effect. The reviewer's "full-page reload" account is
   **rejected**. Evidence from the vendored htmx 2.0.4 source (`web/static/htmx.min.js`):
   - The swapped-in nodes are processed (`kt`) in settle tasks. These run after `settleDelay`,
     which defaults to 20ms (`defaultSettleDelay:20`; `if(r.settleDelay>0) setTimeout(c, …) else
     c()`).
   - The enclosing `<form>` is not swapped and stays processed. Its click and focusin tracking
     (`At`/`Tt`) records the unprocessed new button as `lastButtonClicked`. Its submit listener
     calls `preventDefault`, so there is no native navigation and no page reload.
   - `de()` then takes that button's `formaction` (`/settings/providers/<name>/test`), but uses the
     form's `hx-target="#ai-providers"` and `outerHTML`.
   - The request carries `HX-Request`, so `check_provider_key` returns only the
     `#provider-test-result` wrapper. That wrapper replaces the whole AI providers section.
   - Result: the picker and key field disappear. The status line and the two buttons are left
     outside any form, so Save and a further Check key no longer work. The section id is gone,
     and the user must reload the page (the typed key is lost). Nothing is written, because the
     test route stores nothing.

   This is triggered only by a click or Enter that lands within 20ms after a reply is swapped in.
   A single press, a second press after the reply, and a double-click while the request is in
   flight all behave correctly; the in-flight case is queued on the old button and then dropped
   because that button is detached. So it is an edge case outside normal use. It is still new with
   this task, and the fix is one token. **Medium, non-blocking (Q1).**

   About the suggested remedy `hx-swap="outerHTML settle:0ms"`: by the same source,
   `settle:0ms` parses to 0 and the settle tasks, including `processNode` on the new button, run
   synchronously inside the swap. That closes the window entirely. QA verified this by reading the
   source, not by running it.
2. `tests/browser/test_settings_cards.py:277`, ids and an htmx internal: **confirmed**, Low (Q2).
   - The `#provider-picker` and `#provider-openai-api-key` selectors follow the file's existing
     helpers (lines 45, 47, 168). The key input has no `data-testid` in the vocabulary, so for that
     input the id is the only stable hook. `provider-picker` does have a test id and should use it.
   - The wait on `htmx-internal-data.listenerInfos` depends on htmx internals. htmx is vendored and
     pinned (2.0.4), so an upgrade is a deliberate change. If it broke, the wait would time out and
     fail loudly, never pass falsely.
   - If Q1 is fixed with `settle:0ms`, the button is wired when the swap completes. The test could
     then wait on the swapped `provider-check` element (for example, its `data-stale` marker being
     gone) and drop the internal read.

## Issues

Blocking: none.

Non-blocking:

- **Q1 (Medium)** A click or Enter within ~20ms after a Check key reply is swapped in replaces the
  whole AI providers section with the bare result wrapper (see finding 1). Proposed fix:
  `hx-swap="outerHTML settle:0ms"` on Check key, plus a browser test that presses Enter right after
  the reply without waiting for wiring. Does not block: it needs a press inside a 20ms window after
  the reply, which is outside normal use, and it writes nothing and recovers on reload.
- **Q2 (Low)** The new browser test selects the picker by id and waits on
  `htmx-internal-data.listenerInfos`. Does not block: it follows the file's existing pattern, htmx is
  pinned, and a break would fail loudly.
- **Q3 (Low)** On desktop, Change model's Save and Cancel are now centred, at normal height, beside
  the dropdown field, which includes its label. The plan decision said that arrangement would be
  left as it is. Does not block: it follows the plan's own CSS rule, the buttons stay in one row
  after the dropdown (AT-038), and it is cosmetic. Whether they should align to the select's
  baseline is a matter for the human visual check.
- **Q4 (Medium)** Verification gap: the screenshot comparison with the mockup was not run, and
  `factory/validate screens` is still not configured (also noted at T034 and T044 QA). Does not
  block: the row layout is asserted geometrically at both widths and no mismatch is evidenced.

### Follow-ups

Candidate follow-up task, "Check key swap hardening": Q1 (`settle:0ms` plus an immediate-Enter
browser test), Q2 (the `provider-picker` test id, and dropping the htmx-internal wait once Q1 lands)
and Q3 (align the Change model buttons with the select at desktop if the visual check wants it).

For a human: look at the Add AI provider form (unchecked, rejected key, checked with dropdown) and
Change model at 1280px and 375px against `factory/design/screens/settings.png`, and configure
`factory/validate screens`.

## Test Coverage Review

- AC1 and AC2: the AT-038 tests assert that the status (and select) come before Check key, with Save
  immediately after it. Both would fail on the base commit, where Check key came before the status.
- AC3: `test_htmx_test_returns_only_the_result_wrapper` (extended),
  `test_htmx_rejected_key_wrapper_keeps_the_button_row` (new) and
  `test_htmx_test_without_a_key_is_a_422_wrapper` (extended). The `provider-check` presence
  assertions would fail without the template move.
- AC4: the browser test's second press and Enter press would fail if the moved button lost its
  `hx-post` or its place as the first submit button. The `formaction` and `hx-post` integration
  assertion pins the no-JavaScript path. The Q1 timing case has no test.
- AC5: `_assert_one_row` would fail on the base commit at 375px, where the phone `.actions` rule
  stacked the buttons. Phone fit and 44px targets come from the existing `_check_fits` calls.
- AC6 and AC7: covered by the unchanged AT-029 and AT-031 and the full suite.
- Task criterion 3: no automated or QA visual check.
