# Architecture Review — Increment 6

Date: 2026-12-03

## Summary

The architecture holds. Layers, routes, services, dependencies and the stack are unchanged. Two new
Alembic revisions are needed (C8, C9), and a few existing rules are tightened.

| Change | Covered by |
|---|---|
| C1 preview servings | ADR-019 |
| C2 planner upper bound | ADR-019 (corrects how ADR-012's bound is computed) |
| C3 re-read slots after auto-import | ADR-019 |
| C4 **Find more** whenever AI is on | Existing decisions. Template only: render the one `find-more` form and the status line even with no suggestions; the `suggestions` section stays absent then. |
| C5 ingredient text | ADR-019 |
| C6 local "tomorrow" | ADR-006 already says it; ADR-019 fixes the clock and image |
| C7 non-ASCII keys | ADR-019 |
| C8 resumable import | ADR-018, revision `0010` |
| C9 shopping-list retry | ADR-018, revision `0011` |
| C10 card highlighting | ADR-012 (one resolver). `shared_keys` holds the card's raw ingredient keys whose resolved name is in the plan, so the template still compares like with like. |

Notes for the work:

- `tests/unit/test_clock.py` assumes `SystemClock().today()` is never before the UTC date. It must
  change with C6.
- `FakeMealie` needs `recipeYield` in test-scrape, a way to time out a recipe read, and a way to fail
  one recipe's addition to a list. Land the `recipeYield` change with the parsing.
- The Docker image change cannot be checked by `factory/validate`.

## ADR Changes

- New: `factory/adr/ADR-018-resumable-imports-and-shopping-list-record.md`.
- New: `factory/adr/ADR-019-review-fix-rules.md`.
- Superseded: None. ADR-004, 005, 006, 007, 012 and 017 stay Accepted and are amended where ADR-018
  and ADR-019 say.

## Stack Changes

None. `factory/stack.toml` is unchanged. `tzdata` is an operating-system package in the Dockerfile,
not a project dependency or tool.

## Standards Changes

- `coding-standard.md`: "today" is the local date; timestamps stay UTC.
- `testing-standard.md`: how to test time zones, and the fake's new default.
- `design-standard.md`: `suggestion-readback` test id and the two new columns.
- `AGENTS.md`: two conventions, for resumable imports and the list record.
