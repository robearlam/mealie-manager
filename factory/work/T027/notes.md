# T027 notes

- Plan, Build (0b2fa25) and QA done. QA verdict: Pass With Minor Issues, no blocking issues. I re-ran `factory/validate all` myself: pass (1091 passed, 21 skipped).
- Correctness pass: 4 findings, all nits. QA rejected 1 (servings line beside slot-note is required by AT-016), confirmed 3 as non-blocking.
- QA wrote `qa.md`. It first wrote an identical `review.md`, which is still there.
- Planner could not run `factory-verify headings` on the plan. Build ran it on `build.md` only. The plan's headings are unverified.

## Escalation for the human
Chip test ids: the Intake Review approved a kebab-case slug (`shared-soy-sauce`), but ADR-010, the task text and AT-016 use the raw key (`shared-soy sauce`). The code follows the ADR and AT-016. Recorded in `factory/decisions.md`.

## Follow-ups
- Remove the unused `PlanInsights.count_for`, or cache its dict.
- Add a dedicated recipe-name element with a test id, so tests don't strip the servings line from slot text.
- Settle the chip test-id format by amending ADR-010 and AT-016 together, if the human wants the slug.
- Decide whether to flag planned recipes missing from the library cache, which are currently counted as 0 to buy.
