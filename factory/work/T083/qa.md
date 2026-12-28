# QA Review — T083 (RUN-2026-12-28-T083-QA)

## Verdict

Pass With Minor Issues

`factory/validate all` was re-run: 3/3 passed (ruff, mypy on 287 files, pytest 2136 passed, 93
skipped, 12 deselected). The nutrition contract test did not run (it needs `MEALIE_TEST_URL`), so
Mealie's `nutrition` shape is unproven until CI. No acceptance criterion of the task rests on it
alone. The task names no mockup, so there was no screen comparison.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| AT-076 and AT-077 enabled and passing | Met | Only the skip markers were removed from the F75 and F76 files; both are `enabled = true` in `acceptance.toml`; the suite passes. |
| With no preference, the same plan for a seed; earlier planner and acceptance tests unedited | Met | `planner.py`: with no points the bound is `None`, the sort key is `(avoided, -0, -gain)`, the shuffle is unchanged and pruning falls through to reuse, so the search matches the old one. No earlier acceptance file changed; earlier planner tests only gained tests or an import. The one edited old assertion is the tap-target count (10 to 13), which the three new checkboxes explain. |
| Unit tests for `domain/levels.py` | Met | `test_levels.py` covers 400/401/650/651 kcal, 25/24.9/10/9 g, `1,200 kcal`, values with no number, and points per level and source. |
| Brute-force comparison with points; 500-recipe performance with and without a preference | Met | `test_planner_points.py` compares 3000 cases; `test_planner_performance.py` adds two libraries with points, under 10 s. |
| Migration test for `0013`; earlier plans show no preferences | Met | `test_0013_keeps_data_and_adds_levels_and_preferences_empty`; the template omits the element for an empty list. |
| `factory/prd.md` has the new Out of Scope wording | Met | The one changed line matches PRD 014 C5 and the task scope word for word. |
| `factory/validate all` passes | Met | Re-run here. |

Task plan criteria beyond these were also checked against the code: the Preferences group and cost
hint, ticks surviving re-renders, storing and dropping `lower_cost`, the thresholds and points,
swap order, the shared one-off re-read and its failure path, levels on the imported recipe's cache
row, and that no nutrition figure is stored or written to Mealie. All hold. No `.github/` change.

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | `planner.py`: a recipe that claims a leftover slot ranks the same as one with equal points that does not | Confirmed by reading (not executed). Medium, non-blocking. See Issues 1. |
| 2 | `pointsbound.py`: the bound ignores leftover claims of future cooks, so reuse pruning rarely fires | Confirmed. The bound stays admissible, as ADR-029 requires. Low, non-blocking. See Issues 2. |
| 3 | Approving a web suggestion on a preference plan can lower its points | Spec question, non-blocking: deferred to M18 by the task plan and decision log. The deferral is tracked there and in PRD 014 C4 (M18 tasks are not written yet). Decision logged. |
| 4 | kJ figures and `1 200` or `1.200` are misread | Spec question, non-blocking: ADR-029 fixes the first-number rule. Low. Decision logged. |
| 5 | "Lower cost" alone changes the plan before cost levels exist | Spec question, non-blocking: the task Notes state it, and ADR-029 says a preference favours cooked slots. Ends with T085. Decision logged. |
| 6 | `.plan-preferences` hard-codes `font-size: 13px` | Rejected: `tokens.css` has no font-size token, and `app.css` sets every size this way. |

## Issues

1. **Medium, non-blocking** — `src/mealie_manager/domain/planner.py:213`. With leftovers and a
   preference on, a large library can finish on the search budget with fewer total points than
   possible. Example: 14 dinners, same-meal leftovers, 2 people, many 2-point recipes serving 2 or
   4. The first path takes some serves-4 recipes by reuse gain, each leftover slot earns nothing,
   and the depth-first search runs out of budget before it revisits the early slots. So the
   "most points" ranking (ADR-029) is not reached there. It does not block because every cooked
   slot still takes the best-scoring recipe allowed, the shortfall is extra leftover slots that the
   user asked for, and the search is already best-effort on large libraries (ADR-006), with
   `exhaustive=False` stored.
2. **Low, non-blocking** — `src/mealie_manager/domain/pointsbound.py:94`. With leftovers, the bound
   counts slots that later cooks will claim, so branches are seldom pruned on reuse. Reuse, the
   second priority, can be weaker and the search uses its whole budget. It does not block: the
   task plan lists this risk and the time limit holds.
3. **Low, non-blocking (spec question)** — `src/mealie_manager/services/planning.py`: suggestion
   placement ignores preference points until M18. It does not block: recorded decision.
4. **Low, non-blocking (spec question)** — `src/mealie_manager/domain/levels.py:9`:
   `1 200 kcal` and `1.200 kcal` read as 1 and 1.2 (low calorie), and kJ values read as kcal. It
   does not block: ADR-029's rule, and unusual per-serving input.

## Test Coverage Review

- Each criterion has a test that would fail without the change. The planner's ranking is checked
  against brute force, and the identity of the no-preference path by node count (within the new
  code; identity with the old code was checked by reading).
- Gap: the 500-recipe tests with points assert only time and no empty slots, not the points
  reached, so Issue 1 is not caught. Every recipe in their leftover case serves 4, so there is no
  non-claiming alternative to prefer.
- Gap (minor): no test asserts `plan-preferences` after a swap or clear over HTMX. The code path
  passes the labels, so it holds by reading.
- Not run: the contract test `test_get_recipe_reads_nutrition_figures` (CI only).
- No new or changed acceptance test defines its own stand-in of an internal interface.

## Follow-ups

One candidate task, "Planner: preference plans with leftovers":

- Within a points tier, prefer recipes that do not claim a leftover slot, or rank by net points, and
  add a large-library test that asserts the points reached (Issue 1). Note that this gives fewer
  leftovers on preference plans, as ADR-029 expects.
- Tighten the points bound for future leftover claims while keeping it admissible (Issue 2).

For M18 planning: include points-aware suggestion placement (Issue 3).
