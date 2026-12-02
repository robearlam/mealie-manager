# QA Review — T052: Browser flows and live smoke test

Task: T052
Run: RUN-2026-12-02-T052-QA
Date: 2026-12-02
Base commit: 34f7cb075b3087c1a0f61c33527eedea4c11cb36
Build commit: 6bb7cc8

## Verdict

**Issues Found**

There is one blocking issue, B1. The new phone header rule (`white-space: nowrap` with no way to
shrink) makes every page with the nav scroll sideways on viewports narrower than about 363 px. That
includes 360 px, the most common Android width. Before this task the header wrapped at those widths
but did not overflow, so this is a regression, and it is the kind of horizontal overflow criterion 5
forbids. The tests cover only 375 px, so they cannot catch it.

Everything else is met or non-blocking. `factory/validate all` passed when I reran it. The smoke
test's skip-without-keys behaviour was not run, by Build or by me. It is listed under Checks not run
and not counted as passed.

## Acceptance Criteria Review

Evidence: `git diff 34f7cb0..HEAD` (6 files: `app.css`, README, three browser test files and one
smoke file) and my own run of `factory/validate all`: lint passed, mypy passed (219 files), pytest
gave 1643 passed, 18 skipped, 12 deselected. 12 deselected = 9 existing smoke tests + the 3 new
`test_plan_run.py` cases, so the new module collects without keys and stays deselected.

Plan criteria:

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Make plan held at search: read/sort/build `done`, search `running`, check `waiting`; then `/plans/<id>`, `plan-grid`, no overlay | Met | `test_run_flows.py` `_hold_search` wraps `fake_finder.find_recipe_urls` with an `Event` on the real launcher thread (no `run_launcher` override, no sleeps, `release.set()` in `finally`). `_make_plan_held` asserts the five states, then `_expect_finished_plan`. Passes at 1280 and 375. Screenshot `flow-overlay-375.png` shows the states in words |
| 2 | Mealie failure: entered values kept after **Back to the form**, Make plan enabled, URL `/` | Met | `test_back_to_the_form_keeps_the_entered_values`: start, days and people committed. Lunch and same-meal leftovers are ticked with a `data-stale` swap wait. `fake_mealie.api_key` is rotated, `read` = `failed`, then `run-back`. `to_have_value`, `to_be_checked`, `to_be_enabled` and `to_have_url(form_url)` are all asserted |
| 3 | Regenerate held: no `run-step-read`, sort `skipped`, search `running`; then overlay gone, `plan-grid` at the same URL | Met | `_regenerate_held` (after `release.clear()`). Screenshot `flow-regenerate-375.png` |
| 4 | Check key left of Save on one row; Save disabled before a check, enabled after | Met | `test_check_key_and_save_row` now adds `to_be_disabled` before the first check and `to_be_enabled` after it. `_assert_one_row` was already there |
| 5 | No horizontal overflow in the flows; same-origin requests only | Met at the tested widths (see B1, L1) | `assert_no_overflow` on the form, the running and failed overlays, the plan page and the provider form (`_check_fits`). `assert_same_origin` in all three flow tests and the button-row test. B1 is overflow at widths the criterion does not name. L1 is that a document-level check cannot see overflow inside the fixed overlay. The screenshots show the overlay fits at 375 |
| 6 | Screen: panel right of the form at 1280 and below it at 375; 44 px targets at 375 | Met | `test_new_plan_screen_matches_the_layout`: bounding boxes, 10 targets ≥ 44 px, plus brand/Log out not wrapping at 375 |
| 7 | Smoke test collects with no keys; each case skips when a variable is unset; stays deselected | Partly verified | Collection and deselection are verified (12 deselected in my run). The skip was **not run** (see Checks not run). By inspection, `_required` calls `pytest.skip` on the first missing variable before `create_app` or any client is built |
| 8 | `factory/validate all` passes | Met | My rerun: PASS 3/3 |

Task file criteria:

- Browser flows pass in `factory/validate test` at both widths: **Met**.
- Smoke test collects without keys and skips without them: collection **Met**; skip **not run**.
- Screen matches its mockup's layout, components and states at desktop and phone width: **Met**,
  with small frame-spacing differences (L3). `factory/validate screens` reports "not configured in
  factory.toml", so I compared the test's screenshots by eye. I checked
  `test-results/new-plan-1280.png` and `new-plan-375.png` against
  `factory/design/screens/new-plan.png`. At 1280 the form is on the left with the "How plans are
  made" panel on the right, the three-field row, the meal tiles in a row and the leftover tiles
  stacked. At 375 everything is in one column with the panel below. Basil is used for the brand and
  actions. The differences already decided in T029 and T051 ("People", "No leftovers", no slot
  hint, the "See your plans" link) are not reopened.
- `factory/validate all` passes: **Met**.

CI and contract: no `.github/` change. No acceptance test file is touched. In
`test_settings_cards.py` the private origin helper moved to the shared conftest (same body) and new
assertions were added. No assertion was removed or weakened.

**Checks not run:**

- `env -u MEALIE_SMOKE_URL -u MEALIE_SMOKE_API_KEY -u ANTHROPIC_API_KEY -u OPENAI_API_KEY -u
  GEMINI_API_KEY uv run pytest tests/smoke/test_plan_run.py -m smoke -rs`. Build's session denied
  it, and my permissions allow only `factory/validate` and read-only git. I did not run the smoke
  module any other way, because keys might be set in the environment and the calls are billed.
  Depends on it: plan criterion 7 (the skip half) and the task's second criterion (the skip half).
  Inspection only, not counted as passed.
- The smoke test body has never run against a real Mealie or provider. The task puts that out of
  scope (it is for the human).
- `factory/validate screens`: not configured. I compared by eye instead (above).
- No browser measurement below 375 px. B1 is derived (below), not measured.

## Correctness Pass Findings

1. **`app.css:1385-1387`, `white-space: nowrap` overflows the header below about 363 px.**
   **Confirmed: blocking (B1).** The nav is a flex row without `flex-wrap`. Its items' minimum
   width is their min-content width, and with `nowrap` that is the full one-line width of
   "Mealie Manager" and "Log out". The derivation uses Build's own observation: before the fix the
   header wrapped at 375 px. So the one-line content plus three 16 px gaps was wider than 343 px
   (375 − 2 × 16 padding). The fix saves 3 × 4 px of gap, so the one-line content is still wider than
   331 px. At 360 px only 328 px are available, so the nav overflows its box by at least 3 px. At
   320 px it overflows by more than 40 px. Nothing in `app.css` sets `overflow-x` on `html`, `body`
   or the header, so the document scrolls sideways and Log out moves partly off-screen. This
   applies to every page. Before the task the header wrapped onto two lines at those widths but did
   not scroll. Not measured in a browser, but the bound follows from the build's observation and the
   CSS.
2. **`tests/smoke/test_plan_run.py:49,55`, a failing helper assert can print the raw Mealie or
   provider key.** **Confirmed: Medium, non-blocking (M1).** pytest renders the first and last
   traceback entries in long style with `funcargs=True`. So when an assert inside
   `_connect_mealie(client, base_url, api_key)` or `_recommended_model(provider, key)` fails, the
   output lists `api_key = '…'` / `key = '…'`. For example, a wrong `MEALIE_SMOKE_URL` makes the
   `mealie-card` assert fail. This goes against the plan's "Never put a key in an assert message or
   print it". `tests/smoke/test_llm_providers.py:44` has the same pattern. It doesn't block: the test
   is hand-run and deselected everywhere else, and the output reaches only the terminal of the
   person who supplied the key. It is not app code, so no product secret-handling rule is broken.
3. **`tests/browser/test_run_flows.py:83,99,166`, the overflow check cannot see the overlay's own
   content.** **Confirmed: Low, non-blocking (L1).** `run-overlay` is `position: fixed`, and
   fixed-position content does not add to the root's `scrollWidth`. So `assert_no_overflow` during
   the overlay proves only that the page behind it fits. It doesn't block: the screenshots
   `flow-overlay-375.png`, `flow-overlay-failed-375.png` and `flow-regenerate-375.png` show the
   dialog fits with margin, and `test_run_overlay.py:120` pins the overlay box to the viewport.
4. **`README.md:87-98`, the smoke section is out of date.** **Confirmed: Low, non-blocking (L2).**
   The section points to model constants in `config.py` that ADR-014 removed (this part predates the
   task). Its intro still says "small" calls, but with `MEALIE_SMOKE_*` set, the general
   `uv run pytest -m smoke` command now also runs the plan run, which classifies the whole library.
   It doesn't block: the new paragraph right below states the billed library classification, and
   both Build and the plan reported the stale text.

## Issues

Blocking:

- **B1 (High).** `src/mealie_manager/web/static/app.css:1379-1387`. The phone header can no longer
  shrink, so at viewports narrower than about 363 px (360 px Android phones, 320 px small phones)
  every page with the nav scrolls sideways and Log out moves partly off-screen. Before the task
  these widths wrapped the header without overflow, so this is a regression in normal use.
  Suggested fix (Build's choice): let the brand shrink at phone widths, for example
  `.brand { min-width: 0; overflow: hidden; text-overflow: ellipsis; }` inside the phone query, or a
  smaller brand size or tighter gaps under about 400 px. Keep the nav items on one line. Add 360 px
  (and ideally 320 px) to `test_new_plan_screen_matches_the_layout`, or to a nav-only check, with
  `assert_no_overflow`, so the regression has a test that fails today.

Non-blocking:

- **M1 (Medium).** `tests/smoke/test_plan_run.py:49-59`, plus the same pattern in
  `tests/smoke/test_llm_providers.py:44`. Raw keys passed as helper arguments appear in pytest
  failure tracebacks. Doesn't block: the module is hand-run, never in CI, and the output reaches only
  the key owner's terminal. Fix: don't pass keys into helpers that assert. Read them inside the
  helper, or set `__tracebackhide__ = True` there, or wrap the key in a value with a redacted
  `__repr__`.
- **L1 (Low).** `tests/browser/test_run_flows.py`. A document-level overflow check doesn't measure
  overflow inside the fixed overlay. Doesn't block: the screenshots and the existing overlay
  geometry test show the dialog fits. Fix: also compare `run-overlay`'s `scrollWidth` with its
  `clientWidth`.
- **L2 (Low).** `README.md:87-98`. The stale model-constant text, and "small" calls is now
  inaccurate when `MEALIE_SMOKE_*` is set. Doesn't block: the new paragraph states the cost.
- **L3 (Low).** At 1280 px the page frame differs from `new-plan.png`: content starts at x = 112 px,
  not 80 px (`max-width: 1120px` centred plus `--space-8` padding), and the top padding is 24 px,
  not 40 px. Doesn't block: layout, components, hierarchy and colours match. It is a page-wide frame
  rule from earlier tasks, and this task only allows layout-bug fixes.
- **L4 (Low).** In the failed overlay, "Building the plan" reads "Waiting" while sort, search and
  check read "Skipped" (`flow-overlay-failed-375.png`). Doesn't block: it is existing T050 run
  logic, the failure and **Back to the form** work, and every state is shown in words.

No finding contradicts an acceptance criterion or a recorded decision, so there are no spec
questions and nothing to add to `factory/decisions.md`.

## Test Coverage Review

- Criteria 1 and 3: `test_make_plan_and_regenerate_through_the_overlay[1280, 375]` uses the real
  worker thread. It would fail if the overlay skipped a state, never finished, or stayed after the
  run.
- Criterion 2: `test_back_to_the_form_keeps_the_entered_values[1280, 375]` asserts every entered
  value, the checkboxes and radios, Make plan enabled, and the URL.
- Criterion 4: `test_check_key_and_save_row` would fail if Save were enabled before a check.
- Criterion 5: overflow and origin are asserted at every flow stage, but only at 1280 and 375. No
  test covers widths below 375, which is how B1 got through. The overlay's internal overflow is not
  measured (L1).
- Criterion 6: `test_new_plan_screen_matches_the_layout` uses bounding-box assertions. The header
  one-line asserts (`brand height < 36`, `nav-logout height == 44`) would fail without the `app.css`
  change at 375, so the fix is guarded at that width.
- Criterion 7: collection and deselection are covered by `factory/validate`. No automated test
  proves the skip, and it was not run (see Checks not run).
- The tests follow the determinism rules: the step is held with an `Event` with a timeout and
  released in `finally`, every wait uses `expect`, and there are no `wait_for_timeout` or sleep
  calls. The smoke test's use of the real clock (`date.today()`) is allowed for smoke tests.

## Follow-ups

Candidate follow-up task, "Smoke and overlay test hygiene" (non-blocking, grouped):

- Keep keys out of smoke-test tracebacks in both smoke modules (M1).
- Measure overflow inside `run-overlay` as well as the document (L1).
- Rewrite the README "Smoke tests" section for ADR-014 (no model constants) and say which tests
  are cheap and which classify the whole library (L2).
- Decide whether steps after a failed step should read "Skipped" rather than "Waiting" (L4).
- Decide whether to align the page frame (side and top padding) with the mockup at desktop width
  (L3).

For the human: run the Checks-not-run command (expect 3 skipped) before running the smoke test with
real keys.
