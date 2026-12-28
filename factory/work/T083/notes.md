# T083 notes

## Correctness pass
6 findings (/code-review medium). QA: 1 and 2 confirmed, non-blocking; 3, 4, 5 spec questions
(logged as decisions); 6 rejected. No findings were sent back to Build.

## Carry-forwards
- M18's task plan must include points-aware web suggestion placement (ADR-029, deferred by T083).
- The nutrition contract test did not run locally (needs `MEALIE_TEST_URL`): Mealie's nutrition
  shape is unverified until it runs against a real Mealie.

## Follow-ups
- Planner: preference plans with leftovers. A large library can get fewer total points than
  possible (leftover slots), and the points bound can stop reuse pruning so the search hits its
  limit (QA findings 1 and 2; `domain/planner.py`, `domain/pointsbound.py`).
