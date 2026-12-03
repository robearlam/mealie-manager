# T058 QA — Shopping-list retry

Task: T058
Run: RUN-2026-12-03-T058-QA
Date: 2026-12-03
Base: 1300caecdbd1ff8921aff0ae66f97e3a6dc626e7
Head: d99f91f

## Verdict

**Pass With Minor Issues**

All 13 plan criteria and all 4 task criteria are met. QA ran `factory/validate all` and it passes
(3/3: lint, typecheck, and 1684 passed, 42 skipped, 12 deselected). That matches the build record.
There are no blocking issues. Of the three correctness-pass findings, one is a confirmed Low
migration-robustness issue that follows a pattern already in earlier revisions. The other two are
spec questions that follow ADR-018 and the task's out-of-scope list.

The task names no mockup and changes no template, route or `data-testid`, so the `screens` check
does not apply. No `.github/` change.

## Acceptance Criteria Review

| # (plan) | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | AT-049 enabled and passes; only the marker and `import pytest` removed; acceptance.toml set | Met | The diff of `tests/acceptance/test_f48_shopping_list_retry.py` removes only `import pytest` and the `@pytest.mark.skip` line. `acceptance.toml` AT-049 has `enabled = true`. It passes in QA's run. |
| 2 | Revision `0011` (down `0010`) adds `plans.listed_recipe_ids` JSON, not null, default `'[]'`; ORM matches | Met | `versions/0011_plan_listed_recipes.py:22-26` uses plain `op.add_column`, the same form as `0003`'s `stale_entry_ids`. `Plan.listed_recipe_ids` in `db/models.py:70-73` matches. `test_no_autogenerate_diff` passes. |
| 3 | Backfill: distinct saved recipe-slot ids for plans with a list; others `[]`; other data unchanged | Met | `_backfill` (`:29-46`) is raw SQL with the exact filter (list not null, kind `recipe`, status `saved`, recipe id not null), deduped in order. No ORM or domain import. `test_0011_backfills_the_recipes_of_plans_with_a_list` covers a duplicate, failed, pending, leftover and empty slot, a plan without a list, and a plan with a list and no slots. |
| 4 | A save adds exactly the distinct saved recipe-slot ids not in the record, in slot order; failed entries not added | Met | `_recipes_to_add` (`services/save.py:119-129`). `rows` come from `PlanRepository.slots` (date and meal order). Covered by the existing `test_retry_writes_only_the_failed_slot_and_adds_it_to_the_same_list` and AT-049. |
| 5 | Each successful addition appended and committed before the next call; failure appends nothing, continues, first error reported | Met | `_update_list` (`:144-151`): `continue` on `MealieError` keeps the first message. `add_listed_recipe` reassigns the list (`db/repositories.py:237-242`), so the JSON change is detected. `test_each_addition_is_committed_before_the_next` reads through a separate session inside the transport and sees `[[], [first]]`. `test_a_failed_addition_is_retried_and_the_partial_plan_becomes_saved` records the other two ids after a failure. |
| 6 | A failed list create records nothing; the next save creates it once and adds all | Met | The create branch returns before any addition. The extended `test_a_failed_list_create_is_retried_once_on_the_next_save` asserts `[]` after the failure, then one list, both ids recorded, status `saved`. |
| 7 | "Nothing new to save" only with no pending slot, no stale entry and no recipe to add | Met | `save` (`:165`). AT-049's third save and the new tests assert the text and no writes. |
| 8 | A list-only retry shows `Shopping list: <name>` without a count, one list, no entry | Met | AT-049 second save. The integration test asserts the writes are exactly `[("POST", "list-add")]` and the status text starts with `Shopping list: `. |
| 9 | Record per plan; swapped out and back not re-added; edits and Regenerate never remove ids | Met | Only `add_listed_recipe` writes the column (grep of `src/`). `test_a_recipe_swapped_out_and_back_is_not_added_again` (each id once on the list, no `list-add` on the last save). The extended Regenerate test checks the record keeps earlier ids and the list has no duplicate. |
| 10 | `saved` only when all saved, no stale, nothing to add; partial becomes saved after missing additions, including via "Nothing new"; "no recipes" leaves status | Met | `_finish` (`:194-197`) recomputes `_recipes_to_add` after the list update. The "Nothing new" branch sets `saved` (`:166-169`), as the plan's recorded decision says. The "no recipes" branch (`:162-163`) is unchanged. Tested by the failed-addition test and `test_a_nothing_new_save_marks_a_complete_partial_plan_saved`. |
| 11 | `test_f10_partial_failure_reports_saved_and_failed_entries` unchanged and passes | Met | `git diff` of `tests/acceptance/test_f10_save_plan.py` is empty. It passes. |
| 12 | Migration test covers `0011` and its backfill, including a plan without a list | Met | The new test (row 3). `EXPECTED["plans"]` and the four head-version asserts are updated to `0011`. |
| 13 | `factory/validate all` passes | Met | QA run: PASS 3/3. |

Task criteria: AT-049 and the unchanged partial-failure test (met, rows 1 and 11). Integration tests
for swapped out and back, a failed list create, and partial to saved (met, rows 6, 9, 10). The
migration test (met, row 12). Validate all (met).

Checks QA could not run: contract tests skip without `MEALIE_TEST_URL`. No `MealieClient` method was
added, so no criterion depends on them. `factory/validate screens` does not apply, because the
task names no mockup.

Plan and design conformance: the code follows the plan's approach step for step (`written` removed
from `_write_pending` and `_finish`, the early-return rule, the module docstring). Imports still point
downward. The revision does not import models. No schema change outside the new revision. No
earlier acceptance test assertion was changed.

## Correctness Pass Findings

1. **`0011_plan_listed_recipes.py:22`: ADD COLUMN can commit before the backfill and version bump.**
   Confirmed by reading, not by running. Non-blocking (Low). `env.py` uses a plain `create_engine`
   with pysqlite's default transaction handling. That handling opens a transaction only before
   DML, so `ALTER TABLE ... ADD COLUMN` runs in autocommit, and `context.begin_transaction()` does not
   make it atomic. If the process dies, or the backfill raises, after the column is added, the
   database stays at `0010` with the column present. The next start then fails with "duplicate column
   name" until someone repairs the database by hand. This is not new. `0003` (three `add_column`
   calls) and `0007` (data step plus several DDL statements) have the same gap. `0011` widens the
   window only by one read and a few small `UPDATE`s. Those are unlikely to fail, so the case is
   outside normal use. The fix belongs in `env.py` for every revision (follow-up).
2. **`0011_plan_listed_recipes.py:36`: the backfill counts only `saved` slots.** Spec question,
   non-blocking. The scenario holds. If recipes are saved, then their slots are edited, and then the
   database is upgraded before the next save, those rows are `pending`. They are not recorded, so the
   next save adds them to the list again. ADR-018 specifies exactly this rule ("recipe slots whose
   `save_status` is `saved`"). The pre-T058 code also re-added freshly written rows in this scenario,
   so this is no regression. The docstring says "a later save does not add *those* recipes a second
   time", meaning the backfilled ones. That is accurate, so the overclaim part is rejected.
3. **`services/save.py:196`: a list or recipe deleted in Mealie keeps the plan `partial`.** Spec
   question, non-blocking. Every later save retries the addition, reports "Shopping list failed" and
   leaves the plan `partial`. This follows ADR-018's retry rule. The task lists "lists deleted by hand
   in Mealie" as out of scope, and the plan's Risks accept the deleted-recipe case. A user can still
   clear or swap the slot.

## Issues

| # | Severity | Blocking | Issue | Why it doesn't block |
|---|---|---|---|---|
| 1 | Low | No | Migrations are not atomic under pysqlite. An interrupted `0011` upgrade leaves the column added at version `0010`, and later starts fail (finding 1). | Edge case outside normal use. The same gap already exists in `0003` and `0007`. |
| 2 | Low | No | Spec question: the backfill misses recipes on the list whose slots were edited before the upgrade, so they are added again (finding 2). | Follows ADR-018's backfill rule. No regression from the previous code. |
| 3 | Low | No | Spec question: a list or recipe deleted in Mealie makes every save retry and keeps the plan `partial` (finding 3). | Follows ADR-018. Out of scope in the task. |
| 4 | Low | No | QA's spec-question resolutions (findings 2 and 3) are not yet in `factory/decisions.md`. QA has no edit or append tool, and rewriting the 806-line file risked corrupting it. | Record-keeping gap, not a code defect. The exact lines are below for the orchestrator to append. |

Lines for `factory/decisions.md` (append under `## T058 plan`):

```
- T058 (RUN-2026-12-03-T058-QA): The `0011` backfill counts only `saved` recipe slots, as ADR-018 says, so a recipe that reached the list before the upgrade and whose slot was edited (now `pending`) is added again on the next save — spec question, non-blocking; the code before T058 re-added such rows too, so it is no regression, and covering it would need an ADR-018 amendment (for example, counting every recipe slot with a stored entry id).
- T058 (RUN-2026-12-03-T058-QA): A list deleted by hand in Mealie, or a saved recipe deleted there, makes every later save retry the addition, report "Shopping list failed" and keep the plan `partial` — spec question, non-blocking; it follows ADR-018's retry rule and the task's out-of-scope list, and recreating a missing list would need a new decision.
```

### Follow-ups

Candidate follow-up task, "Atomic migrations and list recovery":
- Make Alembic upgrades transactional on SQLite. In `env.py`, set the pysqlite connection's
  `isolation_level = None` and emit `BEGIN` on the `begin` event (the SQLAlchemy pysqlite recipe), so a
  failed revision rolls back its DDL too. Add a migration test that fails a revision partway through
  (issue 1).
- Decide (ADR-018 amendment) whether a missing list (404 on add) should be recreated, and whether
  the backfill rule should count slots with a stored entry id (issues 2 and 3).

## Test Coverage Review

- Every criterion has a test that would fail without the change:
  - On the base, AT-049's second save returns "Nothing new to save", because the list exists and
    nothing is pending.
  - On the base, the swapped-out-and-back test re-adds the original recipe: freshly written rows
    were excluded from "on list".
  - The commit-ordering test needs the new column and per-addition commit.
  - The backfill test needs `0011`.
  - The partial-to-saved "Nothing new" test needs the new status write.
- The separate-session check in `test_each_addition_is_committed_before_the_next` guards the
  JSON-mutation risk the plan names.
- Existing tests were only extended, not weakened. The two changed tests
  (`test_regenerating_a_saved_plan_deletes_the_old_entries`,
  `test_a_failed_list_create_is_retried_once_on_the_next_save`) gain assertions and keep all old ones.
- `add_listed_recipe` has no direct repository test. It is covered through the integration tests.
  That fits the testing standard, which puts repository code at integration level.
- No test covers an interrupted migration (issue 1) or a list deleted in Mealie (issue 3). Both are
  outside this task's scope.
