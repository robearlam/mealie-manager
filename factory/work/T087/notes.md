# T087 notes

- Correctness pass 1: 3 findings. QA: #2 confirmed (part of the blocking issue); #1 confirmed but
  asked for by the task scope and plan decision 1, non-blocking; #3 partly confirmed, Low.
- QA round 1: one blocking (planner.py:186-189, empty slots). Fixed in baf7703.
- Correctness pass 2: 3 findings. QA: #1 confirmed, blocking; #2, #3 rejected as described (Low
  notes). QA round 2: two blocking. Fixed in 081ea71.
- Correctness pass 3: 5 findings. QA: #1 confirmed, blocking; #2, #4, #5 non-blocking; #3 rejected.
- Parked: retry limit (3 Build passes) with one blocking issue open, pointsbound.py:126.

## Carry-forwards for recovery

- The open issue was traced in code only. Add QA's two tests first, expected (empties, points)
  (11, 28) and (14, 40), and follow the rule in factory/decisions.md (qa.md has the detail).
- QA calls finding #4 (`earnable` ignores the no-repeat window on the target date) a small change
  worth making in the same pass.
- Each fix so far added a special case to the search ordering and the next round found a gap in it.
  Avoid adding more cases: consider a simpler ordering, such as trying both and keeping the better
  result within the budget, as long as the existing tests still pass.

## Recovery (D-043)

- Sent back from the resumed QA stage on round 3's standing verdict, with no new review: the code
  had not changed.
- Build fix 17c8eea: claims go first only when they leave fewer slots empty. QA's two scenarios
  failed before (11, 20) and (14, 36) and now give (11, 28) and (14, 40).
- Correctness pass 4: 4 findings, none run. QA: all confirmed in part or whole, all non-blocking
  (#1 Medium, #2-#4 Low). Verdict: Pass With Minor Issues.
- Not verified: #1's empty slot was not reproduced (a budget-limited test with exactly one recipe
  too few would settle it). Contract tests skipped (no `MEALIE_TEST_URL`).

## Follow-ups

- Tidy the leftover claim order (the four findings of correctness pass 4; detail in qa.md).
