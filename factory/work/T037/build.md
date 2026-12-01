# Build — T037: Regenerate gives a different plan

Task: T037
Run: RUN-2026-12-01-T037-BUILD
Date: 2026-12-01

## Summary

Regenerate now builds a plan that uses the recipes cooked in the plan being replaced only where
nothing else can fill a slot (PRD C6, ADR-012).

- `plan_meals` takes `avoid_recipe_ids` (default empty). The objective order is: fewest empty
  slots, then fewest cooked slots using an avoided recipe, then highest reuse, then seeded order.
- `PlanOutcome` gains a last, defaulted field `avoided`.
- The search tracks a running avoided count. `best` is now `(empties, avoided, reuse)`. Pruning
  compares the pair `(empties, avoided)` first, then the reuse bound. Candidates sort by
  `(avoided, -gain)`.
- The candidate loop's `break` became `continue`, because the order is no longer by gain alone.
  The 500-recipe performance test still passes.
- `PlanService.regenerate` builds the avoid set from the distinct `mealie_recipe_id`s of the old
  plan's `recipe`-kind slots and passes it through `_generate`. `create` passes none. Seed,
  classification, `classification_failed` and discovery behaviour are unchanged. Old stored plans
  work because the set is read from their slots (no migration).

Assumptions and follow-ups:

- The planner could not run `factory-verify`. I ran `factory-verify headings build.md` and used
  its four headings. The plan's file layout matched the code; no layout changes were needed.
- No existing regenerate integration test needed changing.
- The reruns of `factory/validate test` after the lint fix did not report (one was killed at its
  time limit, one was still running). The Validation Evidence section says exactly which runs I
  saw. The orchestrator or CI should confirm `factory/validate all` is green on this commit.

## Files Changed

- `src/mealie_manager/domain/planner.py`: avoid set, avoided count, ordering, pruning, `continue`.
- `src/mealie_manager/services/planning.py`: avoid set in `regenerate`, `avoid` keyword in `_generate`.
- `tests/unit/test_planner.py`: 8 new avoid-set tests (see below).
- `tests/integration/test_plan_editing.py`: `test_regenerate_uses_the_other_recipes_when_there_are_enough`.
- `tests/acceptance/test_f25_regenerate.py`: removed the four `@pytest.mark.skip` lines only.
- `factory/backlog/acceptance.toml`: AT-026 `enabled = true`.
- `factory/work/T037/build.md`: this record.

New planner unit tests: `test_avoid_list_yields_to_fewer_empties`,
`test_avoid_list_picks_the_other_recipes_when_enough`, `test_avoid_list_may_repeat_when_nothing_else`,
`test_avoidance_outranks_reuse`, `test_reuse_decides_among_equal_avoidance`,
`test_empty_avoid_set_changes_nothing`, `test_avoid_respects_variety_and_meal_fit`,
`test_avoid_objective_is_lexicographic_optimum`.

## Validation Evidence

Focused run before the full validation:

- `uv run pytest tests/unit/test_planner.py tests/integration/test_planner_performance.py tests/acceptance/test_f25_regenerate.py -q`: 68 passed.
- `uv run pytest tests/integration/test_plan_editing.py -q`: 21 passed.

First `factory/validate all` (finished in the background):

- `lint`: FAIL. `ruff check` passed. `ruff format --check` wanted one test line in
  `tests/unit/test_planner.py` joined onto one line.
- `typecheck`: PASS. mypy found no issues in 194 source files.
- `test`: PASS. 1423 passed, 33 skipped, 3 deselected. The skips include the contract tests
  (`MEALIE_TEST_URL` is not set).

After the formatting fix (one test line in `tests/unit/test_planner.py`, no other change):

- `factory/validate lint`: PASS. All checks passed, 199 files already formatted.
- `factory/validate typecheck`: PASS. mypy found no issues in 194 source files.
- `factory/validate test`: two reruns after the formatting edit did not report. The first was
  stopped at its background time limit with no output. A third was still running when I wrote
  this. The last completed full test run is the 1423-passed run above, taken before the
  formatting edit, which changed only the layout of one test line.

## Acceptance Tests Enabled

AT-026 (PRD C6), `tests/acceptance/test_f25_regenerate.py`: the four skip markers are removed,
nothing else changed in that file, and `enabled = true` is set in `factory/backlog/acceptance.toml`.
All four tests (six recipes, four recipes, three recipes, variety rule) pass, including the
three-seed parametrisations.

## Standards Additions

None.
