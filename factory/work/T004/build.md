# T004 Build: Recipe library and plan form

Run: RUN-2026-11-30-T004-BUILD. Commit: d503745 (on top of base 1ec8b03).

## Summary

Implemented all five plan slices.

- Domain: new models (`RecipeSummary`, `RecipePage`, `IngredientLine`, `RecipeDetail`, `Recipe`, `PlanRequest`, `MEAL_ORDER`), `domain/ingredients.py` (key normalisation) and `domain/slots.py` (`Slot`, `build_slots`).
- Client and fake: `MealieClient.list_recipes` and `get_recipe` map JSON at the boundary. `FakeMealie` gained list fields, a `GET /api/recipes/{slug}` handler, `foods=` on `add_recipe`, `update_recipe` and `delete_recipe`. Contract tests added (they skip without `MEALIE_TEST_URL`).
- Persistence and services: `RecipeCacheRepository`, `PlanRepository`, `LibraryService.refresh` (paged list, detail only for new or changed `dateUpdated`, 8 worker threads for HTTP only, deletion of vanished recipes, one commit at the end), `PlanService.create/get`, `MealieSettingsService.connection()`.
- Web: `PlanForm` and its field errors, messages, `get_mealie_client` / `get_plan_service` deps, `GET /`, `POST /plans`, `GET /plans/{id}`, templates (`plan_form`, `plan_grid`, `plan`, `plan_new`) and CSS.
- No schema change and no migration.

## Files Changed

Source:
- `src/mealie_manager/domain/models.py`, `domain/ingredients.py` (new), `domain/slots.py` (new)
- `src/mealie_manager/clients/mealie.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/services/library.py` (new), `services/planning.py` (new), `services/settings.py`
- `src/mealie_manager/web/deps.py`, `web/forms.py`, `web/messages.py`, `web/routes/pages.py`
- `src/mealie_manager/web/templates/pages/plan_new.html`, `pages/plan.html` (new), `partials/plan_form.html` (new), `partials/plan_grid.html` (new)
- `src/mealie_manager/web/static/app.css`

Tests:
- `tests/fakes/fake_mealie.py`
- `tests/unit/test_ingredients.py`, `test_slots.py` (new); `test_forms.py`, `test_mealie_client.py`, `test_fake_mealie.py`
- `tests/integration/test_library_service.py`, `test_plan_routes.py` (new); `test_settings_service.py`, `test_auth_routes.py`
- `tests/contract/test_mealie_recipes.py` (new)
- `tests/acceptance/test_f03_plan_configuration.py` (skip lines removed)
- `factory/backlog/acceptance.toml` (AT-002 `enabled = true`)

## Validation Evidence

Each command was run from the project root.

- `factory/validate all` (final run): `RESULT: PASS (3/3 passed)`
  - lint (`ruff check` + `ruff format --check`): pass, 86 files formatted
  - typecheck (`mypy` strict): pass, no issues in 82 source files
  - test (`pytest`): pass, 286 passed, 66 skipped (pending acceptance tests for later tasks and 4 contract tests without `MEALIE_TEST_URL`)
- Earlier `factory/validate all` runs in this pass failed on lint (RUF001 en dash in a regex, a docstring line over 100 characters) and typecheck (a `Meal(...)` argument type, an unused `type: ignore`); fixed in 2 validate-fix rounds. Tests passed in every run.
- `uv run ruff format .` was used once to apply formatting.

## Acceptance Tests Enabled

AT-002 (F03 Plan configuration), `tests/acceptance/test_f03_plan_configuration.py`: the five `@pytest.mark.skip` lines were removed and `enabled = true` was set in `factory/backlog/acceptance.toml`. All five pass:
- `test_f03_default_start_is_tomorrow`
- `test_f03_five_days_of_dinner_make_five_slots`
- `test_f03_three_days_of_two_meals_make_six_slots`
- `test_f03_no_meals_is_refused`
- `test_f03_next_day_lunch_is_disabled_without_lunch`

Assertions are unchanged. I also removed the then-unused `import pytest` from that file, which ruff required.

Assumptions and follow-ups:

- Plan headings: `factory-verify headings plan.md` has no `plan.md` template (error: template not found), so I could not verify the plan's headings against a template. The headings (Goal, Acceptance Criteria, Design, Approach, Slices, Test Plan, Risks, Decisions) read as plausible, but this is unverified. The `build.md` headings were checked against `factory-verify headings build.md`.
- Contract tests were not run here (no pinned Mealie). They create recipes with `POST /api/recipes` and `PATCH /api/recipes/{slug}`; if real Mealie differs, adjust them and `FakeMealie` together.
- The ingredient text fallback strips a unit word even without a leading quantity (so `pinch of salt` becomes `salt`), as the plan's pipeline says. The unit and `of` are only removed together.
- A past start date is accepted (plan Decision).
- `GET /plans/{id}` and `POST /plans` build a `MealieClient` through the dependency even when the page does not use it; the client is closed after the request and makes no request on `GET /plans/{id}`.
- `GET /` takes no `meals` parameter in its signature; it reads repeated values from `request.query_params` to tell "absent" from "empty".
- `Slot.date` uses `datetime as dt` in `domain/slots.py` to avoid shadowing the `date` type in the dataclass body.
