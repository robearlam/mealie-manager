# T032 notes

- Plan, Build (e6cba4b), QA ran once each. I re-ran `factory/validate all` after Build: pass (1129 passed, 103 skipped).
- Correctness pass: 5 findings (2 important, 3 nit). QA rejected or deferred all as spec questions or Low. No blocking issues. Verdict: Pass With Minor Issues.
- QA could not append to `factory/decisions.md`. I appended its four decisions myself.
- QA wrote `qa.md` (the state artifact path), not `review.md`.

## Carry-forwards
- T033: `provider-model` renders `Model: <name>`. Move the label outside the test-id element and update the three assertions in `tests/integration/test_provider_routes.py` (about lines 102, 172, 174) before enabling AT-022.
- T039: confirm `PREFERRED_MODELS` names against live providers (Anthropic may return dated ids).

## Follow-ups
- Low: enforce the one-provider rule beyond `save()`: make `_linked_row`/`test()` consistent, or add a DB uniqueness constraint.
- Low: unreadable stored key gives silent discovery (no message).
- Spec question for a future PRD: automatic re-pick after a model 404.
