# T059 Build — Card highlighting by canonical name

Task: T059
Run: RUN-2026-12-03-T059-BUILD
Date: 2026-12-03
Commit: 8caaacc

## Summary

Suggestion cards now highlight every ingredient the plan already uses, compared by canonical name
through the shared resolver. A new pure function, `shared_ingredients` in `domain/suggestions.py`,
returns the card's raw keys whose resolved name is in the plan; staples are never included.
`_suggestion_views` uses it, and shared spans carry `data-shared="true"` (others have no such
attribute). Savings, placement, card text and CSS are unchanged.

## Files Changed

- `src/mealie_manager/domain/suggestions.py` — `shared_ingredients`
- `src/mealie_manager/services/planning.py` — use it for `shared_keys`
- `src/mealie_manager/web/templates/partials/plan_grid.html` — `data-shared="true"`
- `tests/unit/test_suggestions.py` — five unit tests
- `tests/integration/test_suggestion_saving_routes.py` — staple with a matching label is not
  highlighted
- `tests/browser/test_suggestions.py` — card screenshots at 1280 and 390 px, a check that a shared
  chip is visible, and one unused ingredient (`lime`) so an outlined pill appears
- `tests/acceptance/test_f49_card_highlighting.py` — skip markers and the unused import removed
- `factory/backlog/acceptance.toml` — AT-050 enabled

## Validation Evidence

- `factory/validate all` (first run, before the screenshot change): PASS 3/3 — lint, typecheck,
  test (1653 passed, 49 skipped, 12 deselected).
- `uv run --locked pytest tests/browser/test_suggestions.py`: 1 passed (run twice).
- `factory/validate all` (after the screenshot change): FAIL 2/3 — one E501 line in the browser
  test; typecheck and test passed. Fixed.
- `factory/validate all` (final): PASS 3/3 — lint (234 files formatted), typecheck (229 source
  files), test (1653 passed, 49 skipped, 12 deselected). Contract tests in the skip list did not
  run (`MEALIE_TEST_URL` is not set).
- `factory/validate screens`: did not run — "not configured in factory.toml [validate]".

Screen check: `test-results/suggestion-cards-1280.png` and `suggestion-cards-390.png` were compared
by eye with `factory/design/screens/web-suggestions.png`. Shared ingredients show as saffron chips
with a dot and the others as outlined pills, at both widths. The captured cards fit their pills on
one line, so wrapping onto a second line was not seen in these screenshots; the CSS that controls it
is unchanged. Other differences from the mockup (separate page, header and notice text) predate this
task, as the plan notes.

## Acceptance Tests Enabled

- AT-050 (`tests/acceptance/test_f49_card_highlighting.py`): enabled, passes.
- AT-018 (`tests/acceptance/test_f17_suggestion_saving.py`): unchanged, passes in the full run.

## Standards Additions

- `data-shared="true"` on a highlighted (shared) ingredient span inside `suggestion-ingredients`;
  spans that are not shared omit the attribute. Not added to the design standard (read-only for
  this task); for a later standards update.

## Assumptions and Follow-ups

- The plan says no new browser test, while the task names a mockup. No test was added; screenshots
  were added to the existing suggestions browser test, saved under `test-results/` as other browser
  tests do, not `factory/screens/`.
- `factory/validate screens` is not configured; configuring it is outside what Build may change.
- No CI changes and no new dependencies.
- `factory/decisions.md` and `factory/work/T059/` were left uncommitted; the code commit holds only
  code, tests and the acceptance registry.
