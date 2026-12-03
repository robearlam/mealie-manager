# T056 — Auto-import slots and Find more
Epic: E20
Milestone: M7
Depends on: None
Size: S
Priority: 70
Acceptance tests: AT-043, AT-044

## Summary

Auto-imports are aimed only at slots still empty, and Find more shows on every plan while AI is on
(PRD 006 C3 and C4).

Design: factory/design/screens/web-suggestions.png

## Scope

In scope:
- After an auto-import is placed, reload the run's slot states from the database, add the imported
  recipe's names to `resolved`, and re-apply the pending suggestions' virtual placements except on a
  slot that is now a leftover (ADR-019). Claimed slots and the target are not recomputed.
- Render the one `find-more` form and the status line even with no suggestions; the `suggestions`
  section stays absent then. No provider with a model means no button.

Out of scope: changing what Find more does, or the search target.

## Acceptance Criteria

- [ ] AT-043 and AT-044 are enabled and pass.
- [ ] There is exactly one `find-more` element with and without suggestions.
- [ ] An integration test covers Find more with nothing to search for (no request is made).
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes
