# T042 notes

- Build: d7656c3, `factory/validate all` passed (re-run by QA, also passed).
- Correctness pass (medium): 3 findings. QA: all non-blocking. #1 is required by PRD C3 / ADR-014
  (decision now in `factory/decisions.md`); #2 and #3 confirmed.
- QA verdict: Pass With Minor Issues.
- Stray file: QA created an empty `factory/work/T042/.keep-check` by mistake. Deleting it was
  denied (permission mode), so it is still there and may be committed at Ship. Safe to delete.

## Follow-ups

- Tidy the model-error test doubles: `FakeClassifier` should raise model errors with its own
  provider name (`tests/fakes/fake_llm.py:152`); drop `model_missing` and the outdated
  preferred-list contract line from the `tests/acceptance/test_f26_model_errors.py` docstring
  (docstring-only edit to an acceptance file, which the task must explicitly allow).
