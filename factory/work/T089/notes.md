# T089 notes

- T087 is parked and not on this branch; T089 does not depend on it.
- Build changed `tests/integration/test_plan_insights.py` to count slot chips only, since cards now show chips. It also set AT-081 `enabled = true` in `factory/backlog/acceptance.toml`, against the plan.
- Correctness pass: 1 finding (`suggestion.py:342`, re-approval can overwrite newer AI levels). QA confirmed it by reading, rated it Low and non-blocking.
- QA: Pass With Minor Issues. `factory/validate all` passed in QA; contract and smoke tests were not run.

## Follow-ups

- Tighten imported and library AI levels: make `test_a_library_recipes_ai_level_counts_when_placing` use AI "high" and expect a swap (it passes without the merge today); keep an existing levels row when its date still matches the recipe, and test approval after a failed read-back.
