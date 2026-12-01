# T039 notes

- Plan advanced without a shell check of its headings. The state machine accepted it.
- Build's first pass was red: the 375px overflow in app.css. I overrode the plan's "report, don't fix" rule (decisions.md) and Build fixed it in a8db764. `factory/validate all` was green: 1453 passed.
- Correctness pass: 5 findings, all nits (smoke test strictness, hard-coded 'o1', fit-check scoping, request-check scope). QA verdict: Pass With Minor Issues, no blocking issues. QA wrote its review to qa.md.
- QA could not append to decisions.md. I added nothing for it.
- Could not verify: smoke tests with real API keys, the `settings.png` comparison at both widths, the `PREFERRED_MODELS` names. All are human steps.

## Follow-ups
- Tighten the smoke tests: use `pick_model` for the models check, and assert non-empty classification results.
- Scope the browser `_check_fits` controls to the card under test, and derive the model assertion from `TEST_PREFERRED_MODELS`.
