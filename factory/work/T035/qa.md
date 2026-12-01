# QA Review — T035: Meal fit

Run: RUN-2026-12-01-T035-QA. Base commit 716084474537391032d21f4401a5410ee67a3b04.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint PASS, typecheck PASS, test PASS (1324 passed, 73 skipped, 3 deselected). No blocking issue found.

## Acceptance Criteria Review

- AT-023 enabled and passing: met. The seven skip markers are removed and `acceptance.toml` is flipped. One test setup was also changed (see Issues 4); the assertion is unchanged.
- AT-002, AT-004 and AT-008 unchanged and passing: met. They run in the full suite and those files are not in the diff.
- Leftover slot ignores the target meal (unit test): met. `test_leftover_slot_ignores_the_target_meal` in `tests/unit/test_planner_mealfit.py` uses a breakfast-only source with both leftover modes. The planner filter applies only to the cooked-slot branch.
- `factory/validate all` passes: met, reproduced here.
- Plan criteria 2 to 4 (tags and categories merged, lower-cased and malformed-safe in `_tag_names`; FakeMealie support; cache stores sorted tags on refresh and `add`): met in code, with unit and integration tests. The contract test could not run (no `MEALIE_TEST_URL`), so criterion 3's contract part is unverified here.
- Plan criteria 5 to 9 (`domain/mealfit.py` precedence, planner filter, empty slot, options and swap enforcement): met. `test_options_and_forced_swap_follow_tags_and_meal` shows a forced POST gives 422 with the not-allowed text.
- Plan criterion 10 (no provider means stored labels are not read, tags still apply): met. `labels()` returns an empty result when unlinked, and `test_unlinking_the_provider_ignores_stored_labels_but_tags_still_apply` covers it.
- Plan criterion 11 (performance): the 500-recipe test is in the green full run.
- Screens: the task names no mockup and there is no UI change.
- CI: `.github/` is not touched.
- Earlier acceptance tests: the only acceptance file touched is `test_f22_meal_fit.py` (this task's own).

## Correctness Pass Findings

1. `swap()` refuses an approved web suggestion that doesn't fit the slot's meal and shows the repeat wording. Confirmed as real, not blocking. Suggestion meal fit is explicitly out of scope for T035 and the plan records it as deferred to T038. The recipe is still imported, and only placement and the message are affected. Spec question, recorded in `factory/decisions.md`.
2. `PlanEditService` is built without classification in `suggestion.py`. Confirmed and intended: the plan decision says `SuggestionService` keeps tags only until T038. Spec question, non-blocking.
3. Existing cache rows are never backfilled with tags. Confirmed. It follows the plan's recorded decision, and a fresh or edited recipe works. It is not blocking because it is a deliberate decision, so it is a spec question (see Issues 1).
4. Slots left empty with no explanation. Rejected: `NO_RECIPE_SLOT` ("No recipe — find more or leave empty") already renders for an empty slot, as required.
5. `RecipeSummary.tags` unused by the cache. Confirmed, a nit. The plan reads tags from detail deliberately. It is relevant to the backfill follow-up.
6. Exact tag matching. Partly rejected: matching is case-insensitive with inner whitespace collapsed, as specified. Plurals and hyphens are outside the PRD wording. Non-blocking.

## Issues

No blocking issues.

1. Medium, non-blocking: an upgraded install with an already-cached library ignores Mealie tags such as `Not a meal` until each recipe is edited. This follows the recorded no-backfill decision, so it is not a reason to send work back. It affects real upgrades, so it is worth fixing soon.
2. Low, non-blocking: an approved web suggestion refused on meal fit gets the no-repeat wording (`SUGGESTION_IMPORTED_REPEAT`). It is out of scope and covered by T038.
3. Low, non-blocking: `RecipeSummary.tags` is parsed but unused, and tag matching ignores plurals and hyphen variants. These are cleanups.
4. Low, non-blocking, spec question: the F22 untagged test gained two recipes (build commit 900d972). The original setup could not pass with or without this task (2 recipes for 4 cooked slots with a 14-day no-repeat window). The assertion and docstring are unchanged, so the contract is not weakened. Accepted and recorded in `factory/decisions.md`. The uncommitted edits to `factory/work/T035/plan.md` and `factory/decisions.md` are planner or QA record files and do not touch code.

Candidate follow-up task: make the cache pick up tag changes without a dateUpdated bump. Refetch detail when the list summary's tags differ from the cached tags. Confirm that real Mealie's list endpoint returns tags, and add a distinct "doesn't suit this meal" message for refused suggestion placement and wire classification into `SuggestionService` (the latter belongs to T038).

## Test Coverage Review

Each criterion has a test that would fail without the change.

- `tests/unit/test_mealfit.py` covers every precedence case.
- `tests/unit/test_mealie_client_tags.py` covers merge, lower-casing and malformed input.
- `tests/unit/test_planner_mealfit.py` covers meal filtering over seeds, never placing a not-a-meal recipe, no-repeat interaction, leftovers, the budget cut-off and `swap_options`.
- `tests/integration/test_meal_fit.py` covers cache refresh, `add`, options and forced swap, an empty slot, and the unlink case.
- Acceptance F22 covers the PRD examples.

Gap: the contract test for real Mealie tags was not run (it skips without `MEALIE_TEST_URL`). Not counted as passed.
