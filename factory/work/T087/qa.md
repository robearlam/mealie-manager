# QA Review — T087: Reach the most preference points on plans with leftovers

Task: T087
Run: RUN-2026-12-29-T087-QA-REV2-2
Date: 2026-12-29
Base: d56de615d529ca262c79d036a8fff1e4533ca903 (head 17c8eea)

## Verdict

Pass With Minor Issues

The seven criteria are met and `factory/validate all` passes. The previous blocking issue (a shortage
in one meal costing points in another) is fixed, and both of its scenarios are now tests. Four
non-blocking issues remain, all in the order in which a budget-stopped search tries recipes.

The four correctness findings were not run, because QA may not run ad hoc code or add tests. They
were resolved by reading the code.

## Acceptance Criteria Review

Criteria are numbered as in the plan, which covers the task's five.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | 14 same-meal dinners, 2-point recipes: 28 points, 0 empty | Met | `test_14_dinners_with_leftovers_reach_the_most_preference_points[2-2-28]` passes. The failure on the old code rests on the first build's record. |
| 2 | Serves-4 worth 4, serves-2 worth 3: 43 points | Met | Same test, `[4-3-43]`, passes. The failure on the old code rests on the first build's record. |
| 3 | Complete searches with points match brute force, longer leftover cases included | Met | The 3000-case test is unedited and the 600 longer cases pass. The new order sorts candidates and drops none. |
| 4 | No points: same slots, reuse and node count as before | Met | Without points `self.bound` is None, so `claims` is false and the outlook is `(False, 0)`. The key reduces to (avoided, -gain), after the same shuffle. |
| 5 | Nothing can claim: bound values unchanged | Met | `test_bound_uses_plain_cooks_at_full_points` and the unedited cap test pass. `upper()` was not changed by the last pass. |
| 6 | 500-recipe performance tests pass | Met | All pass in my run. |
| 7 | AT-076, AT-077 and `factory/validate all` pass, no acceptance test edited | Met | My run: PASS 3/3, 2237 passed, 61 skipped, 12 deselected. No file under `tests/acceptance/` or `tests/fakes/` changed. |

The task names no mockup, so no screen comparison applies. The diff touches nothing under `.github/`.

Previous round:

- **Issue 1 (blocking):** fixed. `_fewer_empties` puts a claim first only if every meal set with the
  largest shortage includes the target's meal. The two new tests assert (11, 28) and (14, 40). The
  build record says both failed on the old code with QA's traced totals.
- **Issue 2 (`earnable` ignored the window):** fixed. `_best_points` counts only recipes allowed on
  the target's date, with a unit test.
- **Edited unit test:** `test_bound_outlook_reports_a_short_target_meal_and_what_the_target_could_earn`
  now sets `last_cook` when it uses the recipe, as the search does. Its assertions are unchanged.

## Correctness Pass Findings

| Finding | Resolution | Compared with the base commit |
|---|---|---|
| 1. `pointsbound.py:123`, the shortage check counts the cook being placed | The miscount is confirmed. The empty slot it predicts was not reproduced by trace. Non-blocking (issue 1). | No worse result found. |
| 2. `pointsbound.py:127`, a claim is postponed only to slots feeding the same target | Confirmed. In same-meal mode the rule never applies. Non-blocking (issue 2). | Can give fewer points, in a narrow case. |
| 3. `pointsbound.py:163`, `_best_points` ignores the avoid set | Confirmed for `earnable` and `_claim_cost`. The empty lunch is rejected: a claiming recipe at risk sorts ahead of avoidance, so the later slot still claims, with the avoided recipe. Non-blocking (issue 3). | Not worse: an avoided recipe is used only to fill a slot. |
| 4. `planner.py:253`, `_outlook` runs when no candidate can claim | Confirmed. Non-blocking (issue 4). | Extra work per node that the base commit did not do. |

## Issues

| # | Severity | Blocking | Issue |
|---|---|---|---|
| 1 | Medium | No | `src/mealie_manager/domain/pointsbound.py:123`: the shortage check counts the recipe about to be cooked, so it can be one short and the last claim needed is not put first. |
| 2 | Low | No | `pointsbound.py:127`: a claim is left to a later slot only when that slot feeds the same target. |
| 3 | Low | No | `pointsbound.py:163`: `earnable` and the claim cost include avoided recipes on Regenerate. |
| 4 | Low | No | `src/mealie_manager/domain/planner.py:253`: the outlook and the second bound are computed when no candidate can claim. |

### Why they do not block

- **Issue 1:** a claiming recipe that is not put first is sorted after the plain recipes worth more.
  It is then cooked once they are used up. In next-day-lunch and same-meal modes every slot before the
  last day has a target, so that cook normally claims anyway. When it falls on the last day, the
  slot that could have claimed is only a few levels back, which the search reaches within its budget.
  The four-slot example in the finding is searched completely, so it ends with the best plan. I found
  no case that leaves a slot empty, but this is an argument from the code, not a run. The count was
  the same in the previous head.
- **Issue 2:** it needs exactly one claim, a claimer today worth less than the plain recipes, and a
  better claimer that the no-repeat window releases later in the plan. No slot is emptied.
- **Issue 3:** it changes only the order tried. Fewest empty slots still ranks above avoidance.
- **Issue 4:** the cost is time only, and the 500-recipe tests pass.

### Follow-ups

One candidate task, "Tidy the leftover claim order":

- leave the recipe about to be cooked out of the shortage count and `earnable` (issue 1);
- consider later slots feeding any target that would reduce the empty slots (issue 2);
- ignore avoided recipes in `earnable` and the claim cost (issue 3);
- skip the outlook and the second bound when no free recipe can claim, and compare nodes searched in
  5 s before and after (issue 4).

## Test Coverage Review

- Criteria 1 and 2 have deterministic tests on the points reached, limited by nodes and not by time.
- Each scenario that blocked an earlier round has a budget-limited test. The short-window test asserts
  only the empty slots, not the points.
- **Gap (issue 1):** no budget-limited test has exactly one recipe too few for the slots it can fill.
- The brute-force cases cannot show issues 1 to 3, because a complete search finds the best plan
  whatever the candidate order.
- The rule that leaves a claim to a cheaper later slot is tested only through `plan_meals`.
- No acceptance test was added or changed, and no test defines its own stand-in of an internal
  interface.
- Not run: contract tests (`MEALIE_TEST_URL` is not set). No criterion depends on them.
