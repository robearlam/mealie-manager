# Architecture Review — Increment 5

Date: 2026-12-02

## Summary <!-- required -->

The architecture holds: same layers, stack, fakes and single process with one SQLite file. One rule
changes: Make plan and Regenerate may now run in a background thread (ADR-008 had no background
jobs).

| Change | Covered by |
|---|---|
| C1 plain-string ingredients | ADR-017 |
| C2 suggestion target | ADR-016 |
| C3 batches, cut-offs, ingredient message, logging | ADR-016 |
| C4 remove "Approximate plan" | ADR-016 |
| C5 button row | existing ADR-013/014; design standard note only |
| N1 progress overlay, plan list, stored discovery message | ADR-015 |
| Mealie contract tests in CI | already in place (ADR-017); no workflow change |
| Live smoke test adds a suggestion | ADR-017 |

Points for planning:

- Alembic revision `0009` adds `plans.discovery_status` and `plans.ingredients_failed`.
- No `.github/` edit is needed: `ci.yml` already runs the contract tests against Mealie v2.8.0 with
  `MEALIE_TEST_REQUIRED=1`.
- The discovery message moves from the session flash to the plan, and still shows once.
- `SuggestionService` must commit per stored suggestion before runs go to a thread.
- The finder signature change touches the three adapters and `FakeUrlFinder`; `FakeUrlFinder` also
  needs per-call replies, and `FakeClassifier` needs a cut-off threshold and per-kind failure.
- The recorded scrape reply is built from the shape and strings given at the intake checkpoint, not
  captured by this review.
- "Something went wrong" (unexpected worker error) and **Close** (failed Regenerate overlay) are
  new assumed wording.

## ADR Changes <!-- required -->

New:

- ADR-015: background plan runs with a progress overlay.
- ADR-016: web suggestion target, cut-off classification replies and failure logging.
- ADR-017: plain-string ingredient lines and a recorded scrape reply.

Superseded in full: none. Status lines of ADR-003, 004, 005, 007, 008 and 011 now name the
amendments.

## Stack Changes <!-- required -->

None

## Standards Changes <!-- required -->

- Design standard: new routes, `data-testid`s, overlay rules and provider form button order.
- Coding standard: the worker thread's catch-all, its own session and clients, and no write
  transaction across a network call.
- Testing standard: how to test background runs without clock waits; recorded Mealie replies.
- `AGENTS.md`: one convention line for plan runs.
