# QA Review — T089: Show levels on suggestion cards, place by points and keep them on import

Task: T089
Run: RUN-2026-12-29-T089-QA
Date: 2026-12-29
Base: 52e89adbc3d428cf685832e1f2aefc66026ad290 (head 7b6a21e)

## Verdict

Pass With Minor Issues

All criteria are met. Two non-blocking issues: one integration test does not prove what the plan wanted from it (Medium), and a rare re-approval can lose stored AI levels (Low).

## Acceptance Criteria Review

Criteria are numbered as in the plan, which covers the task's five. `factory/validate all` was run for this review: PASS 3/3 (2277 passed, 53 skipped, 12 deselected).

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | AT-081 on: seven skip lines removed, nothing else changed, all pass | Met | The diff of `tests/acceptance/test_f80_web_preferences.py` is seven deleted marker lines. The suite passed. |
| 2 | One chip per ticked preference with a known level, inside the card, T084 text and `(est.)`; otherwise no chip and no empty list | Met | `_suggestion_views` calls the shared `level_chips` on `recorded_levels(row.levels)`; `plan_grid.html:92` puts the list behind `{% if item.chips %}`. `test_f80_suggestion_cards_show_the_level_chips`, `test_f80_no_preference_drops_nothing_and_shows_no_chips`. |
| 3 | A swap needs (points, reuse) strictly greater than now; equal pairs go to the earlier slot | Met | `domain/suggestions.py` `place` compares tuples with `>` for both the best slot and the current plan. `test_place_gives_an_equal_pair_to_the_earlier_slot`; the AT-081 swap test, both parameters. |
| 4 | Unit cases for `place`; filling ignores points | Met | Four new `test_place_...` cases cover more points, equal points with more reuse, fewer points, and equal pairs. `test_place_fills_an_empty_slot_whatever_the_points` covers filling. The earlier cases pass unedited with no points. |
| 5 | After approval or auto-import, the AI levels are stored and the slot shows them with no further classifier request | Met | `_keep_levels` runs in `_import_and_apply`, the one path for both, before the commit and with the cached detail's `date_updated`. `test_an_import_keeps_the_suggestions_ai_levels` checks the row and request count for both paths. `test_f80_an_imported_recipe_keeps_its_levels` checks the slot after approval. The slot after auto-import is not asserted on a page; it is read from the same row by the same code. |
| 6 | A card with chips has no sideways scroll at 375 px | Met | `test_suggestion_card_chips_fit_a_phone`: three chips visible with a long unbroken title and URL, then `assert_no_overflow`. |
| 7 | `factory/validate all` passes | Met | Run above. |

Not run: the Mealie contract tests (`MEALIE_TEST_URL` not set) and the smoke tests. No criterion depends on them, and the task changes no Mealie or LLM call.

The task names no mockup, so no screen comparison applies. `.github/` is unchanged. There is no migration, new CSS or new copy, as planned. Nothing depends on T087.

## Correctness Pass Findings

| Finding | Resolution |
|---|---|
| `services/suggestion.py:342`: approving again after a failed read-back can overwrite newer, fuller AI levels | Confirmed by reading; not reproduced by a run. Non-blocking (issue 2). `upsert_levels` replaces the whole row, and `_pending` then sees a current row, so the recipe is not classified again until it changes in Mealie. Two limits on the scenario: regenerating the card's own plan deletes the card, so the classification must come from Make plan or from another plan; and if Mealie parses the ingredients on the second approval, `date_updated` changes and the old row is stale anyway. The write itself follows ADR-029 and criterion 5, so the resolution is in the decision log. |

## Issues

| # | Severity | Blocking | Issue | Why it does not block |
|---|---|---|---|---|
| 1 | Medium | No | `test_a_library_recipes_ai_level_counts_when_placing` does not prove that AI levels are merged into the library's points. The library recipe is AI "low" (2 points) and the suggestion is "medium" (1). Without the merge the recipe would score as unknown (1), which ties with the suggestion, and one cooked slot has no reuse, so the result is still `none`. The plan specified this scenario. | The code is correct: `_library_points` uses `with_ai_levels`. Only the regression guard is missing. |
| 2 | Low | No | The re-approval case above can replace a fuller `recipe_ai_levels` row with the card's levels. | It needs a failed read-back, a classification before the second approval, and an unchanged `date_updated`. The effect is a missing or older estimate; nothing in Mealie is affected. |

### Follow-ups

One candidate task, "Tighten imported and library AI levels":

- Make the library recipe in the issue 1 test AI "high" and expect a swap for the medium suggestion. That gives `none` if the merge is removed.
- In `_keep_levels`, keep an existing row whose `source_updated` equals the detail's `date_updated`, with a test for approval after a failed read-back.

## Test Coverage Review

- Criteria 1 to 5 have tests that would fail without the change, apart from the merged-levels part of criterion 3 (issue 1).
- Criterion 6: the browser test requires the chips to be visible, so it fails without them.
- Storing no row is covered for no levels, Mealie-only levels and a failed read-back. A successful approval after a failed read-back is not tested for levels.
- `recorded_levels` and `ai_only` have unit tests, including the round trip and the empty record.
- `test_plan_insights.py` changed one assertion, because cards now show chips too. It still requires exactly two slot chips and now also checks the card's chip. It is an integration test, and the change is in the decision log.
- No new stand-in or subclass of an internal interface; the shared fakes are used.
