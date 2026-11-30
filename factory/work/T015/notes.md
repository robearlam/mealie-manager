# T015 notes

- Plan: written; build confirmed headings OK.
- Build: commit 569871a, `factory/validate all` passed (657 passed, 41 skipped). Contract tests skip without MEALIE_TEST_URL.
- Correctness pass: `/code-review medium`, 5 findings (1 important, 4 nits), all passed to QA. QA: 3 confirmed non-blocking (duplicate-import assumption, 0.0.0.0/port-80 bind, fake slug mismatch), 2 rejected (log_message signature/noqa, generic error wording per PRD F06).
- QA verdict: Pass With Minor Issues, no blocking. Artifact is `factory/work/T015/qa.md` (a duplicate `review.md` was also left).
- Unverified: real Mealie wire shape (400 failed scrape, 409 vs suffixed-slug duplicate, recipeServings). T022 owns verification.

- Round 2 (after CI failure): Build-2 commit 9845919 made scrape contract tests skip when fixture URL unset. Correctness pass: 5 nits, QA confirmed 3, rejected 2 (rejected one was the false "Mealie accepts local addresses" premise). Human-supplied `ci-failure.md` shows real Mealie 500s on local addresses, so QA found one blocking issue and I sent it back to Build-3 with that as the fix list.
- Open (non-blocking): required-mode skip when fixture URL unset (restore `pytest.fail` once CI sets the URL); ReadTimeout on create reads as "unreachable"; fixture server binds 0.0.0.0/port 80 fallback.

- Round 3: Build-3 commit b11a014. Correctness pass: 5 findings (1 rated important by reviewer, 4 nits). QA confirmed 4 as non-blocking and rejected 1 (generic wording for a page with no recipe, since the PRD has no exact wording). QA re-ran validate all: 658 passed, 41 skipped. Verdict Pass With Minor Issues, advanced to Ship.
- Unverified: the 500-on-local-address behaviour comes from the human's CI evidence. The contract tests skip locally, so the commit's own contract run has not been seen.
- When CI sets MEALIE_TEST_FIXTURE_BASE_URL, restore `pytest.fail` for required mode.

## Follow-ups
- Fold into T022's first real contract run: run `tests/contract/test_mealie_scrape.py` against pinned Mealie; confirm duplicate-import status, failed-scrape status, `recipeServings`, private-address fixture URL; fix FakeMealie and contract assertions together. Optionally make the fixture server bind host configurable and have the fake report the post-collision slug in test-scrape.
