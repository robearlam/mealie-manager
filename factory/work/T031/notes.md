# T031 notes

- Plan, Build (7d5e362) and QA done; QA verdict: Pass With Minor Issues. `factory/validate all` passed in Build (1110 passed).
- Correctness pass: 5 findings, all nits, in `tests/browser/test_restyle.py` (fonts.ready timing, dark-mode only checks light != dark, focus-test setup, phone check covers only first slot, dark test builds a full plan). QA reviewed them and found none blocking.
- Not verified: the plan's final slice (visual comparison of the five mockups at 1280px and 375px, light and dark) was not done by Build or QA. No screenshot tooling was available to either. No CSS or template changes were made.
- Housekeeping: QA left a duplicate `factory/work/T031/review.md` (the real artifact is `qa.md`). Its content duplicates `qa.md`, so I did not delete it.
- `factory/decisions.md` was briefly overwritten by QA and restored. `git diff` shows additions only.

## Follow-ups
- Run the visual comparison against the five mockups (1280px and 375px, light and dark) and fix any differences with design tokens.
- Harden `tests/browser/test_restyle.py`: use `expect(...).to_have_css` and `page.expect_request` instead of immediate reads, and check the dark background against the token values.
