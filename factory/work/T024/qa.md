# T024 QA Review: Save retry and re-save safety

Run: RUN-2026-11-30-T024-QA. Base: 9aa7a32. Round: 1 (full review).

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` reproduced: lint, typecheck and test pass (594 passed, 37 skipped). The skips include the four contract tests in `tests/contract/test_mealie_save.py`, which need `MEALIE_TEST_URL`.

## Acceptance Criteria Review

1. Retry writes only failed slots: met. `test_retry_writes_only_the_failed_slot_and_adds_it_to_the_same_list` asserts exactly one entry POST and one list add, one list, plan saved.
2. Unchanged re-save: met. Writes unchanged, status text equals `SAVE_NOTHING_NEW`, warning shown (`test_saving_an_unchanged_saved_plan_writes_nothing`). The early return in `save()` covers it.
3. Swap then save: met by the stale capture in `apply_states` plus `_delete_stale`, then a POST for the pending slot (swap tests in `test_save_resave.py`).
4. Clear and regenerate: met. `replace_slots` and `apply_states` retire entry ids; a cleared slot is not writable, so it gets no POST.
5. Delete failure: met. The slot is blocked with `STALE_LEFT`, the stale id stays, and a 404 counts as gone. The wording uses ` — {error}` where the criterion shows `({error})`. The plan's Design table fixes the dash wording, so this is a spec question (see Issues).
6. List once: met via `plans.mealie_list_id`. A re-save adds only freshly written recipes not already on the list.
7. No recipe written, no list: met. `_recipes_to_add` is empty, so no list call is made.
8. Overlapping saves: met. `SaveGuard` is wired through `app.state` and `deps`, the route returns `SAVE_IN_PROGRESS`, and the form carries `hx-disabled-elt` and `hx-sync`.
9. Constructor and `_writable`/`_problem`: met. `SaveService(session, client)`, and the leftover name check sits beside `_writable`.
10. Client, fake, contract, ADR note: met in code. The contract test is written but skipped locally, so Mealie v2.8.0 behaviour of `DELETE /api/households/mealplans/{id}` is unproven until CI runs it. This is not counted as passed.
11. AT-005 and AT-006 unchanged: met. `git diff` over `tests/acceptance` is empty, and validate passes.

## Correctness Pass Findings

1. List-add failure never retried (`save.py:213` as cited; the logic is in `_recipes_to_add`/`save`): confirmed. When the list id is stored and an add fails, a re-save takes the nothing-new path. The plan stays `partial` forever. Criterion 6 limits re-save adds to newly saved slots, so no criterion is broken. Medium, non-blocking, in the follow-up.
2. List never reconciled after edits: confirmed as behaviour, but the plan's Risks and Decisions accept an additive list. Spec question, non-blocking. Recorded in `factory/decisions.md`.
3. `create_mealplan_entry` returns None when the reply has no id: confirmed. The slot becomes SAVED with a NULL entry id and can never be retired. Mealie v2 returns the created entry, and the plan specified `None` for that case. A real Mealie does not trigger it, so it is an edge case outside normal use. Medium, non-blocking. A fix is to treat a missing id as a failed save of that slot.
4. Stale delete failure on a no-longer-writable slot is transient only: confirmed. The failure shows in that save's results and the plan is `partial`, and the stale id persists so the next save retries. The slot's own `save_status` is not updated. Low, non-blocking.
5. Crash between POST and commit leaves a duplicate: confirmed in principle. Mealie has no idempotency key and per-slot commits already narrow the window. Low, non-blocking, accepted limitation.
6. `web/messages.py` re-exports `STALE_LEFT` as `SAVE_STALE_LEFT` and nothing imports it: confirmed dead alias. Low cleanup, non-blocking.
7. `_summary` punctuation: checked. Parts are joined with ". ". Tests assert the substrings `Saved 1 of 1 entries` and the nothing-new text. PRD wording for the single-part cases is unchanged. Rejected as a defect; the removal text is non-PRD wording by design.

## Issues

All non-blocking.

- Medium: a list-add failure on a re-save is never retried, and the plan stays partial (finding 1). It does not break a criterion. Follow-up.
- Medium: a missing entry id in Mealie's reply yields a saved slot that cannot later be deleted (finding 3). It is outside normal use. Follow-up.
- Low: a swapped-back recipe is added to the list twice (Build's note). Follow-up.
- Low: the stale-delete failure on a non-writable slot is not persisted on the slot (finding 4).
- Low: the dead `SAVE_STALE_LEFT` re-export (finding 6).
- Spec question: the criterion 5 text shows `({error})`, the plan table and code use ` — {error}`. The plan's wording stands. Recorded in decisions.
- Spec question: the list is additive and keeps recipes from removed slots (finding 2). Recorded in decisions.
- Human follow-up: add `save-status`, `save-warning`, `plan-approximate` and `edit-status` to the protected design standard's `data-testid` list.

## Test Coverage Review

`tests/integration/test_save_resave.py` (new) covers retry, unchanged re-save, swap, clear, regenerate, delete failure and recovery, list-once, and the guard. Unit tests cover the guard, the client delete and the id return. The migration test covers the new columns and head `0003`. Each criterion has a test that fails without the change. No test covers findings 1 and 3. The contract test for DELETE is skipped locally, so CI against v2.8.0 is its proof. No earlier acceptance test was edited. The one changed assertion, the second-save list count, is the behaviour this task supersedes (T009 QA called it a spec question).

## Follow-ups

Candidate task: "Save list tracking hardening". It would:
- retry failed list adds on re-save, for example by tracking per-recipe list membership. That also stops the double-add on swap-back and could allow reconciling the list;
- fail a slot when Mealie's reply has no entry id;
- persist the stale-delete failure on the slot;
- remove the dead `SAVE_STALE_LEFT` alias.
