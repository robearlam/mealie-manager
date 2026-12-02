# T051 — Regenerate overlay and plan list
Epic: E17
Milestone: M6
Depends on: T050
Size: M
Priority: 40
Acceptance tests: AT-040

## Summary

**Regenerate** shows the same overlay, and a minimal plan list lets the user find a plan whose
page was closed (PRD 005 N1, ADR-015, intake conflicts 1 and 3).

Design: factory/design/screens/plan-review.png

## Scope

In scope:
- `HX-Request` on `POST /plans/{plan_id}/regenerate` starts a run: no `read` step, `sort` shown
  skipped, refresh and classification under `build`; a failed run offers **Close** and leaves the
  old plan unchanged. An unknown plan is a 404 before a run starts.
- `GET /plans` (guarded): newest first, date range (ISO dates, as in the plan heading, inside the
  `plan-list-item-<id>` element) and link only, leaving out the plan of an
  active Make plan run; `plans-link` on the plan form page.
- Update HTMX Regenerate tests below acceptance level.

Out of scope: deleting or renaming plans, an overlay for Find more, saving or approving.

## Acceptance Criteria

- [ ] AT-040 is enabled and passes; AT-026 still passes unchanged.
- [ ] Integration tests cover: a failed Regenerate keeps the old slots; the active Make plan run's
      plan is not listed; `GET /plans` requires login.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width
      (the overlay and list have no mockup: follow the design standard and tokens).
- [ ] `factory/validate all` passes.

## Notes
