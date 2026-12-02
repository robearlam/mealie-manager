# T051 notes

- Correctness pass (medium): 4 findings. QA confirmed 1 as Medium (M1), 2 as Medium (M2, pre-existing)
  and 3 as Low (L1, pre-existing); rejected 4 (hard-coded sizes). Verdict: Pass With Minor Issues.
- Not verified: `factory/validate screens` is not configured in `factory.toml`. QA compared browser
  test screenshots by eye instead; 1280 dark, 375 light and `plan-review-phone.png` were not covered.
- `qa.md` is the QA artifact. `review.md` is an identical copy, created because my dispatch prompt
  named the wrong path.

## Follow-ups

- "Harden the plan-run overlay" (merge with T050's): handle a failure after the plan is stored (M1);
  keep polling or offer reload after a failed poll (M2); fail the run if the launcher raises (L1);
  point the classification notice test at an HTMX route that returns the plan partial (L2).
- Configure `factory/validate screens` in `factory.toml` (human; the factory can't edit it).
