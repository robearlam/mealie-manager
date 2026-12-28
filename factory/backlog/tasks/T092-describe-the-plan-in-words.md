# T092 — Fill in the plan form from a description
Epic: E37
Milestone: M18
Depends on: T090
Size: L
Priority: 70
Acceptance tests: AT-082

## Summary

The user describes a plan in words, presses Fill in, and the form is filled with what the AI read,
within the form's limits (PRD 014 N3, ADR-031).

## Scope

In scope:
- The `PlanDescriber` port, its mixin and parser, all three adapters, `registry.create_describer`,
  `ProviderService.describer()` and `Overrides.describer_factory`.
- `services/describe.py`, logging provider, model and error class only.
- `POST /plans/describe`, with and without HTMX; the limits in `web/forms.py`; the three messages,
  the disabled state and hint, the 500-character cut.
- The form wiring of ADR-031: `hx-params`, `hx-preserve`, `formaction`, and the hidden default
  submit button so that Enter still makes the plan.
- `FakeDescriber` and the `fake_describer` fixture, as the testing standard names them.

Out of scope: planning from the description, chat or follow-up questions, storing or showing any
AI text.

## Acceptance Criteria

- [ ] AT-082 is enabled and passes.
- [ ] respx tests for each adapter: one request, no tools, the description marked as data, today's
      date and weekday.
- [ ] Parser tests: other keys and text are discarded; no `settings` object is an error.
- [ ] A browser test: Fill in keeps the typed text and never puts it in a URL, and Enter in the form
      still makes the plan.
- [ ] A live smoke test for each provider (written, not run by the factory).
- [ ] The earlier tests pass, and `factory/validate all` passes.

## Notes

The new box and button change the tap-target count in `tests/browser/test_run_flows.py`; the hidden
submit button must not be counted as a target or take keyboard focus. No schema change.
