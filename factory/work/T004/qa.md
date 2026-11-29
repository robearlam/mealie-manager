# T004 QA Review: Recipe library and plan form

Run: RUN-2026-11-30-T004-QA. Base 1ec8b03, reviewed HEAD d503745.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test pass (286 passed, 66 skipped). No blocking issues. Not run: the 4 contract tests (no `MEALIE_TEST_URL`), so criterion 12's contract half is unverified against real Mealie.

## Acceptance Criteria Review

1. AT-002: met. The five skip lines are removed; the diff of `tests/acceptance/test_f03_plan_configuration.py` shows no assertion changes (only the unused `import pytest` went). `enabled = true` is set in `acceptance.toml`. All five pass.
2. Form defaults: met. Covered by the acceptance default-start test and `test_plan_routes.py`.
3. `GET /` re-render and dependent radio: met. `_form_values` keeps submitted values, disables the radio without lunch, and serves the partial for HTMX. Tests exist.
4. `POST /plans` creates a plan and redirects 303: met. `PlanRepository.add` stores the plan as draft with one empty slot per day and meal, and `slots()` orders them by date and canonical meal order.
5. Boundaries: met. `_bounded_int` accepts 1 and 14 for days and 1 and 12 for people, with the exact messages (unit and route tests).
6. Meals, start and leftovers errors, kept values, validation before Mealie: met. The route builds `PlanForm` before it calls the service.
7. Seed: met. A blank seed becomes `None`, then `secrets.randbits(32)` in the service. An explicit seed is stored as given.
8. Refresh: met. It pages through the library, fetches detail only for new or changed `dateUpdated`, deletes missing recipes and commits once. Integration tests cover 205 recipes, no second-pass detail GETs, update and delete.
9. Ingredient keys: met. Unit tests in `test_ingredients.py`.
10. Mealie failure: met. `MealieNotConnectedError` and other `MealieError`s give 200 with `plan-status` and no plan.
11. 404 and guards: met. No SQL outside `db/repositories.py`.
12. Client and fake: partly verified. Client methods, the `FakeMealie` handlers and unit tests are in place. Contract tests were added but not run.
13. `factory/validate all`: reproduced as a pass.

## Correctness Pass Findings

The orchestrator notes mention 8 findings but the dispatch listed 5. I resolved those 5. Any others were not provided.

1. `clients/mealie.py` `_identity`/`_summary` (cited as library.py:435): confirmed, but downgraded to non-blocking Medium. One recipe with an empty id, slug or name makes `list_recipes` raise `MealieApiError(200)`, and a failing `get_recipe` for one slug propagates out of `pool.map`. Either aborts the refresh, so planning is blocked until the library is fixed. This is the plan's stated design (Approach: malformed id/slug/name raises `MealieApiError(200)`). Mealie requires a name and generates the slug and id, so this is outside normal use. Resilience would be better, and it goes in the follow-up.
2. `delete_missing` after an empty or truncated listing (cited as library.py:454): partly confirmed, Low. A truly empty library should empty the cache, because the cache mirrors Mealie. A malformed or truncated reply of `items: []` with a bad `total_pages` is not detectable, and the cache is rebuilt on the next refresh anyway. Nothing is lost permanently.
3. services imports `web.messages` (library.py:404): confirmed, Low. It breaks the AGENTS.md downward-only rule, but `services/settings.py` already did this before T004, so the pattern predates this task. Moving the messages to a neutral module belongs in the follow-up.
4. `_bounded_int` accepts `1_0`, `+5` and non-ASCII digits (forms.py:714): confirmed, Low. These are harmless, since the value is still an int within range. `_in_range` in `routes/pages.py` duplicates the parsing, so the follow-up covers this too.
5. Mealie refresh failure re-renders with 200 while validation uses 422 (pages.py:957): rejected as a defect. It is a recorded plan decision, following T003's rule that a failed connection is a result. Recorded as a spec note in `decisions.md`. The `plan_view` point is confirmed, Low. It builds a client and decrypts the key through `PlanServiceDep` although it only reads a plan. Build disclosed it, and it makes no HTTP request.

## Issues

No blocking issues.

Non-blocking:

- Medium: one malformed recipe or one failed detail fetch aborts the whole refresh (finding 1). It doesn't block because it is outside normal use and matches the plan's design.
- Low: `services/library.py` imports `web.messages`, as `services/settings.py` already does (finding 3). It works.
- Low: `_bounded_int` accepts `1_0`, `+5` and Unicode digits, and `_in_range` duplicates the parsing (finding 4). The results are still valid ints in range.
- Low: `plan_view` builds a Mealie client unnecessarily (finding 5). It makes no request.
- Low: a recipe whose `date_updated` is `None` is re-fetched on every refresh. That is the documented plan behaviour.
- Low: the plan template could not be verified (no `plan.md` template). Contract tests were not run, so the real-Mealie shape of `recipeIngredient`, `dateUpdated` and `orgURL` is unproven.

## Test Coverage Review

- Each criterion has tests that would fail without the change: unit tests (`test_ingredients`, `test_slots`, `test_forms`, `test_mealie_client`, `test_fake_mealie`), integration tests (`test_library_service`, `test_plan_routes`, auth redirects) and the five acceptance tests.
- Gap: there are no tests for the malformed-recipe path through the library service, or for an empty listing wiping the cache. Both fall under the follow-up.
- Contract tests exist for `list_recipes` and `get_recipe` but skipped here, so criterion 12 is unproven against real Mealie.
- Earlier-test contract: the acceptance file diff shows only skip markers and an unused import removed. No assertion was weakened.

## Follow-ups

Candidate task: harden the library refresh.

- Skip and log a malformed list entry, or a failed detail fetch, instead of failing the refresh. Keep the cached copy and add tests.
- Move the shared message constants out of `web/` so services don't import `web.messages`.
- Share the integer parsing between `PlanForm` and `_in_range`, with ASCII-digit-only parsing.
- Stop `plan_view` building a Mealie client.
- Run the contract tests against the pinned Mealie.
