# Build record — T083 (RUN-2026-12-28-T083-BUILD)

## Summary

The plan form has a Preferences group (Lower calorie, Higher protein, Lower cost). A plan stores the
ticked preferences, shows them beside its heading and keeps them on Regenerate. The planner ranks
preference points above ingredient reuse, using calorie and protein levels read from Mealie's
nutrition figures, and orders swap options by points, then reuse, then name. With nothing ticked the
planner does no extra work and a seed gives the same plan and node count. Revision `0013` is added,
and the first run after the upgrade re-reads every recipe once. No nutrition figure is stored or
written to Mealie. No new dependency, no CI change. All plan slices were followed.

Commit: `21cbbff`.

## Files Changed

- New: `domain/levels.py`, `domain/pointsbound.py`, `db/migrations/versions/0013_levels_preferences.py`.
- Changed source: `domain/{models,planner,reuse,variety}.py`, `clients/mealie.py`,
  `db/{models,repositories}.py`, `services/{library,planning,plan_editing}.py`,
  `web/{forms.py,routes/pages.py,static/app.css}`, `web/templates/partials/{plan_form,plan_grid}.html`,
  `messages.py`.
- Factory: `factory/prd.md` (Out of Scope line), `factory/backlog/acceptance.toml` (AT-076, AT-077),
  `factory/decisions.md`.
- Tests, new: `unit/test_levels.py`, `unit/test_planner_points.py`,
  `integration/test_nutrition_reread.py`.
- Tests, changed: `fakes/fake_mealie.py` (`calories`, `protein`, `nutrition` in the detail);
  additions to `unit/{test_mealie_client,test_reuse,test_variety_swap}.py`,
  `integration/{test_library_service,test_migrations,test_plan_editing,test_plan_routes,test_planner_performance,test_run_routes}.py`
  and `contract/test_mealie_recipes.py`; `test_migrations.py` head is now `0013`;
  `browser/test_run_flows.py` expects 13 tap targets instead of 10 (the three new checkboxes).

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate all` (run 1) | FAIL: lint 5 errors (RUF009 in `domain/models.py`, B023 in the new planner test); typecheck pass; test 1 failed, 2135 passed, 93 skipped, 12 deselected |
| `factory/validate all` (run 2, final) | PASS 3/3: lint pass; mypy no issues in 287 files; test 2136 passed, 93 skipped, 12 deselected |

One fix round. The test failure was the tap-target count in `browser/test_run_flows.py`.

The new-plan screenshots at 1280 and 375 (`test-results/new-plan-*.png`) were checked by eye. The task
names no mockup, so there is no screenshot comparison.

The 93 skips are pending tests of later tasks (F77 to F82) and contract tests, which need
`MEALIE_TEST_URL`. The new nutrition contract test has not run here; it runs in CI only.

## Acceptance Tests Enabled

- AT-076 `tests/acceptance/test_f75_plan_preferences.py` (skip markers removed, `enabled = true`), passing.
- AT-077 `tests/acceptance/test_f76_preference_planning.py` (skip markers removed, `enabled = true`), passing.

## Assumptions and Follow-ups

- Mealie's nutrition shape (`nutrition.calories`, `nutrition.proteinContent`) is proven only by the CI
  contract test.
- kJ values and decimal commas give wrong levels (a known risk in the plan).
- Web suggestions are still placed on reuse alone (M18), and `lower_cost` scores every recipe 1
  until T085.

## Standards Additions

- None.
