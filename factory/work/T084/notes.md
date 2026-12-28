# T084 notes

- Build: bdceb4f; `factory/validate all` passed (2185 passed, 73 skipped; contract tests skip without
  `MEALIE_TEST_URL`).
- Correctness pass: 2 findings (both in the regenerate test). QA confirmed both as test weaknesses,
  non-blocking. QA verdict: Pass With Minor Issues.
- Carry-forward to T085: no cost chip appears until AI levels are merged into `Recipe.levels`;
  `(est.)` is covered only by unit tests until then.

## Follow-ups

- Tighten the level chip refresh tests: run the HTMX regenerate job in the test thread with an
  explicit seed and assert the expected figure; cover HTMX swap and full-page approve.
