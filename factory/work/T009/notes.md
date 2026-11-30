# T009 notes

- Plan: written; planner couldn't run `factory-verify headings` (no shell).
- Build: da75d03, validate all passed (495 passed, 36 skipped). Add-recipe-to-list path
  `.../lists/{id}/recipe/{recipe_id}` kept over ADR-005's id-less form; unverified, contract
  test (skipped without MEALIE_TEST_URL) must confirm.
- Correctness pass (medium): 6 findings (3 important, 3 nit), all passed to QA as carry-forwards.
  QA decision: #1 not a defect (plan-specified; spec question), #2/#3/#4/#6 confirmed non-blocking,
  #5 deliberate. Verdict: Pass With Minor Issues.
- Not verifiable: design-standard.md testids `save-status`/`save-warning` (protected file).

## Follow-ups
- Add `save-status` and `save-warning` to design-standard data-testid vocabulary.
- Retry only failed slots on re-save; double-submit guard on Save; skip empty shopping list;
  `_writable` for leftovers; drop unused `clock` in SaveService; run contract tests vs pinned Mealie.
- Correct ADR-005 add-recipe path once confirmed against pinned Mealie.
