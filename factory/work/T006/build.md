# T006 Build: Variety rule and planning settings

Run: RUN-2026-11-30-T006-BUILD. Commit: b3809e1 on `task/T006-variety-rule-and-planning-settings`.

## Summary

Implemented the plan's six slices in order.

- Domain: `MealplanEntry` model, new pure `domain/variety.py` (`history_window`, `last_cooks`, `is_allowed`), and `parse_staples` in `domain/ingredients.py`.
- Planner: `plan_meals` gained keyword-only `no_repeat_days=0` and `last_cooked=None`. `_Search` now keeps one `last_cook` date per recipe instead of a `used` flag; candidates are filtered with `is_allowed`, in index order, so seeded results for the T005 call shape are unchanged.
- Client and fake: `MealieClient.mealplans(start, end)` (paged, `perPage=100`, maps `date`, `entryType`, `title`, `recipeId`; malformed items or pages raise `MealieApiError`). `FakeMealie` handles `GET /api/households/mealplans` with an inclusive date filter and paging, and raises `UnexpectedRequestError` for a missing or bad range. Contract test added.
- Settings: `PlanningForm`, `SettingsRepository.set_planning`, `PlanningSettingsService`, `POST /settings/planning`, `partials/planning_settings.html` included in the settings page, messages `NO_REPEAT_RANGE`, `SUGGESTION_COUNT_RANGE`, `PLANNING_SAVED`.
- `PlanService` takes the Mealie client, reads the stored `no_repeat_days` and staples, and reads history only when the window is non-empty (N >= 2).

Deviations and notes:

- In the settings route context the planning field values are under the key `fields`, not `values`, because `planning.values` resolves to the dict method in Jinja. Caught by the first test run.
- `test_f12_variety.py`: besides deleting the nine skip lines, I removed the now-unused `import pytest` (ruff F401 would fail lint otherwise). No assertion was changed.
- The existing `test_unknown_endpoint_raises_unexpected_request` still passes unchanged: it calls the mealplans path without dates, which the fake now rejects with `UnexpectedRequestError`.
- The contract test `tests/contract/test_mealie_mealplans.py` could not be run here (no `MEALIE_TEST_URL`); it skips. It uses dates in 2031 and posts entries with `mealie_http`. The request body shape for creating entries against a real Mealie is unverified until it runs.
- Validation took one failing round (the Jinja key clash) and then passed; the limit of 3 was not reached.
- `factory-verify headings build.md` prints the four required headings, which this record uses. The plan's own headings needed no fixing.

## Files Changed

Source:

- `src/mealie_manager/domain/models.py` (MealplanEntry)
- `src/mealie_manager/domain/variety.py` (new)
- `src/mealie_manager/domain/planner.py`
- `src/mealie_manager/domain/ingredients.py` (parse_staples)
- `src/mealie_manager/clients/mealie.py` (mealplans)
- `src/mealie_manager/db/repositories.py` (set_planning)
- `src/mealie_manager/services/planning.py`
- `src/mealie_manager/services/settings.py` (PlanningSettingsService, PlanningSettingsView)
- `src/mealie_manager/web/deps.py`
- `src/mealie_manager/web/forms.py` (PlanningForm)
- `src/mealie_manager/web/messages.py`
- `src/mealie_manager/web/routes/settings.py`
- `src/mealie_manager/web/templates/pages/settings.html`
- `src/mealie_manager/web/templates/partials/planning_settings.html` (new)

Tests and backlog:

- `tests/unit/test_variety.py` (new), `tests/unit/test_planner.py`, `tests/unit/test_ingredients.py`, `tests/unit/test_forms.py`, `tests/unit/test_mealie_client.py`, `tests/unit/test_fake_mealie.py`
- `tests/fakes/fake_mealie.py`
- `tests/contract/test_mealie_mealplans.py` (new)
- `tests/integration/test_settings_service.py`, `tests/integration/test_settings_routes.py`, `tests/integration/test_plan_routes.py`
- `tests/acceptance/test_f12_variety.py` (skips removed)
- `factory/backlog/acceptance.toml` (AT-008 `enabled = true`)

No migration and no new dependency.

## Validation Evidence

Final run of `factory/validate all` (after the fix round):

- `factory/validate lint`: PASS (ruff check and ruff format --check, 92 files formatted).
- `factory/validate typecheck`: PASS (mypy strict, 88 source files, no issues).
- `factory/validate test`: PASS, 426 passed, 44 skipped, 2 warnings (the warnings are the existing sqlite date adapter deprecation). Skips are the pending acceptance tests of later tasks and the contract tests without `MEALIE_TEST_URL`, including the new `test_mealie_mealplans.py`.
- `factory/validate all`: RESULT PASS (3/3 passed).

Earlier in the pass, `factory/validate test` ran at 334 passed, 43 skipped after the code change and before the new tests, which shows AT-008 passing and the T005 tests unchanged. The first `factory/validate all` with the new tests had 8 failures, all from the Jinja `values` key clash, fixed in the same pass.

New test coverage by criterion: variety unit tests (window for N = 0, 1, 2, 14, 365; latest cook per recipe; notes and out-of-window entries ignored; boundary at N=14); planner cases (seed equivalence 0-5, 7-day spacing over 14 days, 3 recipes with 8 empties, N=1, same-day meals, N=0 once per plan, history blocking and minimising, all blocked, unknown ids); client, fake and contract mealplans tests; `PlanningForm` bounds; planning service and route tests (guard, 200, 422 with nothing stored, HTMX partial, defaults, normalised staples, boundaries); plan route tests (no history request for N=0 and N=1, one request for 2026-12-02..2026-12-14, boundary 12-01 allowed and 12-02 blocked, Mealie failure re-renders the form, staples change through the route changes a plan).

## Acceptance Tests Enabled

- AT-008 (F12 Variety), `tests/acceptance/test_f12_variety.py`: the nine `@pytest.mark.skip(reason="pending: F12 variety")` lines are removed and `enabled = true` is set in `factory/backlog/acceptance.toml`. All nine tests pass.
