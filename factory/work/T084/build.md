# Build Record — T084: Show level chips and preference figures on the plan

Task: T084
Run: RUN-2026-12-28-T084-BUILD
Date: 2026-12-28

## Summary

A plan with preferences now shows a chip in words on each recipe slot for every ticked preference
whose level is known, and one `N of M meals ...` figure per ticked preference in the summary bar.

- `domain/levels.py`: new `wanted_level`, used by `preference_points` and the new insights.
- `domain/insights.py`: `LevelChip`, `PreferenceFigure`, `level_chips`, `preference_figures`.
- `services/planning.py`: `SlotView.chips` and `PlanView.figures`, derived from the recipe cache at
  each render.
- `plan_grid.html` and `app.css`: neutral `.level-chip` style using tokens only.
- `FakeMealie`: `ScrapeResult` gained `calories` and `protein`.

The task file says the mockups predate these chips and figures, so there is no screenshot test to
add.

## Files Changed

- `src/mealie_manager/domain/levels.py`
- `src/mealie_manager/domain/insights.py`
- `src/mealie_manager/services/planning.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`
- `src/mealie_manager/web/static/app.css`
- `tests/fakes/fake_mealie.py`
- `tests/unit/test_insights.py`
- `tests/integration/test_plan_insights.py`
- `tests/browser/test_plan_layout.py`
- `tests/acceptance/test_f77_mealie_levels.py` (skip markers only)
- `tests/acceptance/test_f78_level_chips.py` (skip markers, and the then-unused `import pytest`)
- `factory/backlog/acceptance.toml`
- `factory/decisions.md` (one entry, added with `factory-state`)

## Validation Evidence

1. `factory/validate all`: FAIL (1/3). Lint: F401 unused `import pytest` in the F78 file. Typecheck:
   one error in `fake_mealie.py` (the `body` dict type). Tests: 2185 passed, 73 skipped,
   12 deselected.
2. `factory/validate all`: FAIL (2/3). Lint: `ruff format --check` wanted to reformat
   `insights.py` and `test_f77_mealie_levels.py` (spacing). Typecheck passed. Tests: 2185 passed,
   73 skipped, 12 deselected. Fixed with `uv run ruff format .`.
3. `uv run pytest` on the F77, F78, plan-insights, plan-layout and unit insights files:
   67 passed.
4. `factory/validate all`: PASS (3/3). Lint clean (293 files formatted), mypy strict clean
   (287 source files), tests 2185 passed, 73 skipped, 12 deselected. Contract tests skip because
   `MEALIE_TEST_URL` is not set.

## Acceptance Tests Enabled

- AT-078 (`tests/acceptance/test_f77_mealie_levels.py`): skip markers removed, `enabled = true`,
  passing.
- AT-079 (`tests/acceptance/test_f78_level_chips.py`): skip markers removed, `enabled = true`,
  passing.

## Assumptions and Follow-ups

- No cost chip appears until T085 merges AI levels into `Recipe.levels`, so a `lower_cost` plan
  reads `0 of M meals low cost`. The `(est.)` wording is covered by unit tests only until then.
- The unused `import pytest` in the F78 file was removed along with its markers, following the
  precedent of earlier tasks (recorded in the decision log).

## Standards Additions

- None. The `level-*` and `summary-*` test ids come from the plan and the acceptance helpers.
