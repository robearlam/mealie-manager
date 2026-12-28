# T085 notes

- Correctness pass: 2 nit findings. QA confirmed both behaviours as non-blocking spec questions (decision log): exact-lowercase AI levels (plan decision 2); PRD-fixed failure wording after a levels-only backfill failure.
- QA verdict: Pass With Minor Issues.
- Not verified: live smoke tests (billed), Mealie contract tests (`MEALIE_TEST_URL` unset).
- QA's first `factory/validate all` had one failure, `tests/browser/test_plan_layout.py:36` (from T084); the rerun passed. Treat as flaky if CI fails there.

## Follow-ups
- Fix flaky browser test `tests/browser/test_plan_layout.py:36`, and have the adapter tests assert the `calorie`, `protein` and `cost` keys in the requested reply shape.
