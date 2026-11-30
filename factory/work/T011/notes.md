# T011 orchestrator notes

- Plan -> Build (280c4ae, validate all green, re-run by me) -> QA: Pass With Minor Issues.
- Correctness pass: 7 findings. QA confirmed #4, #6 (low); rejected #2, #5, #7; #1, #3 deferred as spec questions (pause_turn handling goes to T020).
- Build deviation: `http_client` injection with httpx2 mock transport instead of respx (SDK uses httpx2).
- Couldn't verify: `factory-verify` on plan headings (planner had no shell).
- Stray file `factory/decisions_t011_qa_tmp.md` (content "x") created by QA; my `rm` was denied. Needs deleting by a human or Build before merge.

## Follow-ups
- LLM reply parsing and Anthropic hardening: strip-before-validate in `_urls_from_object`, reject URL items with trailing text, declare `httpx2` via `uv add`, assert 60 s timeout, handle `pause_turn`.
- Update default Anthropic model (`claude-sonnet-4-5` EOL 2026-11-30) before T013/T017 make live calls.
- T017 must normalise exclude_domains (T014 `normalise_domain`) before calling the finder.
- T012: check whether OpenAI/Gemini SDKs use httpx or something else before using respx.
