# QA Review — T052: Browser flows and live smoke test

Task: T052
Run: RUN-2026-12-02-T052-QA-2
Date: 2026-12-02
Base commit: 34f7cb075b3087c1a0f61c33527eedea4c11cb36
Build commits: 6bb7cc8 (first build), fac0c5c (fix for B1)

This is a full re-review of `git diff 34f7cb0..HEAD`. No verdict is carried over from round 1.

## Verdict

**Pass With Minor Issues**

The round-1 blocking issue B1 is fixed. Below 400 px the header now uses 8 px gaps and tighter
Log out padding, and sets the brand to 15 px. The brand can also shrink (`min-width: 0`, `overflow:
hidden`, `text-overflow: ellipsis`), so the nav can no longer push the document wider than the
viewport at any phone width. A new test, `test_header_fits_narrow_phones[360, 320]`, checks this.
Build reports that the test failed before the CSS change. I looked at `test-results/header-320.png`
and `header-360.png`: everything is on one line, nothing is cut off, and nothing scrolls sideways.

There are no blocking issues. The remaining items are non-blocking (M1, L1 to L5). The smoke test's
skip-without-keys behaviour was still not run, by Build or by me. It is listed under Checks not run
and not counted as passed.

## Acceptance Criteria Review

Evidence: `git diff 34f7cb0..HEAD` (6 files: `app.css`, README, `tests/browser/conftest.py`,
`test_run_flows.py`, `test_settings_cards.py`, `tests/smoke/test_plan_run.py`). `git show fac0c5c`
for the fix. My own run of `factory/validate all`: lint passed (224 files formatted), mypy passed
(219 source files), pytest gave 1645 passed, 18 skipped, 12 deselected. That is two more passed than
round 1, from the new 360 and 320 header cases. 12 deselected = 9 existing smoke tests + the 3
`test_plan_run.py` cases.

Plan criteria:

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Make plan held at search: read/sort/build `done`, search `running`, check `waiting`; then `/plans/<id>`, `plan-grid`, no overlay | Met | `test_run_flows.py` `_hold_search` wraps `fake_finder.find_recipe_urls` with an `Event` on the real launcher thread (no `run_launcher` override, no sleeps, `release.set()` in `finally`). `_make_plan_held` asserts the five states, then `_expect_finished_plan`. Passes at 1280 and 375 |
| 2 | Mealie failure: entered values kept after **Back to the form**, Make plan enabled, URL `/` | Met | `test_back_to_the_form_keeps_the_entered_values`: start, days and people committed; lunch and same-meal leftovers ticked with a `data-stale` swap wait; `fake_mealie.api_key` rotated; `read` = `failed`; then `run-back`, `to_have_value`, `to_be_checked`, `to_be_enabled`, `to_have_url(form_url)` |
| 3 | Regenerate held: no `run-step-read`, sort `skipped`, search `running`; then overlay gone, `plan-grid` at the same URL | Met | `_regenerate_held`, after `release.clear()` |
| 4 | Check key left of Save on one row; Save disabled before a check, enabled after | Met | `test_check_key_and_save_row`: `to_be_disabled` before the first check, `to_be_enabled` after it, plus the existing `_assert_one_row` |
| 5 | No horizontal overflow in the flows; same-origin requests only | Met | `assert_no_overflow` on the form, the running and failed overlays, the plan page and the provider form. `assert_same_origin` in the three flow tests and the button-row test. The round-1 sub-375 px overflow (B1) is fixed and tested at 360 and 320. Overflow inside the fixed overlay is not measured (L1) |
| 6 | Screen: panel right of the form at 1280 and below it at 375; 44 px targets at 375 | Met | `test_new_plan_screen_matches_the_layout`: bounding boxes, 10 targets of at least 44 px, brand and Log out on one line at 375 |
| 7 | Smoke test collects with no keys; each case skips when a variable is unset; stays deselected | Partly verified | Collection and deselection verified (12 deselected). The skip was **not run** (see Checks not run). By inspection, `_required` calls `pytest.skip` on the first missing variable, before `create_app` or any client is built |
| 8 | `factory/validate all` passes | Met | My rerun: PASS 3/3 |

Task file criteria:

- Browser flows pass in `factory/validate test` at both widths: **Met**.
- Smoke test collects without keys and skips without them: collection **Met**; skip **not run**.
- Screen matches its mockup's layout, components and states at desktop and phone width: **Met**,
  with small frame-spacing differences (L3). `factory/validate screens` reports "not configured in
  factory.toml", so I compared by eye. I checked `test-results/new-plan-1280.png` and
  `new-plan-375.png` against `factory/design/screens/new-plan.png`, as in round 1. The fix doesn't
  change anything at 375 px or wider (the new query is `max-width: 399px`). The decided T029/T051
  differences are not reopened.
- `factory/validate all` passes: **Met**.

B1 fix (fac0c5c), checked against the CSS and markup: `.brand` is a `<span>` directly inside the
flex `nav`, so it is a flex item. With `min-width: 0` and `overflow: hidden` it can shrink below its
text width, which takes up any shortfall. The `ul` keeps its one-line width under the existing
`white-space: nowrap`. The query only changes gaps, padding and the brand at widths below 400 px.
The new test asserts no document overflow, the brand on one line and not cut off
(`scrollWidth <= clientWidth`), every nav item 44 px high, and every nav item inside the 16 px page
padding. The padding check covers the 360 px case Build observed, where Log out ran into the
padding without scrolling the document. So the test fails for the pre-fix CSS at both widths, as
Build's before/after evidence shows.

CI and contract: no `.github/` change. No acceptance test file is touched. In
`test_settings_cards.py` the private origin helper moved to the shared conftest (same body) and new
assertions were added. No assertion was removed or weakened.

**Checks not run:**

- `env -u MEALIE_SMOKE_URL -u MEALIE_SMOKE_API_KEY -u ANTHROPIC_API_KEY -u OPENAI_API_KEY -u
  GEMINI_API_KEY uv run pytest tests/smoke/test_plan_run.py -m smoke -rs` (expect 3 skipped).
  Build's session denied it, and my permissions allow only `factory/validate` and read-only git. I
  did not run the smoke module any other way, because keys might be set in the environment and the
  calls are billed. Depends on it: plan criterion 7 (the skip half) and the task's second criterion
  (the skip half). Checked by inspection only, not counted as passed.
- The smoke test body has never run against a real Mealie or provider. The task puts that out of
  scope (it is for the human).
- `factory/validate screens`: not configured. I compared screenshots by eye instead.

## Correctness Pass Findings

1. **`README.md:97`, the smoke section points to a default model constant that no longer exists,
   and calls the smoke calls "small".** **Confirmed: Low, non-blocking (L2).** Lines 96-98 tell the
   reader to update "the constant in `src/mealie_manager/config.py`". ADR-014 removed it, and that
   text predates this task. Line 88 says "(small ones)", but with `MEALIE_SMOKE_*` set, the general
   `uv run pytest -m smoke` on line 92 now also runs `test_plan_run.py`, which classifies the whole
   library. It doesn't block: the new paragraph right below (lines 100-103) states the billed library
   classification. Both the plan and Build reported the stale text, and the task only adds a
   paragraph.
2. **`tests/smoke/test_plan_run.py:48` and `:58`, a failing live smoke test can print raw keys.**
   **Confirmed: Medium, non-blocking (M1).** pytest shows the arguments of the failing frame in long
   tracebacks. So if the assert in `_connect_mealie(client, base_url, api_key)` (line 58) fails, the
   output lists `api_key = '…'`. If an assert in `_recommended_model(provider, key)` (lines 50-51)
   fails, it lists `key = '…'`. A wrong `MEALIE_SMOKE_URL` is enough to trigger the first. This goes
   against the plan's "Never put a key in an assert message or print it".
   `tests/smoke/test_llm_providers.py` has the same pattern. It doesn't block: the module is hand-run
   and deselected everywhere else, the output reaches only the terminal of the person who supplied
   the key, and no app secret-handling rule is broken.
3. **`src/mealie_manager/web/static/app.css:1529`, the narrow-phone rule hard-codes
   `font-size: 15px`.** **Rejected as stated, with a related Low (L5).** `tokens.css` defines no
   font-size tokens, only colours, spacing, radii, font families and shadow. `design.md` gives the
   type sizes in px (15px/600 slot names, 13px/600 controls), and `app.css` uses px font sizes
   throughout (about 50 rules). So no token exists that the rule should have used. 15 px is a size
   the design already uses. The new rule's gaps and padding do use `--space-2`. The related point is
   L5: `design.md` says the brand is 18px/700, and below 400 px it is now 15 px. That is a small,
   deliberate deviation needed to fit 320 px phones, so it doesn't block.

Round-1 findings re-checked: L1 (overlay inner overflow not measured), L3 (desktop frame padding vs
mockup) and L4 (a step after a failed step reads "Waiting") are unchanged by fac0c5c and still apply.

## Issues

Blocking: none.

Non-blocking:

- **M1 (Medium).** `tests/smoke/test_plan_run.py:48-58`, plus the same pattern in
  `tests/smoke/test_llm_providers.py`. Raw keys passed as helper arguments show up in pytest failure
  tracebacks. Doesn't block: the module is hand-run, never in CI, and the output reaches only the key
  owner's terminal. Fix: read the keys inside the helpers, or set `__tracebackhide__ = True`, or wrap
  the key in a value with a redacted `__repr__`.
- **L1 (Low).** `tests/browser/test_run_flows.py`. A document-level overflow check can't see
  overflow inside the fixed `run-overlay`. Doesn't block: the round-1 screenshots and
  `test_run_overlay.py`'s geometry test show the dialog fits. Fix: also compare the overlay's
  `scrollWidth` with its `clientWidth`.
- **L2 (Low).** `README.md:87-98`. The model-constant text is stale, and "small" calls is wrong when
  `MEALIE_SMOKE_*` is set. Doesn't block: the new paragraph states the cost.
- **L3 (Low).** At 1280 px the page frame differs from `new-plan.png`: content starts at x = 112 px,
  not 80 px, and the top padding is 24 px, not 40 px. Doesn't block: layout, components, hierarchy and
  colours match. It is a page-wide frame rule from earlier tasks, and this task only allows
  layout-bug fixes.
- **L4 (Low).** In the failed overlay, "Building the plan" reads "Waiting" while the later steps read
  "Skipped". Doesn't block: it is existing T050 run logic, and every state is shown in words.
- **L5 (Low).** `app.css:1525-1530`. Below 400 px the brand is 15 px, not the design's 18 px. Doesn't
  block: it is the smallest change that fits the one-line header at 320 px, it uses a size from the
  design's own scale, and it is unchanged at 400 px and wider.

No finding contradicts an acceptance criterion or a recorded decision, so there are no spec
questions and nothing to add to `factory/decisions.md`.

## Test Coverage Review

- Criteria 1 and 3: `test_make_plan_and_regenerate_through_the_overlay[1280, 375]` uses the real
  worker thread. It would fail if the overlay skipped a state, never finished, or stayed after the
  run.
- Criterion 2: `test_back_to_the_form_keeps_the_entered_values[1280, 375]` asserts every entered
  value, the checkboxes and radios, Make plan enabled, and the URL.
- Criterion 4: `test_check_key_and_save_row` would fail if Save were enabled before a check.
- Criterion 5: overflow and origin are asserted at every flow stage at 1280 and 375. The header is
  now also covered at 360 and 320 by `test_header_fits_narrow_phones`, which failed before the fix
  (Build's evidence) and passes now (my run). The overlay's internal overflow is not measured (L1).
- Criterion 6: `test_new_plan_screen_matches_the_layout` uses bounding-box assertions. The header
  one-line asserts would fail without the phone-width `app.css` rules.
- Criterion 7: collection and deselection are covered by `factory/validate`. No automated test
  proves the skip, and it was not run (see Checks not run).
- The tests follow the determinism rules: the step is held with an `Event` that has a timeout and is
  released in `finally`, every wait uses `expect`, and there are no `wait_for_timeout` or sleep
  calls. The new header test uses only fakes. The smoke test's real clock (`date.today()`) is allowed
  for smoke tests.

## Follow-ups

Candidate follow-up task, "Smoke and overlay test hygiene" (non-blocking, grouped):

- Keep keys out of smoke-test tracebacks in both smoke modules (M1).
- Measure overflow inside `run-overlay` as well as the document (L1).
- Rewrite the README "Smoke tests" section for ADR-014 (no model constants), and say which tests are
  cheap and which classify the whole library (L2).
- Decide whether steps after a failed step should read "Skipped" rather than "Waiting" (L4).
- Decide whether to align the desktop page frame with the mockup (L3), and whether the design should
  record the 15 px narrow-phone brand size (L5).

For the human: run the Checks-not-run command (expect 3 skipped) before running the smoke test with
real keys.
