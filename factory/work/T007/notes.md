# T007 notes

- Plan, Build (dda60c6, validate all green: 455 passed, 38 skipped) and QA (Pass With Minor Issues) done in one pass.
- Correctness pass: 5 findings (all nits). QA rejected #1, rejected most of #5, confirmed #2 (non-blocking) and #4 (vacuous assertion); #3 is not a defect yet (no save service).
- QA overwrote factory/decisions.md by mistake, then restored it. I checked `git diff --stat`: 15 insertions, 0 deletions.
- Planner couldn't run factory-verify; Build confirmed the headings match.

## Follow-ups
- Tighten the vacuous assertion in tests/unit/test_planner_leftovers.py (`test_empties_do_not_count_leftover_slots`, around line 166).
- T009 (save plan): write leftover rows (kind="leftover") as note entries, and keep them out of Mealie "last cooked" history.
