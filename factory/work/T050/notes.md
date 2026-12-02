# T050 notes

- Correctness pass (medium): 7 findings. QA confirmed 1 (L1), 2 (M1), 4 (L2), 5 (L3); 3 rejected (ADR-015 / T051 delivers `/plans`); 6 is a spec question (S1, logged in decisions.md); 7 rejected.
- QA verdict: Pass With Minor Issues, no blocking issue. `qa.md` is the review; `review.md` is an identical duplicate caused by the dispatch prompt.
- Carry-forward to T051: the unknown-run redirect to `/plans` 405s until T051 adds the route.
- Not verified: `factory/validate screens` is not configured; QA used browser-test screenshots (1280px light, 375px dark only).

## Follow-ups

- Harden the plan-run overlay: recover from a failed `GET /runs/{id}` poll (M1); fail the run if the launcher raises (L2); don't report failure once the plan is saved, or link to it (L1); clamp found count to target (L3); show a validation message or drop `hx-validate` (L4).
- `factory/validate screens` is not configured in `factory.toml` (needs the human; factory.toml is off limits).
