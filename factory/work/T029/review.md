# T029 QA Review

Run: RUN-2026-12-01-T029-QA. Base 1fd9db6, HEAD 54942c8.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test pass (1061 passed, 34 skipped, 3 deselected). No blocking defect found in code or tests. The visual pass (plan slice 5) was not done by Build, and QA cannot run a browser under its command restrictions. Criteria that depend on it are listed as unverified, not passed.

## Acceptance Criteria Review

1. `GET /` form structure (heading, lede, three-field row, meal tiles, leftover tiles with hint, "Make plan", aside with four lines and settings link): Met in markup (`plan_new.html`, `plan_form.html`, `app.css` `.option:has(input:checked)` with `--basil`, disabled tile `--surface-sunk`/`--ink-muted`). `disabled` on next-day-lunch is kept and tested. The rendered look versus `new-plan.png` is UNVERIFIED (no screenshot).
2. Focus after `hx-get` swap: all control ids unchanged and `hx-*` attributes unchanged, so htmx's id-based focus restore applies. Actual focus behaviour UNVERIFIED.
3. Validation errors: `error-*` test ids kept, `aria-invalid` and `aria-describedby` added, `[aria-invalid="true"]` gives a `--danger` border, `plan-status` kept as `role="status"`. Met in markup. Not exercised for `error-meals` or `error-leftovers` borders (those are fieldsets and have no control border; acceptable). Visual UNVERIFIED.
4. Settings `.sec` blocks: five sections present with 280px column, panel, stacking below 640px, status states, masked key, provider cards with Active pill and outline, allow/deny pills, denied URLs. Met in markup and CSS. Visual match to `settings.png` UNVERIFIED.
5. Every settings state looked at: NOT DONE. Build recorded this. Not counted as passed.
6. No horizontal scroll at 375px, 44px targets, dark mode with tokens only: dark mode and token use verified by reading (no hex, rgb or `prefers-color-scheme` in the diff; the T026 guard test passes). 44px: `.option` has `min-height: 44px`, T026 phone rule covers `button, .btn` and inputs, and the phone rule adds `.rule button` and `.provider-head button`. Reasoned from CSS only. Horizontal scroll at 375px: reasoned (flex-wrap, `min-width: 0`, `minmax(0, 1fr)` grids) but UNVERIFIED. Dark-mode contrast of disabled tiles UNVERIFIED.
7. Field names, messages, routes, test ids, ids, labels and hx attributes unchanged: Met. The template diff shows only wrappers, classes, static copy and reordering. The one reordering worth noting is in `site_settings.html`, where the list now comes before the add form; ids and attributes are the same. `routes/settings.py` adds only `status_state`; messages and status codes are unchanged.
8. AT-001, AT-002, AT-007, AT-009, AT-014 unchanged and passing; `factory/validate all` passes: Met (reproduced). The one existing-test edit (`test_denied_urls_routes.py`, exact tag to id prefix) is a necessary assertion relaxation caused by the new class on the section. It does not weaken any acceptance test.

## Correctness Pass Findings

- a. "14 days" hard-coded in the aside: Not a defect. Spec question. The plan (Decisions, "How plans are made" copy) and the task call this fixed copy, and the mockup shows 14 literally. Logged in `factory/decisions.md`. Recorded as non-blocking Medium under Issues, since the copy is wrong whenever the setting differs from 14.
- b. `.provider form` margin overriding `.provider-head form`: Confirmed. Both selectors have specificity (0,1,1) and `.provider form` comes later, so the Active form (not the last child of `.provider-head`) gets `margin-bottom: var(--space-3)` and sits about 6px off the centre line next to the Remove form. Cosmetic. Non-blocking Low.
- c. `data-status` set whenever the text is non-empty: Confirmed in part. Planning, sites, denied-URLs and the providers general status are set only on success paths, so "success" is correct there. The initial key-unreadable message gets no state and shows the default info look. Non-blocking Low, given the status text itself still shows.
- d. `DENIED_URLS_NONE` shown with the success state: Confirmed as a minor cosmetic point. The message is a neutral result and a success look is harmless. Non-blocking Low.
- e. Hard-coded px in `app.css`: Mostly rejected. The plan's last Decision allows structural literals the tokens lack (28px, 20px, 48px, 18px, 11px). The remaining ones (10px gap, 6px margin, 14px, 12px, `2px 8px`) are the same kind. The AGENTS.md rule is about colours, sizes and radii from tokens; there is no spacing token for these values. Non-blocking Low, listed under follow-ups.
- f. No test for per-provider `data-status`: Confirmed. `test_status_state_attribute_follows_the_result` covers Mealie and planning only, and provider save/test sets `status_state` untested. Non-blocking Medium.

## Issues

Blocking: none.

Non-blocking:

1. Medium: the aside's "14 days" can disagree with the saved no-repeat setting (0 to 365). It is fixed copy by plan decision and mockup, so this is a spec question and not a Build fault. It does not break an acceptance criterion. Reconsider showing the stored value in a later task.
2. Medium: no test for the provider `data-status` attribute (`provider-<name>-status`), so a regression there would pass unnoticed. It is not a normal-use breakage today.
3. Medium: the visual pass was not done (criteria 5 and parts of 1 to 4 and 6). Not blocking, because nothing read from the code shows a break, and the criterion is a manual check that neither Build nor QA could run. Someone must still do it before the look is trusted.
4. Low: Active form misaligned inside `.provider-head` (finding b). Fix: scope the rule to `.provider > form`.
5. Low: the key-unreadable initial provider and Mealie message has no status state, and the "none cleared" denied-URLs message renders as success.
6. Low: remaining px literals in `app.css` (10px, 6px, 14px, 12px, `2px 8px`) are not tokens.
7. Low: the new-plan mockup's 44px inputs and the "10 slots" hint are intentionally not adopted (plan Decisions). Not drift.

## Test Coverage Review

- Plan form ids, names, test ids and hx attributes: `test_plan_form_keeps_ids_names_and_test_ids` fails if any is renamed. Good.
- Static panel outside the partial: `test_static_panel_is_on_the_page_but_not_in_the_swapped_partial`. Good.
- Next-day-lunch disabled state through the swapped partial: covered, plus the existing F03 acceptance test.
- `aria-invalid`: covered for days (and absent for people).
- Settings ids, test ids and hx targets: covered. Section partials returned alone start with `<section id=... class="sec"`: covered for four of five (the providers partial is not checked).
- Status state: covered for Mealie success and error and planning success. Provider status state and the sites and denied-URLs states are not covered.
- Pill text and `data-rule`: covered. Password inputs empty and key masked: covered.
- Layout, 375px, 44px, dark mode and focus restore have no automated test (the testing standard keeps the browser tests to critical flows) and were not checked manually.

## Follow-ups

Candidate task: "T029 polish". Do the visual pass at 1280px and 375px, light and dark, over the settings states in criterion 5, with a keyboard focus check after the `hx-get` swap. Scope `.provider form` to `.provider > form` so the head forms stay aligned. Add a test for the provider `data-status`. Consider giving the "14 days" figure the stored `no_repeat_days` value if the PRD owner wants that.
