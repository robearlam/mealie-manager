# T050 — Make plan progress overlay
Epic: E17
Milestone: M6
Depends on: T046, T047
Size: L
Priority: 50
Acceptance tests: AT-039

## Summary

Pressing **Make plan** shows a five-step progress overlay while the work runs in the background,
then opens the plan (PRD 005 N1, ADR-015).

Design: factory/design/screens/new-plan.png

## Scope

In scope:
- `services/plan_run.py`: `run_create` and `run_regenerate`, `ProgressReporter`,
  `PlanRunRegistry`, one active run, last 10 finished kept; reporter arguments on the planning,
  classification and suggestion services.
- A daemon-thread launcher, kept on `app.state.run_launcher` and replaceable through
  `create_app(overrides=...)`. The worker builds its own session and clients; unexpected errors
  are logged by type and shown as "Something went wrong".
- `HX-Request` on `POST /plans` starts a run (422 returns the form partial with `HX-Retarget` and
  `HX-Reswap`); without it, today's behaviour through the same orchestration.
- `GET /runs/{run_id}` and `/dismiss`, the overlay partial, step states, skip rules, warnings,
  "<n> of <target> found", **Back to the form**; design standard `data-testid`s; CSS from tokens.
- The discovery message is stored in `plans.discovery_status` (column from T046) in place of the
  session flash, and shows once.
- Contract in `tests/acceptance/test_f38_progress_overlay.py`.

Out of scope: the Regenerate overlay and the plan list (T051). The synchronous Regenerate route
may already use `run_regenerate`. Browser flows (T052), apart from keeping existing ones passing.

## Acceptance Criteria

- [ ] AT-039 is enabled and passes.
- [ ] Integration tests cover: a web-search error turns `search` to warning with its message;
      target 0 shows `search` and `check` skipped; a Mealie error during building fails `build`
      and stores no plan; a second start while a run is active returns that run; an unexpected
      worker error ends the run as failed; an unknown run id answers `HX-Redirect: /plans`; the
      routes require login.
- [ ] A new plan page with no JavaScript path change: `POST /plans` without HTMX redirects as
      before.
- [ ] No test sleeps to wait for a step, and no write transaction is held across a network call.
- [ ] Each overlay step shows its state in text; no close control while running.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width
      (the overlay has no mockup: follow the design standard and tokens).
- [ ] `factory/validate all` passes.

## Notes

Until T051, an unknown run id redirects to `/plans`, which does not exist yet; T051 adds it.
