# T038 notes

- Correctness pass: 5 findings (2 important, 3 nit). QA rejected 2 (zero-overlap kept per AT-025 ex.2/C5b; library-wide weights per ADR-012), confirmed 3 as non-blocking. No send-back.
- Build did not commit factory/decisions.md; QA decisions appended by orchestrator.

## Follow-ups
- Suggestion classification hardening: omitted-id handling (currently fits every meal), rollback on DB error in classify_suggestion, classify ingredients only after meal-fit check, batch requests.
