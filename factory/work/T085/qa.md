# QA Review — T085: Give recipes levels from the AI, including cost

Task: T085
Run: RUN-2026-12-28-T085-QA
Date: 2026-12-28

## Verdict

Pass With Minor Issues

## Acceptance Criteria Review

Reviewed `git diff 46a0a5a..HEAD` (commit 3654682). Numbers follow the plan.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| AT-080 | Enabled by removing skip markers only, and passes | Met | The diff of `test_f79_ai_levels.py` removes nine marker lines and nothing else; `acceptance.toml` has it enabled; passes in the suite |
| 1 | Same name and arguments, returns `dict[str, RecipeLabels]`, one request per batch | Met | `clients/llm/base.py` protocol and mixin; `_recipe_batch` makes one call |
| 2 | The request states the calorie and protein ranges and what cost means, and asks for the three levels, for all adapters | Met | `build_recipe_classification_prompt` builds the numbers from `domain/levels.py` and shows all three keys in the reply shape; one new respx test per adapter |
| 3 | A bad or missing level is not known and the rest is kept; bad `meals` drops the entry | Met | `_from_ai` checks the type, then the exact word; parser tests cover missing, "very low", "Low", 1, null, list, and bad meals |
| 4 | Pending when either row is missing or stale; an all-null row is done | Met | `_pending`; service tests for a missing levels row and an all-null row; AT-080 covers the upgraded and the changed recipe |
| 5 | Both rows committed together; a failed batch writes nothing; current meal fit stays | Met | `_recipe_batch` upserts both, then commits once; failed-run and cut-off tests |
| 6 | Levels purged with removed recipes; not read without a provider with a model | Met | `delete_missing_recipes` deletes `recipe_ai_levels`; `labels()` returns empty without a model; both tested |
| 7 | Mealie wins per measure; merged levels drive points, swap order, chips and figures | Met | `merge_levels` and `with_ai_levels`, applied in `_generate` (make and regenerate), `get` and `_allowed`; unit, swap-order and AT-080 tests |
| 8 | `FakeClassifier.levels`; an unscripted level is left out | Met | `tests/fakes/fake_llm.py`; new unit test |
| 9 | The smoke test expects all three levels | Met by reading; not run | `test_llm_providers.py` asserts all three are known. It makes live, billed calls, so real replies are unverified |
| 10 | Earlier tests unedited apart from the listed rewraps; `factory/validate all` passes | Met, with one flaky run | The test diff holds only the `RecipeLabels` rewraps, one annotation and additions; no assertion removed or loosened. See below |

Validation in this run:

- `factory/validate all`: lint and typecheck passed; tests had 2216 passed, 1 failed, 61 skipped.
  The failure was in `tests/browser/test_plan_layout.py` (Issue 3).
- `factory/validate test`, run again: 2217 passed, 61 skipped, 12 deselected.
- The browser tests on their own: 35 passed.

Not run: the live smoke tests, and the contract tests (`MEALIE_TEST_URL` not set). No acceptance
criterion other than the live half of criterion 9 depends on them. The task names no mockup, so
there was no screen comparison. `.github/` is not changed.

## Correctness Pass Findings

1. `domain/levels.py:97`, "Low" or " high" stored as not known and not asked again. The behaviour
   is as described, but it is what was decided: plan criteria 3 and 4, ADR-029 ("a row of unknown
   levels counts as done") and the T085 Plan decision on exact lower-case words. Spec question, not
   a defect (Issue 1).
2. `services/classification.py:248`, the failure notice after a failed levels backfill. Confirmed
   by reading: `recipes_failed` is true while the current meal fit stays in the result. The wording
   is the PRD's exact message and keeping the meal fit is required by ADR-029. Spec question, not a
   defect (Issue 2).

## Issues

None is blocking.

1. **Low, spec question.** A level word in another case or with spaces is stored as not known until
   the recipe changes in Mealie. Such a recipe gets no chip from the AI and scores as not known.
   Does not block: it follows the plan and the decision log. Resolution logged.
2. **Low, spec question.** After the upgrade, if the levels backfill fails, the plan says
   "they can fill any meal for now" although recipes with a current meal fit are still limited to
   their meals. Does not block: the plan is correct, and only the fixed wording overstates the
   failure. Resolution logged.
3. **Low, test reliability.** `test_level_chips_and_figures_fit_a_phone_in_light_and_dark`
   (`tests/browser/test_plan_layout.py:36`, added by T084) failed once in the full suite: the plan
   grid was not visible in time and the run overlay still showed every step as waiting. It passed
   on its own and in the next full run. Does not block: the page had not reached the classification
   step that this task changes, so there is no sign the task caused it.

## Test Coverage Review

Every criterion has a test that would fail without the change, apart from the live smoke check,
which was not run. The new swap-order test fails without the merge in `plan_editing._allowed`,
since name order would put "Apple" first. The service tests cover the upgrade case, the all-null
row, a failed batch, a split batch, purging and the no-model case.

Small gap (Low): the adapter tests check the thresholds and the cost wording in the request, but
not the `calorie`, `protein` and `cost` keys of the reply shape. The reply is canned, so removing
the keys from the prompt would not fail them. The code does include them.

## Follow-ups

Candidate follow-up task, "Steady the level-chips browser test and tighten the prompt test":

- Make `test_level_chips_and_figures_fit_a_phone_in_light_and_dark` wait long enough for the
  background plan run under full-suite load (Issue 3).
- Assert the three reply-shape keys in the recipe prompt tests.

Issues 1 and 2 would each need a spec change first, so they are not part of it.
