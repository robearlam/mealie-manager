# T056 Build — Auto-import slots and Find more

Task: T056
Run: RUN-2026-12-03-T056-BUILD
Base commit: c9dd3cb43234bc27000b27c1143991eaab4f09dc

## Summary

- After a placed auto-import, discovery reloads the slot states from the database, counts the
  imported recipe's names under its Mealie id, and re-applies this run's pending placements except
  on slots that are now leftovers (`_Run.reload`, `SuggestionService._auto_import` and `_states`).
- `_import_and_apply` now returns the recipe id when it was placed, else `None`.
- The suggestion status line and the Find more form moved out of the `suggestions` section, so both
  show on a plan with no suggestions. No CSS, route, schema or CI change.

## Files Changed

- `src/mealie_manager/services/suggestion.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`
- `factory/backlog/acceptance.toml`
- `tests/acceptance/test_f42_auto_import_slots.py`, `tests/acceptance/test_f43_find_more.py`: skip
  markers removed, plus the `import pytest` that then became unused (lint F401).
- `tests/integration/test_suggestion_service.py`: four new tests; `Env.plan` takes a leftover mode.
- `tests/integration/test_suggestion_routes.py`: new tests for criteria 6 to 8.
- `tests/browser/test_suggestions.py`: plan with no suggestions, screenshots at 1280 and 390,
  button height of at least 44px and no horizontal scroll at 390.

## Validation Evidence

- First `factory/validate all`: lint FAIL (two unused `pytest` imports), typecheck FAIL (slot key
  type in a new test), test PASS. Both fixed in one round.
- `uv run pytest tests/browser/test_suggestions.py -q`: 1 passed.
- Final `factory/validate all`: PASS (3/3).
  - lint: PASS (234 files formatted)
  - typecheck: PASS (229 source files)
  - test: PASS, 1664 passed, 46 skipped, 12 deselected. Contract tests skip without
    `MEALIE_TEST_URL`.
- Visual check (criterion 9): read `test-results/suggestion-cards-{1280,390}.png` and
  `test-results/find-more-no-suggestions-{1280,390}.png` against
  `factory/design/screens/web-suggestions.png`. Cards are unchanged by this task; Find more sits
  below the cards, or below the notice when there are none. The mockup has no Find more control.
- `factory/validate screens` is not configured in this project, so it was not run and no
  `factory/screens/` image was saved.

## Acceptance Tests Enabled

- AT-043 (`tests/acceptance/test_f42_auto_import_slots.py`): enabled, passes.
- AT-044 (`tests/acceptance/test_f43_find_more.py`, both tests): enabled, passes.

## Assumptions and Follow-ups

- A status message on a plan with no suggestions has no route test of its own; the template holds a
  single copy of the line, and the with-suggestions test asserts it appears once.
- `factory/decisions.md` was already modified before this pass and is not in the commit.

## Standards Additions

None.
