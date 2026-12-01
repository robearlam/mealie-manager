# T034 notes

- Plan written by planner without a shell (couldn't run heading check); Build used the headings `factory-verify` listed.
- Build: commit 7cf4b87, validate all green (1258 passed, 84 skipped). Slice 5 screenshot comparison (settings.png, 1280/375, light/dark) was NOT done by Build — unverified; QA to judge whether it's blocking.
- Correctness pass (medium): 5 findings, all passed to QA as carry-forwards (1 "important", 4 nits). QA decision: confirmed (a) unreadable-key provider has no Remove (non-blocking, follows plan decision), (c) same for Mealie, (d) unused constant; rejected (b); (e) kept as nit. Verdict: Pass With Minor Issues.
- Orchestrator error: dispatch prompt named review.md; QA wrote qa.md (review.md also exists). Advance accepted.
- Unused constant `PROVIDER_NOT_LINKED` left in messages.py by Build.

## Follow-ups
- "Settings states follow-up": (1) screenshot comparison of /settings form/card/prompt states vs settings.png (1280/375, light/dark) or configure `factory/validate screens`; (2) offer Remove when a stored key is unreadable (provider and Mealie); (3) delete unused PROVIDER_NOT_LINKED.
