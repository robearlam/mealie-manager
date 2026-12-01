# T030 QA Review

Run: RUN-2026-12-01-T030-QA. Base: 19601baa. Reviewed: `git diff 19601baa..HEAD`, plan, build record, PRD 002 F5, ADR-007, design standard.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint pass, typecheck pass (165 files), 1106 passed, 17 skipped, 3 deselected. No blocking issue found. The visual criterion could not be checked in this session (see below), and that gap is a reason to read this as a conditional pass.

## Acceptance Criteria Review

1. `suggestion-saving` exact text, produced only by `format_saving(suggestion_saving(...))`: met. `PlanService._suggestion_views` calls both domain functions and the template prints `saving_text` unchanged. AT-018 tests 1, 2 and 4 and the integration test with U+2212 assert the exact strings.
2. Placement none shows `no change to the shopping list`; staples never count: met. `suggestion_saving` returns 0 for NONE, and the staples AT passes (+1, not +2).
3. Figure computed against the current plan on every render: met by construction, since the figure is computed in `PlanService.get`, which every `#plan-grid` path uses. No test makes an approval change a remaining card's figure (Build said it could not build such a case). `test_approve_partial_still_carries_the_saving_of_remaining_cards` only shows the line is still present and the value stays "no change". The behaviour holds by construction but is not demonstrated by a test. Non-blocking.
4. Approved, auto-imported and denied cards: met. State text is unchanged, with no saving and no forms. `test_reviewed_cards_show_state_and_no_saving_or_forms` covers approved and denied. Auto-imported is not covered, but it uses the same template branch.
5. Layout per `web-suggestions.png`: structure matches the template and CSS (site in mono, title link, placement line, ingredients, data line, actions at the bottom with `margin-top: auto`, auto-fill grid with a 320px minimum, one column below 640px, "extra option" tag). Not compared visually (see criterion 8).
6. Ingredients in a single `suggestion-ingredients` element, chips for plan-used names, pills for the rest: met. `test_chips_for_names_the_plan_uses_and_pills_for_the_rest` covers it, including a staple as a pill.
7. Existing ids and `hx-*` attributes unchanged: met. `test_card_keeps_its_contract_attributes` checks them. The one changed old assertion, `chicken, rice` to `chicken rice`, is a deliberate, recorded plan decision in an integration test. It is not an acceptance test and no assertion was weakened.
8. Visual pass at 1280px and 375px, light and dark, in every state: NOT VERIFIED. Build did not do it. I could not run Playwright screenshots in this session either, because my allowed commands are `factory/validate` and read-only git. Nothing here shows no horizontal scroll at 375px, 44px phone buttons, or mockup fidelity. By code reading: `.card-actions .btn` has `min-height: 44px` under the phone media query, `overflow-wrap: anywhere` and `min-width: 0` are set on the card, there are no fixed colours in the new CSS, and the T026 guard test passes. Carry the visual check to T031 (restyle browser checks) or a human look.
9. AT-018 enabled by deleting the skip lines only, plus passing: see the fixture-edit finding below. All four pass. `acceptance.toml` AT-018 is flipped to enabled. AT-010 to AT-013, the browser flow and `validate all` pass.

CI workflows: not touched.

Contract check on the earlier acceptance file touched (`test_f17`): only the skip markers, an unused import and the `_suggest` ingredients of the extra-option test changed. No assertion changed.

## Correctness Pass Findings

1. [important] `planning.py:308`, target slot missing from `targets`: rejected as a defect, kept as a non-blocking note. `target_slot_id` is `ON DELETE SET NULL`, but the only code that recreates slot rows (`regenerate`) first deletes all suggestions for the plan (planning.py:190-192). Swap and clear edit slot rows in place, so the target stays resolvable. The scenario is not reachable in normal use. If it did occur, `suggestion_saving` returns 0 for a null target, which is the domain function's defined behaviour.
2. [important] F17 fixture edit: confirmed as a real change, accepted as deliberate and not a weakening. The original data (`beef carrot onion` against a `chicken rice` plan) shares nothing with the plan. Binding ADR-007 step 6 drops such a suggestion before placement, so the test's premise could not occur in the product. Adding `chicken` keeps the example's intent: the suggestion needs 4 ingredients against the 2 it could replace, so placement is none and the saving reads "no change". All assertions are untouched. The PRD example text only specifies the display string, so the fixture edit does not contradict it. The orchestrator's decision entry in `factory/decisions.md` already records this. Spec question, non-blocking (Low).
3. [nit] No commas between ingredient pills: confirmed as intended (plan decision). Not a defect.
4. [nit] "Approve and import": the mockup (`web-suggestions.html` lines 48, 56, 64) uses "Approve and import". The label matches the mockup, and the browser test matches by substring. Rejected as an issue.
5. [nit] `strftime('%a %d %b')` is locale-dependent: confirmed in principle. In a container with the default C locale it is English, and the app uses no `setlocale`. Low, non-blocking.
6. [nit] Saving is computed for non-pending rows, and the union is recomputed per row in `suggestion_saving`: confirmed. It is wasted work on small data and the template hides it. Low, non-blocking.

## Issues

All non-blocking.

- Low: criterion 8, the visual pass, is unverified by Build and QA. Reason it does not block: no defect was found, the CSS follows the plan, and T031 owns restyle browser checks.
- Low: no test shows an approval changing a remaining card's figure (criterion 3). Reason: the computation is a single render path, so a regression there would fail the AT-018 tests.
- Low: the F17 extra-option fixture edit (finding 2). Reason: deliberate, recorded and consistent with ADR-007.
- Low: `suggestion-placement` is not in the design standard's `data-testid` vocabulary. Reason: additive, documentation only. I cannot edit `.claude/skills/` with my tools, so the orchestrator or a human should add it.
- Low: the `strftime` locale dependence, and the saving being computed for non-pending rows (findings 5 and 6).
- Low: the placement line for a fill or swap with an unresolvable target falls back to "Shares ingredients · no slot to improve" (finding 1, unreachable today).
- Housekeeping: I created a stray file, `factory/decisions.md.new` (it contains only `x`), and had no tool to delete it. Delete it before merging. I could not append to `factory/decisions.md` (no edit tool), and none was needed: the only spec question is already recorded there.

## Test Coverage Review

- Each saving string has a test that would fail without the change (AT-018, four tests, plus the integration swap and none cases).
- Chips and pills, placement lines (fill, swap, none), servings present or absent, state cards without saving or forms, and unchanged contract attributes are covered by 8 new integration tests.
- Gaps: no test of a figure changing after an approval, no test of an auto-imported card, and no test of the 44px or 375px layout.
- The chip and pill test finds them by `class` on spans, which the testing standard discourages. It is acceptable here because the plan flagged it and there is no testid for chips versus pills.

## Follow-ups

Candidate task: add a chip/pill marker such as `data-shared`, add `suggestion-placement` to the design standard, cover an auto-imported card, and add a test where an approval changes a remaining card's figure. Run the visual pass at 1280px and 375px in light and dark mode, together with T031. Optionally skip the saving computation for non-pending rows.
