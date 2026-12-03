# T059 — Card highlighting by canonical name
Epic: E20
Milestone: M7
Depends on: None
Size: S
Priority: 40
Acceptance tests: AT-050

## Summary

Suggestion cards highlight ingredients the plan already uses, compared by canonical name
(PRD 006 C10).

Design: factory/design/screens/web-suggestions.png

## Scope

In scope:
- `shared_keys` holds the card's raw ingredient keys whose resolved name (the shared resolver,
  ADR-012) is in the plan. Staples are never highlighted; the card keeps each ingredient's own text.
- Each highlighted ingredient span also carries `data-shared="true"`; others do not. Add the
  attribute to the design standard's vocabulary only if the task may edit it; otherwise note it.

Out of scope: how reuse or savings are worked out.

## Acceptance Criteria

- [ ] AT-050 is enabled and passes; AT-018 is unchanged and passes.
- [ ] A test covers a staple with a label that matches a plan name (not highlighted).
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes
