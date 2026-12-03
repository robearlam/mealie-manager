# T057 — Resumable imports
Epic: E20
Milestone: M7
Depends on: T056
Size: M
Priority: 60
Acceptance tests: AT-048

## Summary

An import Mealie completed is not reported as failed, and approving again finishes it without a
second import (PRD 006 C8, ADR-018).

Design: factory/design/screens/web-suggestions.png

## Scope

In scope:
- Revision `0010`: nullable `suggestions.imported_slug` and `suggestions.readback_error`.
- Two-step import for approve and auto-import: store and commit the slug before reading back; with
  a stored slug, Approve only reads back and places.
- The card message in `suggestion-readback` (inside the card, `role="status"`), not repeated in
  `suggestion-status`. Deny answers "Already imported, so it can't be denied".
- An auto-import with a failed read-back is kept pending, counts and claims its slot.
- `FakeMealie` gains a way to time out a recipe read if other tests need it.

Out of scope: an import request that times out after Mealie created the recipe; recipes deleted in
Mealie before the read-back; a new status value.

## Acceptance Criteria

- [ ] AT-048 is enabled and passes.
- [ ] A failed import request behaves as today.
- [ ] Integration tests cover a repeated failed read-back, a changed slot on the second Approve, and
      Regenerate and Find more with such a suggestion.
- [ ] The migration test covers `0010`.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes
