# T092 orchestrator notes

## Plan
- AT-082 (`test_f81_the_description_fills_the_form`, line 97) needs `/plans` to have no `plan-list` element when empty. Planned fix: render the list only when there are plans, and invert the opposite assertion at `tests/integration/test_run_routes.py:366`. The acceptance test stays unchanged.
- The same fix should clear the `plan-list` case in T091's park reason (`test_f82_reuse_mealie_meals.py:188`); T091's date cases are separate.

## Correctness pass and QA
- 5 findings. QA confirmed 1, 2, 4 and 5 as non-blocking (1, 2 and 4 by reading code, not in a browser). Finding 3 (`"meals": []` adds the "left out" sentence) follows the plan's rule; QA logged it as a spec question.
- Verdict: Pass With Minor Issues.
- Not run: live smoke tests (billed) and Mealie contract tests (`MEALIE_TEST_URL` unset).

## Follow-ups
- Tidy the Fill in edge cases (findings 1, 2, 4 and 5): edits or Make plan during a pending Fill in, box stays disabled after linking a provider elsewhere, leading blank line lost. See `qa.md`.
