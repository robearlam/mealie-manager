# T086 notes

- QA: Pass With Minor Issues (no blocking issues). Correctness pass: 3 findings, none new bugs;
  QA classed 1 and 2 as non-blocking spec questions (out of the plan's scope) and confirmed 3 (Low).
- Not verified by QA: the isolated `pytest tests/browser` repeats (from the build record only).
- Three clean runs make the flake less likely; they do not show it is gone.

## Follow-ups

- Harden the held-run browser waits: give `_expect_states` waits the plan timeout
  (`tests/browser/test_run_flows.py:62`), raise the held search's 10 s release wait (`:53`), and
  assert the slot's chips in the preference-line test (`tests/integration/test_plan_insights.py:165`).
