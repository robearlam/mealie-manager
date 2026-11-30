# T014 notes

- Plan, Build (e4a294a, validate all green) and QA (Pass With Minor Issues) done in one pass each; no send-backs.
- Correctness pass (medium /code-review): 5 findings, all nits. QA confirmed 1, 3, 4, 5 as Low non-blocking; rejected 2 (plan-decided quiet 200).
- QA wrote the review to both `qa.md` and `review.md` (identical); `qa.md` is the one the stop hook checks.
- Build edited tests/integration/test_migrations.py (head revision 0005); QA judged it correct.
- Not verified: contract tests (no MEALIE_TEST_URL); `factory-verify` on plan.md was not run.

## Follow-ups
- Tighten `normalise_domain` (reject IPv4-like/all-numeric TLD, leading/trailing `-` labels, >63 chars; optionally IDNA-encode).
- `normalise_url`: drop empty userinfo (`http://@host`).
- Add a one-load variant of `rule_for` for T017/T019 callers that check many URLs.
