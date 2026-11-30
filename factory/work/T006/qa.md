# T006 QA Review: Variety rule and planning settings

Run: RUN-2026-11-30-T006-QA. Base commit de5a5de, HEAD b3809e1.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint PASS, typecheck PASS, test PASS (426 passed, 44 skipped). No blocking issues. Two Low non-blocking issues.

Not run: the contract test `tests/contract/test_mealie_mealplans.py` (needs `MEALIE_TEST_URL`, skipped). Criterion 2's "contract test covers it" is only checked by reading. The request body used to create entries against real Mealie is unverified until that test runs.

## Acceptance Criteria Review

1. AT-008: met. The diff against `test_f12_variety.py` only deletes the nine skip lines and the now-unused `import pytest`. No assertion changed. `acceptance.toml` is set to `enabled = true`. All nine tests pass.
2. `MealieClient.mealplans`: met. The client, the `FakeMealie` handler, and the unit and contract tests are present. The contract test is unrun, as noted above.
3. History comes from Mealie only: met. `last_cooks` drops entries with `recipe_id is None`. `history_window` returns None for N <= 1, so no request is made. The integration tests assert this.
4. Boundary: met. `is_allowed` uses `day - last >= N`. The unit test and the route test cover the 12-01 allowed and 12-02 blocked case.
5. In-plan spacing: met. The planner stores `last_cook[index] = slot date` and restores it on backtrack. With N=0 any earlier cook blocks. A same-day, other-meal repeat gives 0 < N, so it is blocked.
6. Empty slots and minimisation: met. When `free` is empty the planner records an empty slot (`_step(depth, empties + 1, -1)`), and the search objective is unchanged.
7. T005 behaviour is unchanged: met. `free` is built in index order, and a seed-equivalence unit test covers seeds 0-5. The T005 tests are untouched and pass.
8. `POST /settings/planning`: met. It returns 200 with `Planning settings saved`. It returns 422 with `error-no_repeat_days` and `error-suggestion_count` carrying the exact messages. Nothing is stored on a 422, because `save` is only called after the form validates.
9. Settings page and staples: met. The planning partial shows the stored values. `parse_staples` normalises and de-duplicates. `PlanService.create` reads the stored `no_repeat_days` and staples.
10. Purity and login guard: met. `variety.py` and `planner.py` import only the standard library and `domain.*`. The route is on the guarded settings router.
11. `factory/validate all`: reproduced as PASS.

Design check: the code follows the plan's design (a single `last_cook` per recipe, keyword-only planner arguments, `PlanService` taking the client directly). The layering rules hold. The one recorded deviation is the Jinja context key `fields` instead of `values`, a harmless rename.

## Correctness Pass Findings

1. `planner.py:94`, N=0 and N=1 semantics: rejected as a defect. This is the specified behaviour.
   - Plan criterion 5 says "with N = 0 a recipe is cooked at most once per plan".
   - PRD F12 example: "no_repeat_days=0, a 5-dinner plan → still 5 different recipes".
   - ADR-006 gives the rule `x - last_cook >= N`. With N=1 that allows the next day and blocks the same day.
   - The plan's unit tests cover both cases: "N=0 with 5 slots, 3 recipes gives 2 empty and no repeat", and N=1 allowing consecutive days.
   - Leaving slots empty rather than reusing a recipe matches Goal and criterion 6 ("the app never repeats a recipe to fill a slot").
2. `forms.py:71`, `int(str(v).strip())` accepts `+5`, `1_0` and non-ASCII digits: confirmed but non-blocking, Low.
   - `_bounded_int` is pre-existing T003/T004 code, now shared with `PlanningForm`.
   - The input is still range-checked, and the value saved is a valid in-range integer.
   - Only a hand-crafted post reaches it, since the HTML input is `type="number"`. This is an edge case outside normal use.
3. `messages.py:32`, `NO_RECIPE_SLOT` sits under the new comment block: confirmed, Low, cosmetic. The comment now looks like it covers `NO_RECIPE_SLOT`.
4. `planning.py:77`, `_history` returns `{}` when the client is None: rejected.
   - `create` calls `self._library.refresh()` first, and that raises `MealieNotConnectedError` when there is no client. So `_history` never runs with `client=None` in the app.
   - The `None` default only keeps older constructor call sites working. It is a small robustness note at most, not a defect.

## Issues

1. Low, non-blocking: `_bounded_int` accepts `+5`, `1_0` and non-ASCII digits (finding 2). It does not break a criterion. Fixing it would change shared T004 behaviour, so it belongs in a follow-up.
2. Low, non-blocking: `NO_RECIPE_SLOT` sits under the "Planning settings (F12)" comment in `messages.py`. It is cosmetic.
3. Low, non-blocking (spec question, none of the findings contradicts a recorded decision): `PlanService(client=None)` silently skips history. It is unreachable today, because `create` raises first when there is no client. A required parameter would be tidier.

## Test Coverage Review

- Every criterion has tests that would fail without the change. The nine acceptance tests are enabled and cover F12. The unit tests cover `variety`, the planner (seed equivalence, spacing, N=0, N=1, same-day meals, all blocked, history blocking and minimising), the client, the fake, the form bounds and the staples parsing. The integration tests cover the settings route (guard, 200, 422 with nothing stored, HTMX partial, defaults, normalised staples) and the plan route (no history request for N=0 and N=1, the exact window request, the boundary, the Mealie failure re-render).
- The contract test for `mealplans` exists but is unrun here.
- Test contract: only the nine skip lines and an unused import changed in the acceptance file. No assertion of an active test was weakened.

## Follow-ups

Candidate follow-up task (all Low): make `_bounded_int` strict (ASCII digits only, optional sign rejected); move `NO_RECIPE_SLOT` above the F12 comment in `messages.py`; make `PlanService`'s `client` argument required.
