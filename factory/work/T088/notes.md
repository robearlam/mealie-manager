# T088 notes

- Correctness pass: 2 findings. QA confirmed the kJ one as a non-blocking spec question; rejected the lost-AI-levels one as a T088 defect (T089 scope).
- Not verified: live smoke test not run (billed), so it is unknown whether real Mealie previews carry nutrition. Contract tests skipped (no `MEALIE_TEST_URL`).
- Carry-forward for T089: carry `row.levels` over to the recipe on import.

## Follow-ups

- Handle energy given in kilojoules in `calorie_level` (convert, or treat as unknown): with Lower calorie ticked, a kJ page is now excluded, not just misranked.
