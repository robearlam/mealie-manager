# QA Review — T092: Fill in the plan form from a description

Task: T092
Run: RUN-2026-12-29-T092-QA
Date: 2026-12-29
Base commit: fc012e79c73f87ede2f05b705b7953298029f3db

## Verdict

Pass With Minor Issues

There are no blocking issues. `factory/validate all` was rerun: lint PASS, typecheck PASS (298 files),
tests PASS (2429 passed, 37 skipped, 15 deselected).

Not run: the live smoke tests (billed, run by hand) and the contract tests (`MEALIE_TEST_URL` unset;
this task changes no Mealie call). No acceptance criterion depends on the contract tests. Criterion 9
asks only for the smoke tests to be written. The task names no mockup, so no screen comparison was
required.

## Acceptance Criteria Review

| Criterion (plan) | Result | Evidence |
|---|---|---|
| AT-082 enabled and passing | Met | Only the skip markers were removed from `test_f81_describe_plan.py`; `acceptance.toml` has it enabled; suite passes. |
| 1. Box and button on top; disabled with hint without a model | Met | `plan_form.html:6-14`; AT-082 no-provider case; linked-without-model integration test. |
| 2. One request, no tools, data marked, date and weekday, 500 cut, no writes | Met | `DescriberMixin.describe_plan` and `build_description_prompt` in `clients/llm/base.py`; one mock-transport test per adapter; `_cut_description`; the route only calls `services/describe.py`. |
| 3. Passing values applied, others kept | Met | `apply_description` (`web/forms.py:220`); unit tests for each key and the bounds; AT-082 limit cases. |
| 4. Exact status messages | Met | `messages.py:40-43`; `pages.py:259-268`; AT-082 message cases. |
| 5. `next_day_lunch` without lunch becomes `none` | Met | `forms.py:240-245`; unit and AT-082 cases for one and both given. |
| 6. Partial or page; box keeps the text | Met, with a Low edge case (issue 5) | `pages.py:272`; `hx-preserve`; browser test. |
| 7. Never in a URL, database or app log | Met | `hx-params="not description"`, POST forms only, no new storage; the failure log holds provider, model and error class; AT-082 and browser checks. SDK debug logging is off by default (recorded in the plan). |
| 8. Enter still makes the plan | Met | Hidden default button first in the form; attribute-equality integration test; browser test. |
| 9. Adapter, parser, browser and smoke tests | Met | All present; smoke test written, not run. |
| 10. `factory/validate all` | Met | Rerun here, 3/3 passed. |

Design and standards: the code follows ADR-031 and the plan's contracts, imports point downward, no
schema or dependency change, CSS adds no fixed colours or sizes beyond zeros. `.github/` is unchanged.
No new test defines its own stand-in of an internal interface; they use `tests/fakes/`.

The three changed existing assertions are the ones the plan lists. `test_run_routes.py:366` is
inverted because AT-082 requires no `plan-list` when empty; "No plans yet" is still asserted. The two
`hx-trigger` assertions follow ADR-031. None is an acceptance test.

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | Form edits made while Fill in waits are undone | Confirmed, Medium, non-blocking (issue 1). The queuing inference holds in the vendored htmx 2.0.4: the change GET shares the form's request slot, is queued (`last`) behind Fill in, and is dropped once the swap detaches the old form. |
| 2 | Make plan during Fill in uses the old settings | Confirmed, Medium, non-blocking (issue 2). The Make plan buttons have no `hx-sync`, so each tracks its own request and sends at once. |
| 3 | `"meals": []` counts as left out | Behaviour confirmed, but it follows the plan's limit rule (meals pass only with at least one known meal). Spec question, non-blocking (issue 3), recorded in the decision log. |
| 4 | Preserved textarea stays `disabled` | Confirmed, Low, non-blocking (issue 4). |
| 5 | Leading blank line lost on a full-page render | Confirmed, Low, non-blocking (issue 5). HTML parsing drops the first newline after the textarea tag. |

Findings 1, 2 and 4 were confirmed by reading the template and the vendored htmx code, not by a
browser reproduction.

## Issues

No blocking issues.

1. **Medium, non-blocking.** `web/templates/partials/plan_form.html:10`: the reply replaces the form
   with the values posted when Fill in was pressed, so a field changed during the wait (up to 60 s) is
   reverted. Doesn't block: it needs editing while the form is being filled, the result is visible on
   screen, nothing is planned or stored, and the status asks the user to check the settings.
2. **Medium, non-blocking.** `plan_form.html:5` and `:69`: Make plan, or Enter, pressed while Fill in
   is in flight starts a plan with the settings still shown, and the form then changes behind the
   overlay. Doesn't block: it needs the user not to wait for Fill in, the plan uses what was on screen
   at the press, and it can be made again.
3. **Low, non-blocking (spec question).** `web/forms.py:196`: an AI reply of `"meals": []` adds the
   "left out" sentence when the user said nothing about meals. Resolution: kept as planned.
4. **Low, non-blocking.** `plan_form.html:8`: `hx-preserve` also preserves the textarea's `disabled`
   state, so linking a provider in another tab and then changing a field leaves Fill in enabled and
   the box disabled. Doesn't block: two-tab case, and a reload fixes it.
5. **Low, non-blocking.** `plan_form.html:8`: a description that starts with a blank line loses it on
   a full-page render without HTMX. Doesn't block: only leading white space is lost.

### Follow-ups

One candidate task, "Tidy the Fill in edge cases":

- While Fill in is in flight, show that it is working and stop edits and Make plan (or keep later
  edits), covering issues 1 and 2. Add a browser test with a `FakeDescriber` held on a
  `threading.Event`.
- Keep the textarea's `disabled` state current after a re-render (issue 4).
- Emit a newline straight after the textarea tag so a leading one survives (issue 5).

## Test Coverage Review

Each criterion has a test that would fail without the change: AT-082 for the route, limits, messages,
cut and non-storage; adapter, parser, registry and service tests for the port; unit tests for
`apply_description`; and the browser test for text retention, URLs and Enter. The integration test on
the hidden button guards Enter against something being added above it.

Gaps, neither blocking:

- Nothing tests interaction while a describe request is in flight (issues 1 and 2).
- Nothing tests a re-render where AI availability changes (issue 4).
