# QA Review — T035: Meal fit

Run: RUN-2026-12-01-T035-QA-2 (second round, full re-review of base..HEAD including commit 8f2daee). Base commit 716084474537391032d21f4401a5410ee67a3b04.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced at HEAD: lint PASS, typecheck PASS, test PASS (1324 passed, 73 skipped, 3 deselected). No blocking issue found. The contract tests did not run (no `MEALIE_TEST_URL`).

## Acceptance Criteria Review

- AT-023 enabled and passing: met. The seven skip markers are removed and `acceptance.toml` is flipped. One test setup gained two recipes (Issues 5); the assertion is unchanged.
- AT-002, AT-004 and AT-008 unchanged and passing: met. They are in the green full run and their files are not in the diff.
- Leftover slot ignores the target meal: met. `test_leftover_slot_ignores_the_target_meal` in `tests/unit/test_planner_mealfit.py`.
- `factory/validate all` passes: met, reproduced.
- Plan criterion 2 (client reads tags and categories, merged, lower-cased, malformed-safe): met in code with unit tests. The plan names the Mealie field `categories`, but real Mealie v2 names it `recipeCategory`. Commit 8f2daee corrected `_tag_names` to read `tags` and `recipeCategory`, which matches Mealie's recipe schema (a list of `{id, name, slug}` objects). I checked this against the code and tests only, with no live Mealie, so it is correct by schema knowledge and not run against a server. `plan.md` still says `categories`, a stale wording that is harmless.
- Plan criterion 3 (FakeMealie support, contract test): `FakeMealie` now emits `recipeCategory` in list and detail JSON, matching real Mealie, and its `categories` argument feeds that field. The contract test creates a category through `/api/organizers/categories`, assigns it to `recipeCategory`, and asserts the merged set. It could not run here, so the contract part is unverified. The contract test tolerates a list endpoint that omits the recipe (`listed is None or ...`), which is a deliberately loose check on the list.
- Plan criterion 4 (cache stores sorted tags on refresh and `add`; `cached()` exposes them): met, with integration tests.
- Plan criteria 5 to 9 (`domain/mealfit.py` precedence, planner filter, empty slot, options and swap enforcement): met. A forced swap POST for a non-fitting recipe is refused (see finding 3).
- Plan criterion 10 (no provider: stored labels not read, tags still apply): met. `labels()` returns an empty result when unlinked.
- Plan criterion 11 (performance): the 500-recipe test is in the green run.
- Screens: no mockup named and no UI change.
- CI: `.github/` is not touched.
- Earlier acceptance tests: the only acceptance file touched is this task's own `test_f22_meal_fit.py`.

## Correctness Pass Findings

1. `library.py:49`, cache rows from before the tags column never get tags. Confirmed as real, not blocking. The plan records a no-backfill decision, and T035 adds the feature. Nothing that worked before breaks, because affected recipes behave as untagged, which is the old behaviour. It is a spec question. Recorded in `factory/decisions.md`. It matters for upgraded installs, so it is the lead follow-up.
2. `suggestion.py:202`, `SuggestionService` builds `PlanEditService` without classification. Confirmed and intended. The plan says `SuggestionService` keeps tags only and that suggestion meal fit belongs to T038. Spec question, non-blocking.
3. `plan_editing.py:82`, is the filter enforced in `swap()`? Rejected. `swap()` at line 113 picks the chosen recipe from `self._allowed(plan, slot)`, the same list that carries the meal-fit filter. A recipe that does not fit is never found and the swap returns `NOT_ALLOWED`. The integration test `test_options_and_forced_swap_follow_tags_and_meal` covers it.
4. `variety.py:63`, optional `meal` and `meal_fit` silently skip the filter. Confirmed as a design nit. The default is deliberate so existing callers and tests stay valid, and the only production caller passes both. Non-blocking, Low.
5. `classification.py:60`, `labels()` builds the full `_result` just to read `meal_fit`. Confirmed as an efficiency nit. It is a read of stored rows with no LLM call, once per options or swap request. The 500-recipe performance test covers planning, not this path. Non-blocking, Low.

## Issues

No blocking issues.

1. Medium, non-blocking: an upgraded install with an already-cached library ignores Mealie tags and categories (for example `Not a meal`) until each recipe is edited in Mealie. This follows the recorded no-backfill decision. A recipe's `RecipeSummary.tags` from the list endpoint is now parsed, so refresh could compare it to the cache and refetch detail when they differ.
2. Low, non-blocking: an approved web suggestion refused on meal fit gets the no-repeat wording, and `SuggestionService` ignores AI labels. This is out of scope and left to T038.
3. Low, non-blocking: `swap_options` accepts optional `meal` and `meal_fit` and skips the filter when either is missing (finding 4).
4. Low, non-blocking: `labels()` constructs the whole classification result for the meal-fit part (finding 5).
5. Low, non-blocking, spec question: the F22 untagged test gained two recipes (commit 900d972) because the original setup could not satisfy its assertion. The assertion is unchanged, so the contract is not weakened. Already recorded in `factory/decisions.md`. The PRD example should be corrected at the source.
6. Low, non-blocking: `plan.md` still names Mealie's `categories` field. The code and fake now use `recipeCategory`, which is right. Nothing to change in code.

Candidate follow-up task: make the cache pick up tag and category changes without a `dateUpdated` bump, by refetching detail when the list summary's tags differ from the cached tags. Run the contract test against a real Mealie (including the list assertion) to confirm the list carries tags. Wire classification into `SuggestionService` with a distinct "doesn't suit this meal" message (T038). Optionally add a cheaper `labels()` read.

## Test Coverage Review

Each criterion has a test that would fail without the change.

- `tests/unit/test_mealfit.py` covers every precedence case.
- `tests/unit/test_mealie_client_tags.py` covers merge, lower-casing, and null, non-list and malformed input for `tags` and `recipeCategory`. A body that only used the old `categories` key would give an empty set, so the fix is guarded.
- `tests/unit/test_planner_mealfit.py` covers meal filtering over seeds, never placing a not-a-meal recipe, the no-repeat interaction, leftovers, the budget cut-off and `swap_options`.
- `tests/integration/test_meal_fit.py` covers cache refresh, `add`, options and forced swap, an empty slot, and the unlink case.
- Acceptance F22 covers the PRD examples.

Not run: the contract test `test_tags_and_categories_read_back_merged_and_lower_cased` (needs `MEALIE_TEST_URL`). CI is the place where it runs, and it was the failure that led to commit 8f2daee. Criterion 3's contract part is not counted as passed here.
