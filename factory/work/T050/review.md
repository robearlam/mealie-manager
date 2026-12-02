# T050 — Make plan progress overlay: QA review

Task: T050. Run: RUN-2026-12-02-T050-QA. Base commit: 9dfda05c36b3fedaef29f45ebde3901a946cd95f.

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was rerun: PASS 3/3 (lint, typecheck, 1610 passed,
22 skipped, 9 deselected). The skips include the contract tests (`MEALIE_TEST_URL` not set).

Not run: `factory/validate screens` fails with "not configured in factory.toml [validate]", so no
`factory/screens/` images were produced and it is not counted as passed. As a substitute I read
the screenshots that `tests/browser/test_run_overlay.py` wrote to `test-results/` during this
run, and compared the page behind the overlay with `factory/design/screens/new-plan.png`. That
substitute covers 1280px light and 375px dark only, with the page dimmed. The mockup part of
criterion 15 depends on it.

## Acceptance Criteria Review

Numbers follow the plan's criteria, which cover the task's list.

| # | Result | Evidence |
|---|---|---|
| 1 | Met | AT-039's five tests pass; the diff removes only the skip markers and `import pytest`; manifest `enabled = true`. No other acceptance test file changed. |
| 2 | Met | `run_overlay.html` and `start_run`; `test_the_started_overlay_is_a_modal_dialog_with_no_close_control`, AT-039. |
| 3 | Met | `_invalid_form`; `test_an_invalid_form_swaps_the_form_back_and_starts_nothing`. |
| 4 | Met | Synchronous branch of `create_plan` uses `run_create`; AT-039 no-JavaScript test and existing route tests. |
| 5 | Met | State word and `data-state` on every step; `_assert_words`. |
| 6 | Met | `_perform` skips for no model; `_prepare` for target 0; `classify` for nothing pending. Tests in both new integration files and AT-039. |
| 7 | Met | `ClassificationService._reported`; AT-039 classification-failure test. |
| 8 | Met | `discover` and `_search`; first-error, follow-up, Mealie-error and shortfall tests. |
| 9 | Met | `run-found`; AT-039 reads "1 of 3 found". See issue L3 for an over-count. |
| 10 | Met | `execute_run` and `registry.fail`; AT-039 rejected key, build-step Mealie error test, browser Back to the form test. |
| 11 | Met | `registry.start` checks and inserts under one lock; second-start test. |
| 12 | Met | Log holds the type only; `test_an_unexpected_error_fails_the_run_and_logs_its_type_only`. |
| 13 | Met | `runs.py` is in `GUARDED_ROUTERS`; unknown, finished and login tests. |
| 14 | Met | Session flash removed; `take_discovery_status`; first-view-only and Find more tests. |
| 15 | Met, with the limit above | Overlay is fixed, full page, fits 1280px and 375px, light and dark; the form's position and page height are asserted unchanged. The only template changes to the page are the button attributes and the empty container. CSS uses tokens for colour, spacing and radius (see rejected finding 7). |
| 16 | Met | No sleeps in the new tests. By inspection, library refresh, classification batches, plan create and regenerate, and suggestion store and auto-import all commit before the next network call or write only after it. No test asserts this directly. `factory/validate all` passes. |

`.github/` is not in the task's diff.

## Correctness Pass Findings

1. **Failure after the plan is committed** (`plan_run.py`, `run_create`): confirmed, Low (L1).
   Search and Mealie errors are handled inside `discover`, so only an unexpected error reaches
   this. The synchronous path left the plan stored in the same case before this task.
2. **A failed poll stops polling** (`run_overlay.html`): confirmed, Medium (M1). `base.html`
   does not swap 4xx or 5xx replies, and the `load` trigger is only re-armed by a swap.
3. **Unknown run id redirects to `/plans`**: rejected as a defect of this task. ADR-015 requires
   that redirect, and the task notes accept that the route arrives with T051.
4. **Launcher raises** (`runs.py`, `start_run`): confirmed, Low (L2). It needs `Thread.start`
   to fail.
5. **"4 of 3 found"**: confirmed, Low (L3). `parse_recipe_urls` does not truncate to `count`,
   and `_process` considers every URL.
6. **Whole dialog replaced every 700ms**: spec question (S1). ADR-015 decides that the overlay
   partial re-requests itself with `outerHTML`.
7. **Hard-coded sizes** (`app.css`): rejected. `tokens.css` has no type, width or icon size
   tokens, `app.css` already writes these literally throughout, and the plan names 440px and
   20px. Colours, spacing and radii use tokens.

From Build:

- **Silent `hx-validate` halt**: confirmed, Low (L4). No criterion or PRD example requires a
  browser bubble, and no run starts with an invalid value. By reading the code, the form's
  change re-render (`_in_range`) then replaces an out-of-range value with the default, which
  also limited the old bubble. I did not reproduce the old behaviour in a browser.
- **Regenerate warns `build` after saving**: rejected as a defect. The final state matches
  ADR-015 (`warning` on `build` with the message). Warning earlier would leave no running step
  for a later Mealie error to fail. The only difference is that the amber state appears later.

## Issues

Blocking: none.

Non-blocking:

- **M1 (Medium)** `web/templates/partials/run_overlay.html:3`: one failed `GET /runs/{id}`
  (network drop, 502, 500) stops polling and leaves a full-page overlay with no close control.
  If the run has already finished, pressing Make plan after a reload makes a second plan.
  Does not block: it needs a failure outside normal use, the work carries on, and reloading
  clears the overlay.
- **L1 (Low)** `services/plan_run.py` `run_create`: an unexpected error after `plans.create`
  shows the run as failed although the plan is stored, so a retry duplicates it. Does not
  block: needs an unforeseen error; T051's plan list will show the first plan.
- **L2 (Low)** `web/routes/runs.py` `start_run`: if the launcher raises, the run stays
  `running` until restart and later starts return it. Does not block: needs thread exhaustion.
- **L3 (Low)** `services/suggestion.py` `_process`: `found` can exceed `target`. Does not
  block: cosmetic, needs the model to return more URLs than asked.
- **L4 (Low)** `web/templates/partials/plan_form.html:41`: an out-of-range value halts the
  request with no message. Does not block: hard to reach and no run or data is affected.
- **S1 (spec question, non-blocking)**: replacing the whole dialog each poll can restart the
  spinner, reset the overlay's scroll and make a screen reader announce a new dialog.
  Resolution: ADR-015 chose `outerHTML` self-polling, so it stands.
  This is **not yet appended** to `factory/decisions.md`: the Edit tool was not available in
  this QA session, and the file was left untouched. Line to append:
  `- T050 (RUN-2026-12-02-T050-QA): The whole overlay is still replaced on every poll, although this can restart the spinner, reset scroll and re-announce the dialog — ADR-015 decided outerHTML self-polling (spec question, non-blocking).`

## Test Coverage Review

Each criterion from 1 to 14 has a test that would fail without the change: AT-039, the new
`tests/integration/test_plan_run.py` and `test_run_routes.py`, and the existing route tests for
the no-HTMX and message-once behaviour. `tests/browser/test_run_overlay.py` covers the button
attributes, Back to the form and the layout.

Gaps, none blocking:

- No test asserts the commit-before-network-call rule (criterion 16).
- No test covers a failed poll, a raising launcher or more URLs than the target.
- `launch_in_thread` is covered only through the browser flows, as planned.

## Follow-ups

Candidate follow-up task, "Harden the plan-run overlay":

- Keep polling, or offer a reload control, after a failed `GET /runs/{id}` (M1).
- Mark the run failed if the launcher raises (L2).
- Treat a failure after the plan exists as finished, or link to the stored plan (L1).
- Clamp the found count to the target (L3).
- Show a validation message when the request is halted, or drop `hx-validate` so the server's
  422 shows the field messages (L4).

Separately, `factory/validate screens` is not configured in `factory.toml`.
