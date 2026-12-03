# Task Plan — T058: Shopping-list retry

Task: T058
Run: RUN-2026-12-03-T058-PLAN
Date: 2026-12-03
Base commit: 1300caecdbd1ff8921aff0ae66f97e3a6dc626e7

## Goal

A cooked recipe that missed the plan's shopping list is added to that same list on the next save,
even when every meal-plan entry is already in Mealie. A recipe already on the list is never added
again. The plan keeps a record of the recipe ids that reached its list (PRD 006 C9, ADR-018).

## Acceptance Criteria

1. AT-049 (`tests/acceptance/test_f48_shopping_list_retry.py`) is enabled and passes, and
   `factory/backlog/acceptance.toml` sets AT-049 to `enabled = true`. Only the skip marker goes (and
   `import pytest`, which is then unused). No assertion changes.
2. Revision `0011` (down revision `0010`) adds `plans.listed_recipe_ids` (JSON, not null, server
   default `'[]'`). The ORM model matches, so the autogenerate diff is empty.
3. The upgrade backfills each plan with a `mealie_list_id` with the distinct non-null
   `mealie_recipe_id`s of its slots where `kind = 'recipe'` and `save_status = 'saved'`. Leftover,
   empty, pending and failed slots add nothing. A plan without a list gets `[]`. Other plan and
   slot data is unchanged.
4. A save adds exactly the distinct recipe ids of `recipe` slots with `save_status = saved` that are
   not in `listed_recipe_ids`, in slot order. A recipe whose meal-plan entry failed is not added.
5. Each successful `add_recipe_to_list` appends the id and commits before the next Mealie call. A
   failed addition appends nothing, the remaining recipes are still tried, and the first error is
   reported as `Shopping list failed — <error>`.
6. A list that could not be created records nothing. The next save creates it once and adds every
   saved cooked recipe.
7. "Nothing new to save — every entry is already in Mealie" is shown, with no Mealie write, only
   when there is no pending slot, no stale entry and no recipe to add.
8. A retry that only adds to the list shows `Shopping list: <name>` with no entry count, creates no
   second list and writes no meal-plan entry.
9. The record is per plan. A recipe swapped out, saved, swapped back and saved again is not added a
   second time. Slot edits and Regenerate never remove ids.
10. The plan is `saved` only when every entry is saved, no stale entry remains and no recipe is left
    to add; otherwise it is `partial`. A `partial` plan becomes `saved` once the missing additions
    succeed, including through a "Nothing new to save" save that finds all three conditions met.
    "Nothing to save — the plan has no recipes" leaves the status as it is.
11. `test_f10_partial_failure_reports_saved_and_failed_entries` is unchanged and passes.
12. The migration test covers `0011` and its backfill, including a plan without a list.
13. `factory/validate all` passes.

PRD acceptance tests turned on: **AT-049**. AT-006 (`test_f10_save_plan.py`) must stay green.

## Design

### Data model

New `src/mealie_manager/db/migrations/versions/0011_plan_listed_recipes.py`:

- `revision = "0011"`, `down_revision = "0010"`.
- `upgrade()`: `op.add_column("plans", sa.Column("listed_recipe_ids", sa.JSON(),
  server_default=sa.text("'[]'"), nullable=False))`, as `0003` does for `stale_entry_ids`. Use plain
  `op.add_column`, so `plans` is never rebuilt (rebuilding it with `foreign_keys=ON` could cascade
  to `plan_slots`).
- Then backfill through `op.get_bind()` with `sa.text` statements. Do not import ORM models or
  domain code into the revision.
  - Select `plan_slots.plan_id, plan_slots.mealie_recipe_id`, joined to `plans`, where
    `plans.mealie_list_id IS NOT NULL`, `kind = 'recipe'`, `save_status = 'saved'` and
    `mealie_recipe_id IS NOT NULL`, ordered by `plan_id, date, plan_slots.id`.
  - Group by plan, dedupe keeping first occurrence, and
    `UPDATE plans SET listed_recipe_ids = :ids WHERE id = :id` with `json.dumps(ids)`.
- `downgrade()`: `batch_alter_table("plans")` and `drop_column`, as in `0003`.

`db/models.py`, on `Plan`:

```python
# recipe ids that reached the plan's shopping list; never removed (ADR-018)
listed_recipe_ids: Mapped[list[str]] = mapped_column(
    JSON, nullable=False, server_default=text("'[]'")
)
```

### UI, routes, integration contracts

No change. No new route, template, message, `data-testid`, `MealieClient` method or fake feature.
`web/routes/pages.py` `_summary` already produces the wanted text for a list-only retry.

## Approach

1. **Repository** (`db/repositories.py`, `PlanRepository`): add
   `add_listed_recipe(plan_id: int, recipe_id: str) -> None`. It gets the plan and, if the id is
   absent, **reassigns** the list (`plan.listed_recipe_ids = [*plan.listed_recipe_ids, recipe_id]`).
   An in-place append on a JSON column is not detected. The caller commits.
2. **Service** (`services/save.py`):
   - `_recipes_to_add(plan, rows)`: drop the `written` argument and the `mealie_list_id` branches.
     Return the distinct non-null `mealie_recipe_id` of rows with `kind == recipe` and
     `save_status == saved` that are not in `plan.listed_recipe_ids`, in the order of `rows`
     (`PlanRepository.slots` already sorts by date and meal).
   - `_update_list`: after each successful `add_recipe_to_list`, call
     `add_listed_recipe(plan.id, recipe_id)` and `self._session.commit()`. On `MealieError` keep the
     first message and continue. List creation is unchanged. No write is left uncommitted across a
     Mealie call.
   - `save`: replace the `saved_recipe` variable and the early-return condition with
     `not pending and not stale and not self._recipes_to_add(plan, rows)`. In that branch, set the
     plan status to `PlanStatus.SAVED`, commit, and return the `nothing_new` outcome with
     `plan_status` `saved`. `already_saved` is still read before this, so the warning is unchanged.
   - `_write_pending`: the `written` list has no other user. Return only the results and update
     `_finish`'s signature to match.
   - `_finish`: `clean = not unsaved and not stale_entries and not self._recipes_to_add(plan, rows)`,
     evaluated after `_update_list`. `list_error` stays in the outcome for the message.
   - Update the module docstring to say each recipe added to the list is recorded (ADR-018).

The session uses `expire_on_commit=False`. `rows` stay current because `set_slot_result` is an
ORM-enabled update, and `plan.listed_recipe_ids` stays current because the repository assigns the
attribute on the identity-mapped object.

No new dependency. `domain/` does not change.

Files: the new revision, `db/models.py`, `db/repositories.py`, `services/save.py`,
`tests/integration/test_migrations.py`, `tests/integration/test_save_resave.py` (and
`test_save_plan.py` only if a helper there is more convenient),
`tests/acceptance/test_f48_shopping_list_retry.py` (marker only),
`factory/backlog/acceptance.toml`.

## Slices

1. **Schema**: revision `0011`, the model column, and the `test_migrations.py` changes.
2. **Record and retry**: the repository method, the `save.py` changes and the integration tests.
3. **Turn on**: remove the AT-049 skip marker, set `enabled = true`, run `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1, 4, 5, 7, 8, 10 | AT-049, `test_f48_a_recipe_that_missed_the_list_is_added_on_the_next_save` |
| 2, 12 | `test_migrations.py`: add `listed_recipe_ids` to `EXPECTED["plans"]`; the four `"0010"` head-version assertions become `"0011"`; `test_no_autogenerate_diff` stays green |
| 3, 12 | new `test_0011_backfills_the_recipes_of_plans_with_a_list`: upgrade to `0010`; plan 1 has a list and slots (saved recipe A, saved recipe A again, saved recipe B, failed recipe C, pending recipe D, saved leftover E, empty); plan 2 has no list and a saved recipe slot; plan 3 has a list and no slots. After `run_migrations`: plan 1 is `["A","B"]` (parsed JSON), plans 2 and 3 are `[]`, slot count and `mealie_list_id` unchanged |
| 5, 10 | new `test_a_failed_addition_is_retried_and_the_partial_plan_becomes_saved` (`test_save_resave.py`, 3 days): the transport fails the add of one chosen recipe. First save: status `partial`, record holds the other two. Allow it and save: writes are exactly one `list-add` (no entry, no list), status `saved`, record holds all three, `save-status` is `Shopping list: <name>`. Third save: nothing new, no writes |
| 5 | new `test_each_addition_is_committed_before_the_next`: the transport handler, on the second add, opens a separate session and asserts the first id is already in `listed_recipe_ids` (record what it saw and assert after the save) |
| 4 | existing `test_partial_failure_is_stored_and_shown_on_get` (a failed entry's recipe is not on the list); existing `test_retry_writes_only_the_failed_slot_and_adds_it_to_the_same_list` |
| 6 | extend `test_a_failed_list_create_is_retried_once_on_the_next_save`: record is `[]` after the failure and holds both ids after the retry; one list, status `saved` |
| 7, 10 | new `test_a_nothing_new_save_marks_a_complete_partial_plan_saved`: save a plan, set its status to `partial` directly (the state of an upgraded plan), save again: nothing-new text, no writes, status `saved` |
| 9 | new `test_a_recipe_swapped_out_and_back_is_not_added_again`: save; swap one day to an unused recipe and save; swap back to the original and save. The original and the new recipe each appear once in the list's `recipe_ids`, the last save writes no `list-add`, and the record holds both |
| 9 | extend `test_regenerating_a_saved_plan_deletes_the_old_entries`: no id appears twice in the list's `recipe_ids`, and the ids recorded before Regenerate are still recorded |
| 11, AT-006 | existing `tests/acceptance/test_f10_save_plan.py`, unchanged |
| 13 | `factory/validate all` |

No new route and no new `MealieClient` method, so no new auth, validation or contract tests.

## Risks

- **JSON mutation.** Appending in place would silently lose the record. Reassign the list; the
  separate-session test catches a miss.
- **Backfill errors duplicate quantities** on old lists. The migration test covers every slot kind
  and status that must or must not count.
- **Recipe deleted in Mealie.** If its entry is saved but the list addition always fails, each save
  retries it and the plan stays `partial` until the slot is changed. This follows ADR-018.
- **Time-outs after Mealie applied an addition** are sent again and may double quantities (ADR-018,
  out of scope).
- **Lists deleted by hand** in Mealie are not recreated; additions to them fail (out of scope).

## Decisions

- A "Nothing new to save" save sets the plan to `saved` — in that branch all of ADR-018's conditions
  hold, and otherwise a plan left `partial` by the upgrade or by clearing a failed slot would never
  leave it.
- The plan status is decided from the recipes still left to add, not from `list_error` — it is the
  ADR's wording, and a failed creation or addition always leaves a recipe to add.
- The backfill is raw SQL in the revision with ids in date then slot-id order — revisions must not
  depend on current models, and the record is only tested for membership.
