# T029 QA Review

Run: RUN-2026-12-01-T029-QA. Base 1fd9db6, HEAD 54942c8.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test pass (1061 passed, 34 skipped, 3 deselected). No blocking defect found in code or tests. The visual pass (plan slice 5) was not done by Build, and QA cannot run a browser under its command restrictions. Criteria that depend on it are listed as unverified, not passed.

## Acceptance Criteria Review

1. `GET /` form structure (heading, lede, three-field row, meal tiles, leftover tiles with hint, "Make plan", aside with four lines and settings link): Met in markup (`plan_new.html`, `plan_form.html`, `app.css` `.option:has(input:checked)` with `--basil`, disabled tile `--surface-sunk`/`--ink-muted`). `disabled` on next-day-lunch is kept and tested. The rendered look versus `new-plan.png` is UNVERIFIED (no screenshot).
2. Focus after `hx-get` swap: all control ids and `hx-*` attributes unchanged, so htmx's id-based focus restore applies. Actual focus behaviour UNVERIFIED.
3. Validation errors: `error-*` test ids kept, `aria-invalid` and `aria-describedby` added, `[aria-invalid="true"]` gives a `--danger` border, `plan-status` kept as `role="status"`. Met in markup. Visual UNVERIFIED.
4. Settings `.sec` blocks: five sections with 280px column, panel, stacking below 640px, status states, masked key, provider cards with Active pill and outline, allow/deny pills, denied URLs. Met in markup and CSS. Visual match to `settings.png` UNVERIFIED.
5. Every settings state looked at: NOT DONE. Build recorded this. Not counted as passed.
6. No horizontal scroll at 375px, 44px targets, dark mode with tokens only: token use verified by reading (no hex, rgb or `prefers-color-scheme` added; the T026 guard test passes). 44px reasoned from CSS (`.option` min-height 44px, T026 phone rule, `.rule button` and `.provider-head button` at phone width). Horizontal scroll and dark-mode contrast of disabled tiles UNVERIFIED.
7. Field names, messages, routes, test ids, ids, labels and hx attributes unchanged: Met. The template diff shows only wrappers, classes, static copy and reordering. `routes/settings.py` adds only `status_state`; messages and status codes are unchanged.
8. AT-001, AT-002, AT-007, AT-009, AT-014 unchanged and passing; `factory/validate all` passes: Met (reproduced). The one existing-test edit (`test_denied_urls_routes.py`, exact tag to id prefix) is a necessary relaxation caused by the new section class and weakens no acceptance test.

## Correctness Pass Findings

- a. "14 days" hard-coded in the aside: Not a defect. Spec question. The plan Decisions and the mockup call this fixed copy. Non-blocking Medium, since the copy is wrong whenever the setting differs from 14.
- b. `.provider form` margin overriding `.provider-head form`: Confirmed. Equal specificity (0,1,1), later rule wins, so the Active form is about 6px off-line next to Remove. Cosmetic. Non-blocking Low.
- c. `data-status` set whenever text is non-empty: Confirmed in part. Planning, sites, denied-URLs and the providers general status are set only on success paths, so "success" is correct. The initial key-unreadable message gets no state. Non-blocking Low.
- d. `DENIED_URLS_NONE` shown as success: Confirmed, cosmetic and harmless. Non-blocking Low.
- e. Hard-coded px in `app.css`: Mostly rejected. The plan's last Decision allows structural literals the tokens lack. Remaining ones (10px, 6px, 14px, `2px 8px`) are the same kind. Non-blocking Low.
- f. No test for per-provider `data-status`: Confirmed. Non-blocking Medium.

## Issues

Blocking: none.

Non-blocking:

1. Medium: the aside's "14 days" can disagree with the saved no-repeat setting. Fixed copy by plan decision; spec question, not a Build fault.
2. Medium: no test for the provider `data-status` (`provider-<name>-status`).
3. Medium: the visual pass was not done (criterion 5 and parts of 1 to 4 and 6). Not blocking because nothing in the code shows a break and the check is manual, but someone must do it before the look is trusted.
4. Low: Active form misaligned inside `.provider-head` (finding b). Fix: scope the rule to `.provider > form`.
5. Low: the key-unreadable initial message has no status state, and the "none cleared" denied-URLs message renders as success.
6. Low: remaining px literals in `app.css` are not tokens.
7. Low: the new-plan mockup's 44px inputs and the "10 slots" hint are intentionally not adopted (plan Decisions). Not drift.

## Test Coverage Review

- Plan form ids, names, test ids and hx attributes: `test_plan_form_keeps_ids_names_and_test_ids`. Good.
- Static panel outside the partial: `test_static_panel_is_on_the_page_but_not_in_the_swapped_partial`. Good.
- Next-day-lunch disabled through the swapped partial: covered, plus the F03 acceptance test.
- `aria-invalid`: covered for days.
- Settings ids, test ids and hx targets: covered. Partial root `<section id=... class="sec"`: covered for four of five (providers partial not checked).
- Status state: covered for Mealie success and error and planning success. Provider, sites and denied-URLs states not covered.
- Pill text, `data-rule`, empty password inputs and masked key: covered.
- Layout, 375px, 44px, dark mode and focus restore have no automated test and were not checked manually.

## Follow-ups

Candidate task "T029 polish": do the visual pass at 1280px and 375px, light and dark, over the settings states in criterion 5, with a keyboard focus check after the `hx-get` swap. Scope `.provider form` to `.provider > form`. Add a test for the provider `data-status`. Consider showing the stored `no_repeat_days` in the "14 days" copy if the PRD owner wants it.
