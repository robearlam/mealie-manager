# QA Review — T038: Suggestion swaps and canonical figures

Run: RUN-2026-12-02-T038-QA

## Verdict

Pass With Minor Issues

No blocking issue. I reran `factory/validate all` on HEAD: lint, typecheck and test pass (1448 passed, 18 skipped for contract without `MEALIE_TEST_URL`, 3 deselected). `factory-verify headings qa-review.md` gave the five headings used here, and I added Follow-ups.

## Acceptance Criteria Review

- AT-025 (5 tests) and AT-028 (9 tests) are enabled. The diff of both files removes only the `@pytest.mark.skip` lines and the then-unused `import pytest`. `acceptance.toml` flips both to `enabled = true`. They pass in the full run.
- Swap placement (`domain/suggestions.py::place`): allowed cooked slots are scored by `reuse_score` with the slot's recipe replaced. Weights come from `name_weights` over every resolved recipe plus the suggestion. The best slot wins only if `best > current`, and `>` keeps the earlier slot on ties. Otherwise it returns `_NOWHERE`. Done.
- Fill first: the first allowed empty slot whose meal the suggestion fits is filled before any swap. Done.
- Not-a-meal and fits-no-plan-meal suggestions are dropped in `SuggestionService._fit`. A suggestion with no provider or a failed classification gets every meal. Done, with the edge case in Issue 1.
- Shared logic: `place` uses `reuse.name_weights` and `reuse_score`. `_start` and `_fit` use `ingredients.resolve` with the stored labels. Done.
- Summary bar, chips and saving text: no code change was needed, since `PlanService.get` already resolves names. The mixed classified/unclassified consistency unit test was added in `tests/unit/test_suggestions.py`. AT-025 examples 3 to 5 cover it end to end.
- Labels only: `classify_suggestion` stores only ingredient labels. The meal fit stays in memory. AT-028 covers the hostile reply and cache survival after provider removal.
- AT-010 to AT-018 files: not touched by the diff (the acceptance diff covers only F24 and F27). They pass in the full run, including `test_f17_extra_option_shows_no_change`.
- Performance test: passes in the full run.
- No `.github/` change in the diff stat. No template, CSS, route or migration change, so I did not run `factory/validate screens`. The task changes no markup, and the plan says to verify by read-through.

## Correctness Pass Findings

1. `suggestion.py:311`, old drop rule removed, so an unplaceable zero-overlap suggestion is stored as an unplaced card: **Rejected as a defect. This is a spec question and is resolved in favour of the plan.** AT-025 example 2 and C5b require a no-gain suggestion to stay as an extra option (`none`, "no change to the shopping list"). The plan records the removal as a decision, and `suggestion_count` bounds the number shown. The PRD has no rule that drops suggestions for sharing nothing. Non-blocking. I appended the resolution to `factory/decisions.md`.
2. `classification.py:105`, a reply that omits the `web` id returns None, so the suggestion fits every meal: **Confirmed as an edge case, Low or Medium, non-blocking.** `parse_recipe_labels` silently drops missing ids, so an omitted entry and an `LlmError` look the same to the caller. The plan decided that an unclassifiable suggestion fits every meal and that classification must never block. Library recipes the model omits behave the same way. It does not break an AC in normal use. A strict "omitted means unknown, so drop" rule would contradict that decision.
3. `classification.py:99`, ingredient classification runs before the meal-fit drop, and only `LlmError` is caught around the upsert and commit: **Confirmed as a nit, non-blocking.**
   - Warming the ingredient cache for a suggestion that is later dropped is the plan's stated choice ("keeps the labels cache warm").
   - A DB error propagating out of `upsert_ingredients` follows the existing `_run` pattern. It is not a regression.
4. `domain/suggestions.py:96`, `name_weights` over the whole library on each placement: **Rejected.** ADR-012 and the plan fix one weight per name across the library so that the planner, insights and swap scoring agree. The cost is O(library) per placement, and the performance test passes. The plan notes this as an intended consequence.
5. `suggestion.py:359`, `_fit` ignores locked, claimed and no-repeat constraints that `place` applies later, so a suggestion can pass `_fit` and then be unplaced: **Confirmed, but it is intended and non-blocking.** `_fit` decides only whether the suggestion is a meal at all. An unplaced suggestion is the extra-option outcome that AT-025 requires. It is the same case as finding 1.

## Issues

Blocking: none.

Non-blocking:

1. Low or Medium: when the classifier reply omits the `web` id, the suggestion is treated as classified-failed and fits every meal (finding 2). It does not block because the plan decided that unclassifiable means fits-all, and the case needs a malformed reply.
2. Low: ingredient classification and its commit run before the meal-fit drop, so a dropped suggestion still costs up to two LLM calls. The upsert and commit catch only `LlmError` (finding 3). It does not block because the cache warm-up is planned and the DB-error path matches `_run`.
3. Low: one classification request per scraped suggestion, not batched. This is a plan risk, accepted at default counts. It does not block.
4. Low: the classify request id is the constant `web`. `FakeClassifier` matches by name, so there is no collision today. It does not block.
5. Spec question (non-blocking): AT-025 example 2 versus the old F06 drop rule. Resolved in the plan's favour and recorded in `factory/decisions.md`.

## Test Coverage Review

- `tests/unit/test_suggestions.py`: rewritten to the reuse rule. It covers the swap target, strictly higher, ties to the earlier slot, the meal-fit filter, locked slots, fill before swap, and perishable weights changing the winner, plus the mixed-plan consistency test. These would fail under the old count rule.
- `tests/integration/test_suggestion_service.py`: the no-overlap test now expects an extra option. New cases cover not-a-meal dropped, fits-no-plan-meal dropped, classification failure, one request per suggestion, and no request without a provider.
- `tests/integration/test_classification_service.py`: `classify_suggestion` cases, including labels only and no provider.
- AT-025 and AT-028 drive the whole route stack.
- Gaps: no test for a reply that omits the `web` id (Issue 1), and none for a DB error during the label upsert (Issue 2).

## Follow-ups

Candidate task: "Suggestion classification hardening". Three parts:
- Decide and test the behaviour when the classifier omits the suggestion's id, and add a test for it.
- Classify ingredient labels only after the meal-fit check passes, and roll back the session on a DB error in `classify_suggestion`.
- Batch suggestion classification into one request per discovery.
