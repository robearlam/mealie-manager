# QA Review — T087: Reach the most preference points on plans with leftovers

Task: T087
Run: RUN-2026-12-29-T087-QA-3
Date: 2026-12-29
Base: d56de615d529ca262c79d036a8fff1e4533ca903 (head 081ea71)

## Verdict

Issues Found

The seven criteria are met, `factory/validate all` passes, and both round 2 scenarios are fixed with
tests. One blocking regression against the base commit remains. When one meal has too few recipes,
the whole-plan shortage check makes another meal give up points for leftovers it does not need, and
no fewer slots are empty. It happens with the default no-repeat window and both leftover modes, in
libraries with fewer recipes than the plan has slots.

I found it by tracing the code from correctness finding 1. I did not run it, because QA may not run
ad hoc code or add tests. The fix should start with a failing test.

## Acceptance Criteria Review

Criteria are numbered as in the plan, which covers the task's five.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | 14 same-meal dinners, 2-point recipes: 28 points, 0 empty | Met | `test_14_dinners_with_leftovers_reach_the_most_preference_points[2-2-28]` passes. The failure on the old code rests on the first build's record. |
| 2 | Serves-4 worth 4, serves-2 worth 3: 43 points | Met | Same test, `[4-3-43]`, passes. The failure on the old code rests on the first build's record. |
| 3 | Complete searches with points match brute force, longer leftover cases included | Met | The 3000-case test is unedited and the 600 longer cases pass. `upper()` is unchanged since round 1. The new order only sorts candidates and drops none. |
| 4 | No points: same slots, reuse and node count as before | Met | Without points `self.bound` is None, so there is no target, `claims` is false and the outlook is `(False, 0)`. The key reduces to (avoided, -gain), after the same shuffle. |
| 5 | Nothing can claim: bound values unchanged | Met | `test_bound_uses_plain_cooks_at_full_points` and the unedited cap test pass. |
| 6 | 500-recipe performance tests pass | Met | All pass in my run. |
| 7 | AT-076, AT-077 and `factory/validate all` pass, no acceptance test edited | Met | My run: PASS 3/3, 2234 passed, 61 skipped, 12 deselected. The diff touches four files, none under `tests/acceptance/`. |

The task names no mockup, so no screen comparison applies. `.github/` is unchanged.

Round 2 issues:

- **Issue 1 (breakfasts losing points):** fixed. `target_outlook` leaves the claim to a later slot
  with a lower cost. The new test asserts (1, 56).
- **Issue 2 (window shorter than the plan):** fixed. `_too_few_cooks` counts from each recipe's last
  cook so far. The new test asserts 0 empty slots.
- The build record says both tests failed on baf7703.

## Correctness Pass Findings

| Finding | Resolution | Compared with the base commit |
|---|---|---|
| 1. `pointsbound.py:126`, slots that can never be cooked count as a shortage | Confirmed by trace, blocking (issue 1). It is wider than reported: any meal short of recipes can trigger it, in both leftover modes. | Worse: fewer points, same empty slots. |
| 2. `pointsbound.py:144`, `_claim_cost` ignores avoidance | Confirmed as a limitation, non-blocking (issue 3). | Not worse in the reported case. The base commit never defers a claim. Where the later slot has a recipe that is not avoided, it cooks that and leaves the target empty, which ranks lower. Where it has none, it uses an avoided recipe too. |
| 3. `pointsbound.py:125`, the count includes the recipe about to be cooked | Rejected for the reported case. With 13 recipes for 14 dinners, every recipe is cooked unless one claims. So if any recipe can make leftovers, it is cooked before the last day and fills the missing slot, without backtracking. | Same. |
| 4. `pointsbound.py:123`, `earnable` ignores the no-repeat window | Confirmed by trace, non-blocking (issue 2). | Can be worse when the window is shorter than the plan: 41 points against 45 in the example below. |
| 5. `pointsbound.py:133`, extra work per node | Accepted, non-blocking (issue 4). | Fewer nodes in 5 s is likely, but not measured. The count stops as soon as there are enough cooks, so it is cheap on large libraries. The 500-recipe tests pass. |

## Issues

| # | Severity | Blocking | Issue |
|---|---|---|---|
| 1 | High | **Yes** | `src/mealie_manager/domain/pointsbound.py:126`: the whole-plan shortage check counts shortages that the claimed slot cannot relieve, so claiming cooks go first and points are lost for nothing. |
| 2 | Medium | No | `pointsbound.py:122-123`: `earnable` counts recipes that the no-repeat window does not allow on the target's date. |
| 3 | Low | No | `pointsbound.py:144`: `_claim_cost` compares points only, so a claim can be left to a later slot whose claiming recipes are all avoided. |
| 4 | Low | No | `pointsbound.py:113-175`: `upper()` runs twice per node when a target is open, and the shortage check walks recipes and slots. |

### Issue 1 (blocking): a shortage in one meal costs points in another

`_too_few_cooks(ahead)` compares all cooks left with all open slots. If breakfast has too few recipes,
it reports a shortage even when dinner has plenty. Dinner leftovers cannot fill a breakfast, so
claiming saves no slot.

**Scenario.** 14 days of breakfast and dinner, 2 people, `same_meal`, the default 14-day no-repeat
window, one preference ticked.

- Breakfast: 3 breakfast-only recipes serving 2, worth 0 points.
- Dinner: 20 dinner-only recipes, 14 serving 2 worth 2 points and 6 serving 4 worth 0.

**Trace.**

- **Base commit:** dinners sort by points, so the 14 two-point recipes fill the 14 dinners. That is
  28 points, the maximum, with 11 empty breakfasts.
- **Now, day 1 dinner:** 26 open slots ahead and 22 cooks left, so `claim_now` is true. A 0-point
  recipe goes first and takes the day 2 dinner as leftovers.
- **Now, day 3 dinner:** 22 open slots and 19 cooks, so the same happens again.
- **Now, day 5 dinner:** 18 open slots and 18 cooks, so the check turns false. Days 5 to 14 earn 2 each.
- **Result:** the first dive gives 20 points, with the same 11 empty breakfasts.
- **Recovery is unlikely.** The search changes the last slots first, and it would have to finish
  everything after day 3 before trying another dinner there.

**The reported case.** 14 days of three meals, `next_day_lunch`, no breakfast recipe, and 30 recipes
suiting lunch and dinner (20 serving 2 worth 2 points, 10 serving 4 worth 0). By the same trace, the
base commit reaches 40 points and the first dive now gives 36. Both leave the 14 breakfasts empty.

**Why it blocks.** It is the same kind of regression as round 2 issue 1: points the base commit
reached are lost, and no slot is saved. Few breakfast recipes in a small library is normal use, and
the settings are the defaults.

**Limits.** It needs fewer recipes in total than open slots, enough recipes for the target's own meal,
and claiming recipes that earn less than the others. Large libraries are not affected.

**What a fix needs.** Put a claim first only when leftovers in the target slot would leave fewer slots
empty overall. The whole-plan check is still needed where meals share recipes, for example 20 recipes
suiting both lunch and dinner for 28 slots. One way, with at most three meals:

- For each set of meals, take the open slots minus the cooks that suit any meal in the set.
- The claim helps only if the largest such shortage is above zero and every set that reaches it
  includes the target's meal.

First add budget-limited tests for both scenarios, asserting (empties, points) of (11, 28) and
(14, 40), and confirm that they fail on 081ea71. If one does not fail, re-examine this issue. Keep the
existing budget-limited totals and the no-points path.

### Issue 2 (non-blocking): leftovers are overcharged under a short window

**Example.** 14 days of lunch and dinner, `next_day_lunch`, `no_repeat_days=7`. Lunch has one 3-point
recipe and 20 worth 0, all lunch-only and serving 2. Dinner has 100 recipes serving 4 worth 3 and 100
serving 2 worth 2.

- The 3-point lunch counts as two cooks, so after day 1 it is still charged against every claim until
  day 8, although it is not allowed before then.
- Dinners on days 1 to 6 therefore take 2-point recipes. The first dive gives 41 points; the base
  commit gives 45.

**Why it does not block.** It needs a non-default window shorter than the plan, very few high-point
lunch recipes, and claiming dinners that earn more than the others. The loss is small, and the plan
accepts that a search stopped by its budget can fall short on mixed libraries. The fix is small
(count only recipes allowed on the target's date), so it is worth doing with issue 1.

### Why the others do not block

- **Issue 3:** it affects only the search order, and the result is no worse than on the base commit.
- **Issue 4:** the plan lists this risk, and the performance tests pass.

### Follow-ups

One candidate task, "Cheaper points bound": skip the second `upper()` call when no candidate can
claim, precompute the per-slot meal and target data, and compare nodes searched in 5 s before and
after. Include issue 3, and issue 2 if it is not fixed with issue 1.

## Test Coverage Review

- Criteria 1 and 2 have deterministic tests on the points reached, limited by nodes and not by time.
- Both round 2 scenarios now have budget-limited tests. The short-window test asserts only the empty
  slots, not the points, so it would not show issue 2.
- **Gap (issue 1):** no budget-limited test has one meal short of recipes while the leftovers' own meal
  has enough.
- The brute-force cases cannot show issues 1 to 3, because a complete search finds the best plan
  whatever the candidate order.
- `target_outlook` has direct unit tests for shortage and earnings. The rule that leaves a claim to a
  cheaper later slot is tested only through `plan_meals`.
- No acceptance test was added or changed, and no test defines its own stand-in of an internal
  interface.
- Not run: contract tests (`MEALIE_TEST_URL` is not set). No criterion depends on them.
