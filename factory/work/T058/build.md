# Build Record — T058: Shopping-list retry

Task: T058
Run: RUN-2026-12-03-T058-BUILD
Date: 2026-12-03
Base commit: 1300caecdbd1ff8921aff0ae66f97e3a6dc626e7
Commit: d99f91f

## Summary

Implemented all three plan slices.

- Revision `0011` adds `plans.listed_recipe_ids` and backfills plans that have a shopping list from
  their saved recipe slots.
- A save now adds every saved cooked recipe that is not in the record. Each successful addition is
  recorded and committed before the next Mealie call.
- "Nothing new to save" requires no pending slot, no stale entry and no recipe to add, and marks the
  plan `saved`.
- The final plan status is decided from the recipes still left to add.

Assumptions: none beyond the plan. Follow-ups: none.

## Files Changed

- `src/mealie_manager/db/migrations/versions/0011_plan_listed_recipes.py` (new)
- `src/mealie_manager/db/models.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/services/save.py`
- `tests/integration/test_migrations.py`
- `tests/integration/test_save_resave.py`
- `tests/acceptance/test_f48_shopping_list_retry.py` (skip marker and unused `import pytest` only)
- `factory/backlog/acceptance.toml`

## Validation Evidence

`factory/validate all` (one round, no fixes needed): PASS (3/3).

| Check | Command | Result |
|---|---|---|
| lint | `uv run --locked ruff check . && uv run --locked ruff format --check .` | PASS, 236 files formatted |
| typecheck | `uv run --locked mypy` | PASS, no issues in 231 source files |
| test | `uv run --locked pytest` | PASS, 1684 passed, 42 skipped, 12 deselected, 11 warnings |

Contract tests skip because `MEALIE_TEST_URL` is not set.

## Acceptance Tests Enabled

- AT-049 (`tests/acceptance/test_f48_shopping_list_retry.py`): skip marker removed,
  `enabled = true` in `factory/backlog/acceptance.toml`, passing in the run above.
- AT-006 (`tests/acceptance/test_f10_save_plan.py`) is unchanged and stays green.
