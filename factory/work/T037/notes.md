# T037 notes

- Build: re-ran `factory/validate all` myself (build record's final test run was unconfirmed). Green: 1423 passed, 33 skipped. Advanced to QA.
- Correctness pass (medium): 3 findings, all nits. Passed to QA as carry-forwards:
  1. planner.py:183 `break`→`continue` visits every candidate at each node; may hit node budget sooner on big libraries (perf test with 500 recipes passes; no large-avoid-set test).
  2. planning.py:202 avoid set includes manually swapped slots; `regenerate` docstring doesn't mention avoidance; no service-level test with leftovers on or a swapped slot.
  3. planner.py:57 `PlanOutcome.avoided` is not read by production code.
- QA: Pass With Minor Issues. #1 confirmed as non-blocking inefficiency; #2 rejected as a defect (docstring/test gap only); #3 rejected (intentional, for tests).

## Follow-ups

- "Regenerate polish": group-aware early `break` in the planner candidate loop with a 500-recipe, 20-avoid performance test; update the `regenerate` docstring; add service-level tests for leftovers on and a manually swapped slot.
