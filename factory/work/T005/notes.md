# T005 orchestrator notes

- Correctness pass: ran code-review medium over base..HEAD. 5 findings (2 important, 3 nit), all passed to QA as carry-forwards.
- QA decisions: all 5 confirmed as real behaviour, none blocking. The wall-clock cutoff and the real-clock performance test are required by the spec (criterion 7, 8, ADR-006). QA recorded resolutions in `factory/decisions.md`. Verdict: Pass With Minor Issues.
- QA re-ran `factory/validate all`: passes. I did not re-run it myself.

## Follow-ups
- Make the planner cheaper per node: precompute key sets, add a lower bound that accounts for remaining slots.
- Surface `exhaustive` in the plan view when the search was cut off.
- Normalise staples inside `plan_meals`.
- Add a unit test where empty slots and distinct-ingredient count pull in different directions.
- Move the `staple_set` tests to `test_ingredients.py`.
