# QA Review — T036: Reuse planner

Run: RUN-2026-12-01-T036-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test pass (1399 passed, 41 skipped, 3 deselected). No blocking issue. One Medium non-blocking defect in the search bound, three Low items.

## Acceptance Criteria Review

- AT-024 enabled: all nine skip markers are removed from `tests/acceptance/test_f23_reuse_planning.py` and nothing else in it changed (diff checked). `acceptance.toml` has AT-024 `enabled = true`. They pass in the full run.
- AT-003, AT-004, AT-008 still pass. `git diff base..HEAD -- tests/acceptance/test_f04_shared_ingredients.py` is empty, so Build's restore is identical to base. No other earlier acceptance file was touched.
- `resolve`: matches the plan (canonical name or key, weight 2 if any perishable, staple dropped by key or canonical name, empty labels give keys at weight 1). Covered by `test_ingredients_resolve.py`.
- `reuse_score`: sum of (k-1)*weight, recipes counted per slot. Covered by `test_reuse.py`.
- Planner objective (empties, then reuse, then seeded order): implemented in `_Search.run` and `_not_better`. Unit and acceptance examples pass.
- Budgets (200 000 nodes, 5 s, injectable clock) and `exhaustive` are unchanged. The performance tests pass.
- Plan page figures use resolved names in `services/planning.py` `get()`. Insights signatures are unchanged and "to buy" still counts distinct names.
- The f04 docstring reword was in the plan but was dropped, because earlier acceptance files must not change. The file is identical to base. This is a spec question, not a defect, and is recorded below.
- `factory/validate all`: pass.

No UI change is in scope, so no screens check was needed. No `.github/workflows` change.

## Correctness Pass Findings

1. `planner.py:247` (`totals` from each recipe's own weights versus the global per-name weight in `_gain`): **Confirmed**, Medium, non-blocking. `_library` computes `totals = sum(recipe.values())` from per-recipe `resolve` output. `weight` and `_gain` use the library-wide max from `name_weights`. When two keys share a canonical name but differ in perishability (for example `baby spinach` not perishable and `spinach` perishable), a recipe's gain can exceed its total. That makes `slot_bound` inadmissible, so `_not_better` can prune the best plan while `exhaustive=True`. It is not blocking because it needs inconsistent perishable labels across keys of one canonical name, and the result is a slightly lower-reuse plan, not an acceptance failure. The fix is one line: compute `totals` from the global weights, `sum(weights[n] for n in recipe)`.
2. `ingredients.py:77` (canonical names normalised only by case and whitespace): **Confirmed as a nit**, Low, non-blocking. `Olive Oil.` would not match the staple `olive oil`. This is deliberate in the plan's decisions, and the labels come from a strictly parsed classifier. The second half of the claim is **rejected**: a staple canonical name drops every key that maps to it, because the check is `name in staples`.
3. `planning.py:277` (the page recomputes resolved names from current labels): **Rejected as a defect**, Low. This is the plan's design. Page figures and the planner share `resolve`, and the page should reflect the current labels. It is recorded as a known behaviour.
4. `planner.py:225` (`reuse_score` not called in `src`): **Confirmed as a nit**, Low, non-blocking. `reuse_score` is production-unused and is called only by tests and the `plan_meals` docstring. It is the specified shared scorer, and the plan page figures still come from `insights`. The plan promised the planner and page would agree through one scorer, so the dead function is a small deviation. `PlanOutcome.distinct` to `reuse` is the planned rename, and no `.distinct` remains in `src`.

## Issues

Blocking: none.

Non-blocking:

1. Medium: `domain/planner.py` `_library`: `totals` use per-recipe weights while gains use global weights, so the branch-and-bound upper bound can be too low and prune the optimum (finding 1). It does not block because it is an edge case (inconsistent perishable labels for one canonical name) and not normal use.
2. Low: `reuse_score` is not used in `src`; the planner keeps its own running gain. A property test in `test_planner_reuse.py` ties them together (`outcome.reuse == reuse_score`), so drift is caught. It does not block because behaviour is consistent.
3. Low: canonical names are not stripped of trailing punctuation (finding 2).
4. Low, spec question: the plan said to reword two docstrings in `test_f04_shared_ingredients.py`. They still quote distinct counts. Leaving the file unchanged is correct under the contract rule, since an active earlier acceptance file must not change. This is recorded as a spec question and not sent back to Build.

## Test Coverage Review

- Each criterion has a failing-without-change test: unit (`test_ingredients_resolve`, `test_reuse`, `test_planner_reuse`, updated `test_planner*`), integration (`test_reuse_planning`, `test_plan_routes`) and acceptance F23.
- Changes to older non-acceptance tests (`test_planner.py`, `test_planner_leftovers.py`, `test_plan_routes.py`) encode the new objective and keep their intent, as the build notes describe.
- Gap: no test covers the Medium issue above (same canonical name, mixed perishability, bound pruning). A follow-up should add one.

## Follow-ups

Candidate task: "Planner bound uses global weights". Compute `totals` from the library-wide weights in `_library`. Add a unit test with `baby spinach` and `spinach` mapped to one canonical name, mixed perishability, asserting the optimum with `exhaustive=True`. Optionally normalise trailing punctuation in canonical names. T037 or T038 could pick it up.
