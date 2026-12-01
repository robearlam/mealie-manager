# T028 QA Review

Run: RUN-2026-12-01-T028-QA. Base commit: 5edef46ffd7f2a12a141386c6ca71b8e7bfb16bf.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint PASS, typecheck PASS, test PASS (1094 passed, 21 skipped, 3 deselected). No blocking issues. The visual match with the mockups is unverified (see Acceptance Criteria Review and Test Coverage Review).

## Acceptance Criteria Review

- Markup and test ids: `partials/plan_grid.html` keeps every `data-testid`, the `#plan-grid` id and target, and all `hx-*` attributes. The partial still starts with `<section id="plan-grid"`. A new integration test checks the page and the swapped partial. Met.
- Heading, summary, grid, slot kinds, chips, servings line, `slot-note`: present in markup. Leftover slot text still reads `Leftovers: <name>` (hidden prefix, a space, then the name). `from <Day> <meal>` is rendered outside the slot test-id element. Met in markup.
- `SlotView.leftover_from` is filled from the existing `leftover_of_slot_id`, with no schema change. Met, and tested.
- Status messages are moved under the heading. Their test ids and text are unchanged. Met.
- Tokens only: a grep of `app.css` for hex and `rgb(` returns nothing. Met.
- Phone layout (`max-width:639px`): hidden thead, day cards, 44px Swap/Clear, sticky 48px Save bar. These are present in CSS. The 375px no-overflow test passes. Not verified visually.
- Desktop and phone look against `plan-review.png` and `plan-review-phone.png`, light and dark: not checked. Build did not take screenshots, and I could not capture them under the allowed commands. These criteria are listed as unchecked, not passed. This is a QA process limit, not a defect I found.
- AT-001 to AT-017 pass unchanged and AT-018 stays pending. The diff touches no acceptance files. No `.github/workflows` changes. Met.

## Correctness Pass Findings

1. `plan_grid.html:12`, callout counts all suggestions. Confirmed as written, but it matches the plan ("counts all `plan.suggestions`"), so I treat it as a non-blocking wording issue and not a defect. With none pending it still reads "3 web suggestions Review". The Review link still leads to the section, which shows the approved and denied state. See Issues item 1.
2. `test_plan_layout.py:12`, the long name is not forced into the plan. Confirmed. With 2 recipes over 3 days both are probably used, but the test does not assert it. Non-blocking. See Issues item 2.
3. `plan_grid.html:112`, DOM order differs from visual order. Confirmed and deliberate: the plan decided to keep the actions last in the DOM. Tab order follows the grid. Non-blocking. See Issues item 3.
4. `app.css:533`, `content: "Leftovers" / ""`. Confirmed as a risk in browsers without alt-text syntax support, where the declaration is dropped and the visible tag is lost. The hidden span still carries the text, so there is no loss of information. Non-blocking, a planned decision. See Issues item 4.
5. `plan_grid.html:43`, lowercase meal key and `strftime` locale. Confirmed as a nit. The lowercase key matches the plan example `from Tue dinner`. The process locale is fixed by the container. Non-blocking.

## Issues

1. Low, non-blocking. The summary callout counts suggestions in every status, so "N web suggestions" can show with nothing left to review. It does not break a criterion, and T030 owns the wording.
2. Low, non-blocking. The 375px overflow test does not force the long recipe name into the plan, so `overflow-wrap:anywhere` may be uncovered. Fix it by using a single recipe, or by asserting the name is in the grid.
3. Low, non-blocking. The Regenerate and Save forms are last in the DOM but top-right on desktop, so reading order differs from visual order. This is a plan decision, with the 375px sticky bar as the reason.
4. Low, non-blocking. The Leftovers tag depends on CSS alt-text `content` syntax. Old browsers drop the visible tag. The hidden span keeps the text for assistive technology.
5. Low, non-blocking. No bottom padding for the sticky Save bar on phones, and table roles under `display:grid` are unchecked. The bar is last in the grid, so it does not permanently cover content. It was a plan mitigation that was not done. Build disclosed it.

## Test Coverage Review

- `leftover_from` and the source line: `test_leftover_slot_says_where_it_comes_from` fails without the change.
- Test ids and partial shape: `test_page_and_swapped_partial_keep_the_same_test_ids`.
- Existing acceptance and integration tests still cover chips, summary, AT-005 text and the browser flows.
- No horizontal scroll at 375px: covered by the new browser test, with the weakness in Issues item 2.
- Not covered or not run: visual comparison with the mockups in light and dark, the contract tests (`MEALIE_TEST_URL` unset), and screen reader behaviour of table roles. The criteria that depend on these are unverified.

## Follow-ups

Candidate follow-up task, for T031 or the milestone review: take Playwright screenshots at 1120px and 375px in light and dark and compare them with the mockups. Add bottom padding for the sticky Save bar. Force the long name into the overflow test. Count only pending suggestions in the callout when T030 lands. Check the table roles under `display:grid`.
