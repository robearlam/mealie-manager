# T051 — Regenerate overlay and plan list: QA review

Task: T051. Run: RUN-2026-12-02-T051-QA. Base commit: 5c6831b3867eae5996abfee86823c05ccb44f274.
Build commit: d34ec91.

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was rerun: PASS 3/3 (lint, typecheck, 1627 passed,
20 skipped, 9 deselected). The skips shown include contract tests (`MEALIE_TEST_URL` not set).

Not run: `factory/validate screens` fails with "not configured in factory.toml [validate]", so no
`factory/screens/` images were produced and it is not counted as passed. As a substitute I read
screenshots that `tests/browser/test_run_overlay.py` wrote to `test-results/` (Regenerate overlay
and plan list at 1280px light and 375px dark, form link at 375px dark) beside
`factory/design/screens/plan-review.png`. The mockup part of criterion 13 and the task's screen
criterion depend on this substitute. It does not cover 1280px dark or 375px light, and
`plan-review-phone.png` was not compared.

## Acceptance Criteria Review

Numbers follow the plan's criteria, which cover the task's list.

| # | Result | Evidence |
|---|---|---|
| 1 | Met | The AT-040 diff removes only the two skip markers and `import pytest`; manifest `enabled = true`; passes in the full run. |
| 2 | Met | HTMX branch in `regenerate_plan`; `PlanRunRegistry.start` creates `sort` as `skipped` and omits `read`; `test_htmx_regenerate_waits_for_the_job_and_honours_the_seed` asserts nothing changes before the job runs. |
| 3 | Met | `_seed_or_none` is used on both paths; seed and bad-seed tests. |
| 4 | Met | `plans.get` is checked before `start_run`; `test_htmx_regenerate_of_an_unknown_plan_starts_nothing`. |
| 5 | Met | `run_progress` redirects to `run.plan_id`, which `start_run` now receives; AT-040 and the seed test. |
| 6 | Met | `test_a_failed_regenerate_offers_close_and_changes_nothing`, both cases: `build` failed with the message, Close, seed, message, slots and suggestions unchanged. A non-Mealie error after the commit is outside this criterion (M1). |
| 7 | Met | The synchronous branch is unchanged; existing `test_plan_editing` regenerate tests and AT-026. |
| 8 | Met | `plan.html`, `plan_grid.html`; `test_the_regenerate_form_targets_an_overlay_outside_the_grid`. |
| 9 | Met | `newest_first`, `summaries`, `plan_list.html`; newest-first, date-range and empty-list test. |
| 10 | Met | `active_create_plan_id`, read after the rows; hidden-until-ended (finish and fail) and regenerate-stays-listed tests. |
| 11 | Met | `GET /plans` is on the guarded pages router; `test_the_list_and_regenerate_require_a_session`. |
| 12 | Met | `plan_new.html`; AT-040. |
| 13 | Met, with the limit above | Colour, spacing and radius use tokens. The screenshots show no clipping or overflow, and the overlay covers the sticky phone actions (`z-index` 10 over 1). The browser test asserts `scrollWidth` and 44px link heights at 375px. The plan page changes are only form attributes and an empty container. |
| 14 | Met | Rerun, PASS 3/3. |

AT-026 (`test_f25_regenerate.py`) is not in the task's diff. The only acceptance test file changed
is AT-040's own. The diff stat lists no file under `.github/`.

## Correctness Pass Findings

1. **Failure after Regenerate has committed** (`pages.py:407`, `run_regenerate`): confirmed by
   reading, not reproduced; Medium (M1). Mealie and search errors during discovery are handled
   inside `discover`, so only an unforeseen error reaches this. The plan lists it as a known risk.
   The stated 404 on stale Clear or Swap may not always happen: SQLite can reuse the deleted slot
   ids, in which case a stale button would act on a new slot. Reloading fixes the page either way.
2. **A failed poll stops polling** (`run_overlay.html:3`): confirmed, Medium (M2). Pre-existing
   (T050 M1). `base.html` does not swap 4xx or 5xx replies, and the `load` trigger is re-armed only
   by a swap.
3. **Launcher raises** (`runs.py:49`): confirmed, Low (L1). Pre-existing (T050 L2); it needs
   `Thread.start` to fail.
4. **Hard-coded 560px and 44px** (`app.css`): rejected. The plan names both values, `app.css`
   already writes them literally elsewhere, and colour, spacing and radius use tokens.

Build's note that `factory/validate screens` is not configured: reproduced. It is a factory
configuration gap, not a defect of this task; see the limit under Verdict.

## Issues

Blocking: none.

Non-blocking:

- **M1 (Medium)** `services/plan_run.py` `run_regenerate`: an unexpected error after
  `plans.regenerate` commits shows the run as failed, and Close reveals the old grid although the
  new plan is stored. Save to Mealie would then write slots the user has not seen. Does not block:
  it needs an unforeseen non-Mealie error, and the plan accepted it as a risk.
- **M2 (Medium)** `web/templates/partials/run_overlay.html:3`: one failed `GET /runs/{id}` leaves a
  full-page overlay with no Close, now also on the plan page. Does not block: pre-existing, needs a
  network or server failure, the work carries on, and reloading clears it.
- **L1 (Low)** `web/routes/runs.py` `start_run`: if the launcher raises, the run stays `running`
  until restart, and later Make plan or Regenerate requests show it. Does not block: needs thread
  exhaustion.
- **L2 (Low)** `tests/integration/test_classification_plan.py`
  `test_the_partial_and_the_full_page_render_the_same_notice`: with the HTMX header removed it
  compares two full pages, so it no longer checks the partial that its name describes. Does not
  block: the change follows the plan, and the template is unchanged for this notice.

## Test Coverage Review

Criteria 1 to 6 and 8 to 12 have tests that would fail without the change (AT-040, the new tests
in `test_run_routes.py` and `test_plan_run.py`). Criterion 7 is held by existing tests.
Criterion 13 has `test_regenerate_overlay_and_plan_list_fit_the_screen`.

The other edits to existing tests follow from HTMX Regenerate now returning the overlay. The
discovery and insights tests keep their assertions on the synchronous path. The same-test-ids test
now takes the partial from the slot options route.

Gaps, none blocking:

- No test pins the read-then-ask order in `PlanService.summaries`.
- No test covers an unexpected error after the regeneration commit, a failed poll or a raising
  launcher.
- The partial's classification notice is no longer compared with the full page's (L2).

## Follow-ups

Candidate follow-up task, "Harden the plan-run overlay" (merge with the one from T050):

- Treat a failure after the plan is stored as finished, or reload the plan page on Close (M1).
- Keep polling, or offer a reload control, after a failed poll (M2).
- Mark the run failed if the launcher raises (L1).
- Point the classification notice test at an HTMX route that returns the plan partial (L2).

Separately, `factory/validate screens` is not configured in `factory.toml`.
