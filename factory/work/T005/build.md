# T005 Build: Planner with shared ingredients

Run: RUN-2026-11-30-T005-BUILD. Commit: c10d269 (base 98a8096).

## Summary

Added the pure seeded branch-and-bound planner (`domain/planner.py`) and `staple_set`. `PlanService.create` now passes the refreshed library, slots and the normalised `app_settings.staples` to `plan_meals`. `PlanRepository.add` stores `PlannedSlot`s with `kind`, `mealie_recipe_id` and `recipe_name`. No template, route or schema change.

Search: recipes sorted by id, staples removed, candidates shuffled by `random.Random(seed)` then stably sorted by new keys added. A slot is empty only when no unused recipe remains. Pruning is on (empties, distinct). Budgets are 200 000 nodes or 5 s on an injectable monotonic clock, and the first dive is exempt.

Heading check from the carry-forward: `factory-verify headings task-plan.md` ran and listed Goal, Acceptance Criteria, Design, Approach, Slices and Test Plan. `plan.md` has all of these as `##` headings, plus Risks and Decisions. I found no heading problems.

## Files Changed

- `src/mealie_manager/domain/planner.py` (new)
- `src/mealie_manager/domain/ingredients.py` (`staple_set`)
- `src/mealie_manager/db/repositories.py` (`PlanRepository.add` takes `PlannedSlot`)
- `src/mealie_manager/services/planning.py`
- `tests/unit/test_planner.py` (new; includes `staple_set` tests)
- `tests/integration/test_planner_performance.py` (new)
- `tests/integration/test_plan_routes.py` (all-empty assertion updated; recipe-slot and staples tests added)
- `tests/acceptance/test_f04_shared_ingredients.py` (five skip lines removed)
- `factory/backlog/acceptance.toml` (AT-003 `enabled = true`)

## Validation Evidence

- `factory/validate all` first run: lint FAIL (ruff S311 on `random.Random` in planner and perf test), typecheck PASS, test PASS.
- Fix: `# noqa: S311` with a reason on the two seeded generators.
- `factory/validate all` second run: lint PASS, typecheck PASS (85 source files), test PASS (325 passed, 52 skipped; contract tests skipped because `MEALIE_TEST_URL` is unset). RESULT: PASS (3/3).

One validate-fix round was used.

## Acceptance Tests Enabled

AT-003 (F04), `tests/acceptance/test_f04_shared_ingredients.py`: five skip markers removed, nothing else edited, `enabled = true` in `factory/backlog/acceptance.toml`. All pass.

## Notes

- Assumption: `staple_set` is placed in `domain/ingredients.py` as the plan says, but its tests sit in `tests/unit/test_planner.py` rather than `test_ingredients.py`.
- The "fewer empties beat fewer ingredients" unit test is weak. Empties are forced only when recipes run out, so it checks only that no slot is left empty needlessly.
- Slots are interchangeable until T006 and T007, so large libraries waste budget on permutations. This is a known risk from the plan.
- The ADR-006/T006 variety-rule amendment was not touched.
