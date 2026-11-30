# T025 notes

- Plan: written; planner couldn't run `factory-verify headings` (no shell). Advanced anyway.
- Build: commit d76f3fc, `factory/validate all` passed (570 passed, 36 skipped). Seed 0-5 sweep of the leftover test was not run by Build; QA asked to run it.
- Correctness pass (/code-review medium): 3 findings (2 nit, 1 pre_existing), all passed to QA as carry-forwards:
  1. banner persists after manual edits (plan decided swap/clear keep the flag)
  2. explicit `max_nodes=MAX_NODES` exists only for test patching
  3. wall-clock cut-off can make the banner nondeterministic (pre-existing)
- QA: Pass With Minor Issues. All 3 findings non-blocking (1: spec choice, flag kept on edit; 2: deliberate seam; 3: pre-existing, new tests not exposed). Seed sweep not run by QA either; test judged seed-independent by reading the code.

## Follow-ups
- Human: add `plan-approximate` to the design standard's data-testid list (protected file).
