# T030 Build Record

Run: RUN-2026-12-01-T030-BUILD.

## Summary

Implemented the suggestion cards: saving line from `suggestion_saving`/`format_saving` (computed in `PlanService`), chips for names the plan uses and plain pills for the rest, placement line, card grid and styles. Discovery, approve, deny and import behaviour is unchanged.

Coordinator decision (logged in `factory/decisions.md`): `services/suggestion.py` stays unchanged (ADR-007 step 6 drops non-fill suggestions that share no ingredient with the plan). In `test_f17_extra_option_shows_no_change` only the ingredients passed to `_suggest` changed to `["chicken", "beef", "carrot", "onion"]` so the suggestion shares one ingredient; assertions are untouched.

Deviations and notes:
- `SuggestionView` also gained `replaced_name` (the swapped recipe's name) so the template can bold the slot label separately.
- `import pytest` removed from the F17 test file because it became unused (ruff F401).
- `bs4` is not installed, so new tests use the `Page` helper from `tests/acceptance/helpers.py`; chips and pills are told apart by `class` on spans.
- The approve-partial test only shows the remaining card still carries its saving; I could not construct a case where approval changes the figure.
- The manual visual pass (1280px/375px, light/dark) was not done; a reviewer should check it.

Standards Additions: new test id `suggestion-placement`.

## Files Changed

- `src/mealie_manager/services/planning.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`
- `src/mealie_manager/web/static/app.css`
- `tests/acceptance/test_f17_suggestion_saving.py` (skip markers and unused import removed; extra-option ingredients per decision)
- `tests/integration/test_plan_discovery_routes.py` (`chicken, rice` -> `chicken rice`, intentional)
- `tests/integration/test_suggestion_saving_routes.py` (new, 8 tests)
- `factory/backlog/acceptance.toml` (AT-018 enabled)

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (165 source files); test pass, 1106 passed, 17 skipped, 3 deselected.

## Acceptance Tests Enabled

AT-018 (`tests/acceptance/test_f17_suggestion_saving.py`), all four passing: `test_f17_filling_an_empty_slot_with_one_new_ingredient`, `test_f17_replacing_a_recipe_removes_two_ingredients`, `test_f17_extra_option_shows_no_change`, `test_f17_staples_do_not_count_towards_the_saving`. Enabled in `factory/backlog/acceptance.toml`.
