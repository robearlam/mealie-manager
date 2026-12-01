# T031 QA Review

Run: RUN-2026-12-01-T031-QA. Base: ffc1dac. Round 1.

## Verdict

Pass With Minor Issues

The four browser tests meet every task-file criterion, and `factory/validate all` passes. The plan's final visual comparison against the mockups was not done. That is a non-blocking gap, and QA could not do the comparison either (see Issues 1).

## Acceptance Criteria Review

Task file criteria:

- New browser test passes headless under `factory/validate test` in under 30 s: MET. I reran `factory/validate all`: lint, typecheck and test all pass (1110 passed, 17 skipped, 3 deselected). The browser file took 2.9 s per the build record.
- No `time.sleep`, no `networkidle`, `data-testid` selectors only: MET. I read the file and found none of them. The only non-testid selectors are `#mealie-base-url` and `#mealie-api-key`. `#plan-start` and `#plan-days` are passed to the shared `commit_plan_field` helper. The plan allows all four ids. The slot selectors are `[data-testid^=...]`.
- AT-001 to AT-018 pass, `validate all` passes: MET. The diff touches only the new test file and `build.md`, so no earlier test was changed.

Plan criteria:

- File structure and shared helpers: MET. The file is marked `browser` and uses `live_server`, `setup_and_login`, `commit_plan_field` and `tid`.
- Focus: MET. `_tab_to` is a bounded loop of at most 15 Tab presses that checks `document.activeElement`. It asserts `solid` and `2px` on `nav-logout` and `nav-plan`.
- Phone: MET. At 375px it checks `scrollWidth <= clientWidth`, the same left edge within 1px, and the second slot at or below the first.
- Dark: MET. It asserts that the body background in dark differs from the one in light.
- Origins: MET. The listener is registered before navigation. It covers the setup, login, settings and plan pages, ignores `data:` and `blob:`, and asserts at least one `.woff2` request.
- No sleeps, under 30 s: MET.
- Final visual look at five mockups at 1280px and 375px, light and dark: NOT MET and NOT VERIFIED. Build skipped it, saying so honestly. I may only run `factory/validate` and read-only git, so I can't screenshot the app. Nothing records that the mockups match. The task file's Notes have no entry either.
- AT-001 to AT-018 and `validate all` pass: MET.

## Correctness Pass Findings

- Origins test (:100), `document.fonts.ready` may resolve before the woff2 requests fire: Rejected as a defect, kept as a nit. The listener is attached before the first navigation. The test also loads setup, login, settings and plan pages, and `goto` waits for load, which comes after the font fetches triggered by first layout. Many opportunities for a woff2 request occur, so the `any(.woff2)` assertion is not realistically intermittent. A very late external request after the check is theoretically possible, but not in normal use.
- Dark-mode test (:82), asserts only light != dark and reads right after `emulate_media`: Confirmed as a weak assertion, non-blocking. `app.css` and `tokens.css` contain no `transition`, so the read cannot catch a mid-transition colour. The plan's decision is to compare the body background only.
- Focus test (:49), clicks body, blurs, then Tab, with an immediate read: Rejected as a defect. There are no transitions, so the immediate read is safe. Dependence on nav order is bounded by the 15-press loop, which fails loudly. The click and blur reset focus so each target starts from the same position, which is intended.
- Phone-layout test (:67), compares only the first slot of day 1 and day 2: Confirmed as a narrow check, non-blocking. It matches the plan's stated geometry check. The `<=` scroll check is correct.
- Dark test builds a whole plan (:82): Confirmed as redundant, non-blocking. The plan specifies the plan page, and the cost is about 1 s.

## Issues

1. **Medium, non-blocking.** The plan's final visual pass (mockups against the app at 1280px and 375px, light and dark) was not done, and the task Notes are empty.
   - This is not blocking because the task file's acceptance criteria don't include it, and it is not a defect in the shipped behaviour.
   - It is in the task's Scope, so it is listed as an open follow-up. Nothing here shows the mockups match, and the build record says the same.
2. **Low, non-blocking.** The dark-mode test checks only that the two colours differ. It would still pass if dark mode were broken to a wrong colour. Asserting that the dark value equals the token value would be stronger.
3. **Low, non-blocking.** The phone test checks only one pair of slots. This is enough for the plan's criterion.
4. **Low, non-blocking.** The dark test builds a full plan to read the body background. It could use a lighter page.

Spec question (non-blocking): the task Scope asks for the visual comparison, but its acceptance criteria don't. I recorded this in `factory/decisions.md`.

## Test Coverage Review

- Focus outline: the test fails if the outline is removed or its width changes, because it reads the computed style of the Tab-focused element.
- Phone stacking and scroll: the test fails if cards sit side by side or the page overflows.
- Dark: the test fails if the dark tokens are removed.
- Origins: the test fails on any external request. The woff2 assertion guards against the vacuous pass where fonts never load.
- Reproduced `factory/validate all`: PASS.
- Not run by me: a screenshot comparison against `factory/design/screens/*.png`. The plan's visual criterion depends on it, and it stays unverified.
- No `.github/workflows/` changes. No earlier acceptance test was touched.

## Follow-ups

Candidate follow-up task: "T031b visual pass and test hardening".

1. Screenshot the five screens at 1280px and 375px, light and dark, and compare them with the mockups. Fix small differences, using tokens only. List larger ones in the task Notes.
2. Assert dark-mode token values rather than inequality.
3. Check more than one slot pair in the phone test.
