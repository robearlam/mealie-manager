# T024 QA Review: Save retry and re-save safety

Run: RUN-2026-11-30-T024-QA-REV2. Base: 9aa7a32. Round: 2 (full re-review; no earlier verdict inherited).

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` reproduced on HEAD (ad988a4): lint clean, mypy strict clean, 595 passed, 37 skipped. The four contract tests in `tests/contract/test_mealie_save.py` skip without `MEALIE_TEST_URL`. They are the proof for criterion 10 against Mealie v2.8.0, and I did not count them as passed. The CI failure behind this round (integer entry id) is addressed in code and unit-tested, but I could not run it against real Mealie.

## Acceptance Criteria Review

1. Retry writes only failed slots: met. `_write_pending` handles only rows whose `save_status` is not saved. `test_retry_writes_only_the_failed_slot_and_adds_it_to_the_same_list` asserts one entry POST, one list add and one list.
2. Unchanged re-save: met. `save()` returns the `nothing_new` outcome before any write, and the status text is `SAVE_NOTHING_NEW`.
3. Swap then save: met. `apply_states` moves the old id to `stale_entry_ids`, `_delete_stale` deletes it, and then the pending slot is written.
4. Clear and regenerate: met. `replace_slots` and `apply_states` retire ids. A cleared slot is not `_writable`, so it gets no POST.
5. Delete failure: met. The slot is blocked with `STALE_LEFT`, the id stays on the plan, and a 404 counts as gone. The criterion writes `({error})` and the code uses ` — {error}`; see the spec question under Issues.
6. List once: met via `plans.mealie_list_id`. A re-save offers only freshly written recipe slots not already saved on the list.
7. No recipe written, no list: met. `_recipes_to_add` is empty, so `_update_list` is not called.
8. Overlapping saves: met. `SaveGuard`, `app.state` and `deps` wiring, `SAVE_IN_PROGRESS`, and `hx-disabled-elt` plus `hx-sync` on the form.
9. Constructor and `_writable`/`_problem`: met. `SaveService(session, client)`, and the leftover name check sits beside `_writable`.
10. Client, fake, contract, ADR note: met in code. The REV2 fix adds `_entry_id`, which accepts an int (not bool) or a non-empty str and returns a `str`. `FakeMealie` now emits integer entry ids on create, delete and list, so the integration tests exercise the real shape. The contract test is unrun locally.
11. AT-005 and AT-006 unchanged: met. `git diff 9aa7a32..HEAD -- tests/acceptance` is empty and validate passes.

## Correctness Pass Findings

Line numbers cited for findings 1-4 and 6 (`save.py:359`, `save.py:429`, `save.py:340`, `save_guard.py:13`) do not exist in the current files (`save.py` is 227 lines). I resolved each finding by its described behaviour.

1. List-add failure never retried once the list exists: confirmed as behaviour. In `_recipes_to_add`, with a stored list id only `written` rows are candidates, so a recipe whose add failed is never offered again. A failed list create is retried; this case is the failed add. Does the plan require the retry? No. Criterion 6 says a re-save adds "only recipes of newly saved recipe slots that are not already on it". Criterion 1 requires only that the list is not created again. The plan's Risks and Decisions treat list adds as additive, best-effort writes. It breaks no acceptance criterion, so it is Medium and non-blocking. It stays in the follow-up task.
2. "Nothing new" ignores the earlier list failure: confirmed, and the same root cause as finding 1. The plan decides that a re-save with nothing to write leaves the plan status alone. The message "every entry is already in Mealie" is true of entries. Spec question, non-blocking, recorded in decisions. It is fixed by the follow-up.
3. A swapped-out or removed recipe stays on the shopping list: confirmed as behaviour. The plan's Risks accept an additive list (Mealie has no clean way to remove one recipe's ingredients without risking user-added items). Spec question, not a defect. Already recorded by round 1.
4. A create reply without a usable id leaves the slot SAVED with a NULL entry id: confirmed in `_write_slot`. A later retire has nothing to delete. Real Mealie v2.8.0 returns an integer id, which the REV2 fix now reads, so normal use does not trigger it. Low, non-blocking, in the follow-up.
5. Dead `SAVE_STALE_LEFT` import with `noqa` in `web/messages.py:4`: confirmed. Nothing imports the alias. Low cleanup, non-blocking, in the follow-up. The design note that the services layer must not import `web` is why `STALE_LEFT` lives in the service; only the re-export is dead.
6. The guard serialises saves only: confirmed. Criterion 8 requires only that overlapping saves write once. A swap during a save leaves that slot pending, so the next save picks it up. Low, non-blocking. Recorded in decisions.

## Issues

No blocking issues.

- Medium, non-blocking: a list-add failure with an existing list is never retried, and the plan stays `partial` (findings 1 and 2). No criterion requires the retry. Follow-up.
- Low, non-blocking: a missing entry id in Mealie's reply leaves a SAVED slot that cannot later be retired (finding 4). Not reachable against real Mealie. Follow-up.
- Low, non-blocking: a recipe swapped out and back is added to the list a second time. Follow-up, with per-recipe list tracking.
- Low, non-blocking: a stale-delete failure for a no-longer-writable slot shows only in that save's results, not on the slot. The stale id persists, so the next save retries.
- Low, non-blocking: the dead `SAVE_STALE_LEFT` re-export (finding 5).
- Low, non-blocking: saves of one plan are serialised but edits during a save are not (finding 6).
- Spec question: criterion 5 shows `({error})` and the plan's Design table and the code use ` — {error}`. The plan wording stands. Already in decisions.
- Spec question: the list is additive and keeps recipes from removed slots (finding 3). Already in decisions.
- Human follow-up: add `save-status`, `save-warning`, `plan-approximate` and `edit-status` to the protected design standard's `data-testid` list.

## Test Coverage Review

`tests/integration/test_save_resave.py` covers retry, unchanged re-save, swap, clear, regenerate, delete failure and recovery, list-once and the guard. Unit tests cover the guard, the client delete, and the id return including the new integer-id test (int becomes `"1"`; bool and empty str give None). The fake's integer ids mean every integration test now runs through the integer path, so the REV2 regression would fail without the fix. The migration test covers the new columns and head `0003`. No test covers findings 1, 3 and 4 above; all are non-blocking and in the follow-up.

Contract check on earlier acceptance tests: `git diff 9aa7a32..HEAD -- tests/acceptance` is empty, so no active assertion was weakened. The one changed integration assertion (second save makes one list, in `test_save_plan.py`) is the T009 behaviour this task supersedes; T009 QA called it a spec question.

Not run: the contract tests against real Mealie v2.8.0 (no `MEALIE_TEST_URL`). Criterion 10's real-Mealie behaviour depends on CI.

## Follow-ups

Candidate task: "Save list tracking hardening".
- Track which recipes are on the Mealie list, so failed list adds retry on re-save and a swap-back no longer double-adds. Make the nothing-new path report a list gap and set the plan status to match.
- Fail a slot when Mealie's create reply has no entry id.
- Persist a stale-delete failure on the slot.
- Remove the dead `SAVE_STALE_LEFT` alias in `web/messages.py`.
- Optionally block swap, clear and regenerate while a save of the same plan runs.
