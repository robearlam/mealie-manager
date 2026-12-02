# T052 notes

- Correctness pass (round 1): 4 findings. QA: 1 confirmed blocking (header overflow below ~363 px, B1), 3 non-blocking (M1, L1, L2).
- QA round 1: Issues Found (B1) -> sent back to Build.
- Correctness pass (round 2): 3 findings. QA confirmed README (L2) and smoke key traceback (M1) as non-blocking, rejected the 15px hard-code as stated (logged L5: brand 15px below 400 px vs design 18px).
- QA round 2: Pass With Minor Issues; B1 fixed in fac0c5c.
- Unverified: the live smoke test's skip-without-keys run (session denied `env -u ...`). Not run any other way, because calls would be billed. Human: run the command in qa.md "Checks not run" (expect 3 skipped) before using real keys.
- `review.md` is a duplicate of `qa.md` (orchestrator named the wrong file in the QA prompt); safe to delete.

## Follow-ups
- Smoke and overlay test hygiene (qa.md "Follow-ups"): keys out of smoke tracebacks (both modules); measure overflow inside run-overlay; rewrite README smoke section for ADR-014; steps after a failed step "Skipped" vs "Waiting"; page frame padding vs mockup at desktop width; brand size below 400 px vs design (L5).
