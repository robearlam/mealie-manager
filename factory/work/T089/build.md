# Build Record — T089: Show levels on suggestion cards, place by points and keep them on import

Task: T089
Run: RUN-2026-12-29-T089-BUILD
Date: 2026-12-29
Commit: 7b6a21e

## Summary

- Suggestion cards show one level chip per ticked preference with a known level, using the T084
  markup and text. Cards of every status show them.
- `place` swaps only when (preference points over cooked slots, reuse) is strictly greater than the
  plan's now. Filling an empty slot is unchanged, and with no points the choice is as before.
- `SuggestionService` builds the library's points (Mealie levels merged with AI levels) when the
  plan has preferences.
- An approval or allow-listed auto-import writes the suggestion's AI levels to `recipe_ai_levels`
  with the cached recipe's `date_updated`, in the same transaction as the cache write.
- No migration, CSS, copy or dependency change.

Decisions recorded with `factory-state decision add`:

- The T084 approve test in `test_plan_insights.py` counted chips anywhere on the page. It now counts
  slot chips only and asserts the card's chip separately.
- AT-081 is set `enabled = true` in `acceptance.toml`. The plan's slice 6 leaves that to the
  factory, but the Build stage rules require it.

Assumptions and follow-ups:

- As the plan's Risks note, levels written at import last only until the next classification, and a
  level that came from the preview's figures is not written.
- No standards additions. The task names no mockup, so no screenshot test was added.

## Files Changed

- `src/mealie_manager/domain/levels.py`: `recorded_levels`, `ai_only`
- `src/mealie_manager/domain/suggestions.py`: `SuggestionFit.points`, `place(points=...)`
- `src/mealie_manager/services/suggestion.py`: library points, suggestion points, AI levels on import
- `src/mealie_manager/services/planning.py`: `SuggestionView.chips`
- `src/mealie_manager/web/templates/partials/plan_grid.html`: chips on the card
- `tests/unit/test_levels.py`, `tests/unit/test_suggestions.py`: new cases
- `tests/integration/test_suggestion_service.py`: placement by merged levels; levels on approval
  and auto-import; no row without AI levels or after a failed read-back
- `tests/integration/test_plan_insights.py`: one assertion narrowed to slot chips, card chip added
- `tests/browser/test_plan_layout.py`: card chips fit at 375 px
- `tests/acceptance/test_f80_web_preferences.py`: seven skip markers removed, nothing else
- `factory/backlog/acceptance.toml`: AT-081 enabled

## Validation Evidence

1. `factory/validate all`: FAIL. Lint and typecheck passed. Test: 2 failed, 2275 passed,
   53 skipped, 12 deselected. Both failures were the two parameters of
   `test_approving_a_suggestion_adds_its_chip_and_counts_it`, which counted the new card chip as a
   third slot chip.
2. Focused run, `uv run --locked pytest tests/integration tests/acceptance tests/unit -q`, after the
   fix: 2241 passed, 31 skipped.
3. `factory/validate all`: PASS (3/3).
   - lint (ruff check and format check): passed, 294 files already formatted
   - typecheck (mypy): passed, 288 source files
   - test (pytest): 2277 passed, 53 skipped, 12 deselected

The skips are pending F81 and F82 acceptance tests and contract tests without `MEALIE_TEST_URL`.

## Acceptance Tests Enabled

- AT-081, `tests/acceptance/test_f80_web_preferences.py`: seven tests (one parametrised), all
  passing in the run above.
