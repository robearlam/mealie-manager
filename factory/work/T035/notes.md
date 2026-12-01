# T035 notes

- Build: F22 untagged test had 2 recipes for 4 cooked slots (14-day no-repeat). Decision: add 2 recipes, keep assertion (commit 900d972). validate all green.
- Correctness pass (medium): 6 findings (3 important, 3 nit) passed to QA as carry-forwards. QA: 1-3 confirmed but non-blocking (deferred to T038 / plan's no-backfill decision), 4 rejected, 5-6 nits. Verdict Pass With Minor Issues.
- Not verified: contract test (needs MEALIE_TEST_URL).

## Follow-ups
- Refetch recipe detail on refresh when list tags differ from cached tags (backfill for upgraded caches); check real Mealie list returns tags.
- Distinct "doesn't suit this meal" message for refused suggestion placement; wire classification into SuggestionService (T038).
- Fix PRD F22 untagged example setup at source (needs 4 recipes for 4 slots).
- Uncommitted at QA start: factory/work/T035/plan.md, factory/decisions.md (planner edits).
