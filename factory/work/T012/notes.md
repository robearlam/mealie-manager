# T012 notes

- Plan, Build (37f9dd2, `factory/validate all` re-run by me: pass) and QA done with no send-backs.
- Correctness pass: 5 findings (1 important-rated, 4 nits) passed to QA as carry-forwards. QA verdict: Pass With Minor Issues, no blocking issues. See `qa.md` for the per-finding decisions.
- Could not verify: planner could not run factory-verify. The QA stop hook was not rerun after QA moved its review to `qa.md`.
- A duplicate `factory/work/T012/review.md` is left over from QA writing to the wrong path. It is identical to `qa.md` and can be deleted.

## Follow-ups
- LLM adapter hardening (QA candidate): map unexpected SDK exceptions to `LlmUnavailableError`, handle blocked or incomplete replies, read only the first Gemini model page, and declare `httpx2` with `uv add httpx2` (carried over from T011).
