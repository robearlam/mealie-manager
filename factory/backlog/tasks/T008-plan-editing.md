# T008 — Plan editing
Epic: E4
Milestone: M1
Depends on: T007
Size: M
Priority: 30
Acceptance tests: None

## Summary

Let the user change a generated plan before saving: swap a slot for another library recipe,
clear a slot, or regenerate (PRD feature 10, review part).

## Scope

In scope:
- `GET /plans/{plan_id}/slots/{slot_id}/options` (library recipes allowed by the variety rule for
  that slot), `POST .../swap` (`recipe_id`), `POST .../clear`, `POST /plans/{plan_id}/regenerate`
  (new seed); HTMX partial re-render of the plan section with a full-page fallback.
- After any edit, recompute leftovers in one forward pass; a leftover slot whose source is gone
  becomes `empty` (ADR-006).
- Integration tests for each route: success, 422 for a disallowed swap, unauthenticated redirect.

Out of scope: swaps to web suggestions (M2), saving.

## Acceptance Criteria

- [ ] Swap offers only recipes the variety rule allows for that slot.
- [ ] Clearing the source of a leftover slot empties the leftover slot.
- [ ] Regenerating changes the seed and keeps the plan's configuration.
- [ ] `factory/validate all` passes.

## Notes

No acceptance test belongs here; the PRD's examples for editing are covered by F10 in T009.
