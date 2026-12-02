# T040 notes

- Build commit 53ed520; I re-ran `factory/validate all`: pass (1467 passed).
- Correctness pass: 6 findings, passed to QA as carry-forwards (QA outcome recorded below).
  1. provider_card.html:7 Choose/Change model links 404 (route belongs to T041, known to Build).
  2. providers.py:187 link() with blank model overwrites existing chosen_model with None.
  3. modelchoice.py:214 no-created-time (Gemini) newest = reverse lexicographic id.
  4. modelchoice.py:205 OpenAI chat filter prefix match (nit).
  5. gemini.py:68 missing supported_actions filters out all models (nit).
  6. provider_status.html:15 Save disabled without choices / wrapper inside form (nit).
- Planner could not run factory-verify; Build deviated: active_name() doesn't require a readable key.

QA outcome: Pass With Minor Issues. Confirmed non-blocking: 1 (T041 delivers route), 2, 5. Rejected: 3, 4 (match PRD N1 wording), 6. Verdict file is qa.md (review.md is a duplicate).

## Follow-ups
- Tidy model-picker edges: keep stored chosen_model when re-link posts no model; require readable key in active_name(); Gemini numeric-aware id sort and missing supported_actions handling need a human decision (contradict PRD wording).
