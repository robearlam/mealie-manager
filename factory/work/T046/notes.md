# T046 notes

- Correctness pass: 2 nits (single item still cut off ends the run; Anthropic
  `model_context_window_exceeded` not treated as cut-off). QA confirmed both as facts, non-blocking
  per ADR-016; recorded in `factory/decisions.md`.
- QA: Pass With Minor Issues (`qa.md`; `review.md` is a copy written to a wrong path from the
  dispatch prompt).
- Not verified: new notice appearance at desktop/phone width (`factory/validate screens` not
  configured); live provider cut-off signals (mock transports only).
- `factory/decisions.md` and `factory/work/T046/` were left out of Build's commit 86bb625.

## Follow-ups

None.
