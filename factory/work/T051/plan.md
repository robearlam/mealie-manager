# T051 — Regenerate overlay and plan list: Plan

Task: T051. Run: RUN-2026-12-02-T051-PLAN. Base commit: 5c6831b.
Binding: ADR-015. PRD 005 N1 (`factory/prds/005-mealie-manager-plan-run-fixes.md`), intake
conflicts 1 and 3 (`factory/increments/5/intake.md`).

## Goal

**Regenerate** with HTMX runs in the background behind the same progress overlay as Make plan,
without the `read` step and with `sort` shown skipped. A minimal plan list at `GET /plans`,
linked from the plan form page, lets the user find a plan whose page was closed. This also fixes
the T050 carry-forward: the unknown-run redirect to `/plans` currently answers 405.

## Acceptance Criteria

PRD acceptance tests: **AT-040** (`tests/acceptance/test_f39_regenerate_and_plan_list.py`).
**AT-026** (`test_f25_regenerate.py`) must pass unchanged.

1. Both AT-040 tests pass with only the skip markers (and the then-unused `import pytest`)
   removed; `AT-040` is `enabled = true` in `factory/backlog/acceptance.toml`.
2. `POST /plans/{id}/regenerate` with `HX-Request: true` returns 200 with the overlay partial,
   titled "Regenerating your plan": no `run-step-read`; `run-step-sort` is `skipped` already in
   this first reply; `build`, `search`, `check` follow. The launcher is called once, and nothing
   in the plan changes until the job runs.
3. A form `seed` is honoured on the HTMX path as on the synchronous one (a bad value is ignored).
4. The same request for an unknown plan is 404; no run is registered and nothing is launched.
5. A finished run's `GET /runs/{id}` answers `HX-Redirect: /plans/{plan_id}`.
6. A failed Regenerate (Mealie error while building, or Mealie not connected) shows `build` as
   `failed` with the error's message, offers **Close** (`run-back`), and leaves the plan's seed,
   slots, suggestions and stored discovery message unchanged.
7. Without `HX-Request`, Regenerate behaves exactly as today (full page, same errors and 404).
8. On the plan page the Regenerate form targets `#run-overlay`, which sits outside `#plan-grid`.
9. `GET /plans` lists stored plans newest first, each in `plan-list-item-<id>` with the text
   `<start ISO> to <end ISO>` as a link to `/plans/<id>`, inside `plan-list`. No other actions.
   With no plans it says "No plans yet".
10. The plan of a Make plan run that is still running is not listed; it is listed once the run has
    ended (finished or failed). A plan being regenerated stays listed.
11. Both `GET /plans` and the HTMX Regenerate require login (`/login`, or `HX-Redirect: /login`).
12. The plan form page has a `plans-link` to `/plans`.
13. The overlay and list use tokens only and work at 1280px and 375px, light and dark, with no
    horizontal scroll; the list links and `plans-link` are at least 44px high on phones. The plan
    page looks as before.
14. `factory/validate all` passes.

## Design

### HTTP surface

| Route | Behaviour |
|---|---|
| `POST /plans/{plan_id}/regenerate`, `HX-Request: true` | `plans.get(plan_id)` is None: 404. Else start a `REGENERATE` run with `plan_id` and return the overlay (the active run's overlay if one is already running). |
| same, without the header | unchanged |
| `GET /plans` (new, in `pages.py`, so guarded by `GUARDED_ROUTERS`) | 200, `pages/plan_list.html` |

Check the header before calling `run_regenerate`. The sync branch stays as it is.

### Run model (`services/plan_run.py`)

- `regenerate_work(plan_id: int, seed: int | None) -> RunWork`, beside `create_work`; it calls
  `run_regenerate(plans, finder, plan_id, seed, reporter)`.
- `PlanRunRegistry.start`: for `RunKind.REGENERATE` the `sort` step is created `SKIPPED` (AT-040
  reads it before the job runs). `run_regenerate` keeps its own `skip(SORT)`.
- New `PlanRunRegistry.active_create_plan_id() -> int | None`: under the lock, the `plan_id` of
  the run that is `RUNNING` and of kind `CREATE`, else None.
- No change to `_perform` or `execute_run`.

`web/routes/runs.py`: `start_run(request, kind, work, plan_id: int | None = None)` passes
`plan_id` to `registry.start`. Rename `_registry` to `run_registry` so `pages.py` can use it.

### Plan list (no schema change)

- `PlanRepository.newest_first() -> list[Plan]`: order by `created_at` descending, then `id`
  descending (tests use a `FixedClock`, so the tie-break matters).
- `services/planning.py`: frozen, slotted `PlanSummary(id: int, start: dt.date, end: dt.date)`
  and `PlanService.summaries(hidden: Callable[[], int | None]) -> tuple[PlanSummary, ...]`.
  It reads the rows first, **then** calls `hidden()` and drops that id. This order matters: read
  the other way round, a run could store its plan between the two reads and the plan would be
  listed while the run is still active. `end = start_date + timedelta(days - 1)`.
  Do not build `PlanView`s for the list.
- Handler: one call, `service.summaries(run_registry(request).active_create_plan_id)`, then
  render. No Mealie request is made.

### UI

`pages/plan.html`: add `<div id="run-overlay"></div>` after the `plan_grid.html` include (not in
the partial, which is swapped and is a CSS grid).

`partials/plan_grid.html`, Regenerate form only: keep `method`, `action`, `hx-post` and
`data-testid`; set `hx-target="#run-overlay"`, `hx-swap="innerHTML"`,
`hx-disabled-elt="find button"`.

`partials/run_overlay.html`: no change expected. It already has the regenerate title, **Close**,
and loops over the run's steps.

`pages/plan_new.html`: inside `.plan-main`, after the form include:
`<p class="plans-link"><a href="/plans" data-testid="plans-link">See your plans</a></p>`.

New `pages/plan_list.html` (extends `base.html`; the nav already marks Plan as current):

```
{% block title %}Your plans{% endblock %}
h1                  "Your plans"
ul.plan-list        data-testid="plan-list"          (always rendered)
  li                data-testid="plan-list-item-<id>"
    a.data          href="/plans/<id>"   "2026-12-01 to 2026-12-07"
p.hint              "No plans yet"                   (only when empty)
p > a               href="/"  "Plan your meals"
```

`app.css` (tokens for colour, spacing, radius): `.plan-list` has no list style or padding, is a
column with `--space-2` gap, max-width 560px; its links are `display: flex`, `align-items:
center`, `min-height: 44px`, padding `0 var(--space-4)`, `--surface`, 1px `--line`,
`--radius-sm`. `.plans-link a` and the list page's "Plan your meals" link are `inline-flex` with
`min-height: 44px`. Focus comes from the global `:focus-visible` rule.

Mockup: `plan-review.png` shows the plan page the overlay opens from. The Regenerate and Save
buttons keep their markup classes and placement; only the form's htmx attributes and an empty
container change. Other differences between today's page and the mockup are not this task's.
The overlay and list have no mockup.

## Approach

Reuse what T050 built (`run_regenerate`, step reporting, registry, overlay, `/runs` routes). Add
only the HTMX branch, the work factory, the list query and page. No new dependency, no migration.

Files (under `src/mealie_manager/` unless they start with `tests/` or `factory/`):
- changed: `services/plan_run.py`, `services/planning.py`, `db/repositories.py`,
  `web/routes/pages.py`, `web/routes/runs.py`, `web/templates/pages/plan.html`,
  `web/templates/pages/plan_new.html`, `web/templates/partials/plan_grid.html`,
  `web/static/app.css`
- new: `web/templates/pages/plan_list.html`
- tests: see Test Plan; `tests/acceptance/test_f39_regenerate_and_plan_list.py`,
  `factory/backlog/acceptance.toml`

## Slices

1. Registry (`sort` skipped for regenerate, `active_create_plan_id`) and `regenerate_work`;
   update `tests/integration/test_plan_run.py`.
2. HTMX branch on the regenerate route, `start_run` argument, `plan.html` and `plan_grid.html`;
   update the old HTMX Regenerate tests; add run-route tests.
3. Repository query, `summaries`, `GET /plans`, template, `plans-link`; tests.
4. CSS and the browser layout test.
5. Enable AT-040, set the manifest flag, run `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1, 2, 5, 9, 10 (finished), 12 | AT-040 |
| AT-026 | `test_f25_regenerate.py`, untouched |
| 2, 3 | `test_run_routes`: HTMX regenerate with `seed=424242` holds one job, plan unchanged before it runs, seed stored after |
| 4 | `test_run_routes`: HTMX regenerate of plan 9999 is 404, `jobs == []`, and a following Make plan still starts a new run |
| 6 | `test_run_routes`: make a plan with a suggestion, set a stored `discovery_status`, fail Mealie (the `MockTransport` pattern already in the file), run the job: `build` failed with the message, `run-back` reads "Close", seed, slot rows, suggestion rows and status unchanged |
| 7 | existing `test_plan_editing` regenerate tests (no header) |
| 8 | `test_run_routes`: the plan page's `regenerate` form has the three attributes and `id="run-overlay"` appears once, after `#plan-grid` closes |
| 9 | `test_run_routes`: two plans with the same `created_at` list newest first with the right date ranges; empty list shows "No plans yet" and no items |
| 10 | `test_run_routes`: hold a Make plan job and call `GET /plans` while its plan is stored but the run is active (wrap the finder so its `find` call requests the list from inside the job, or set the state with `app.state.runs.start` and `reporter(...).planned(id)`; the second is simpler and preferred): not listed; after `finish` or `fail`, listed. An active regenerate run's plan is listed |
| 11 | `test_run_routes`: `GET /plans` and HTMX regenerate without a session, as in `test_run_routes_require_a_session` |
| 13 | `tests/browser/test_run_overlay.py`, one test parametrized (1280 light, 375 dark): make a plan, hold the launcher, press Regenerate, check the overlay is visible with no `run-step-read` while `plan-grid` is still behind it, screenshot, run the job, wait for the page; then open the list through `plans-link`, check `scrollWidth <= width` and link height at 375, screenshot |
| 14 | `factory/validate all` |

Existing tests to change (they expect the synchronous reply to an HTMX Regenerate):

- `test_plan_discovery_routes.py` `test_regenerate_clears_and_reruns_discovery` and
  `test_regenerate_shows_the_provider_failure`: drop `headers=HX`; assertions unchanged.
- `test_plan_insights.py` `test_regenerate_keeps_the_summary_consistent`: drop `headers=HX`.
- `test_classification_plan.py` (the ingredient/recipe notice test that posts regenerate with
  `HX-Request`, near line 182): drop the header and the `"<html" not in` assertion.
- `test_plan_editing.py` line 250: replace the "no `<html`" assertion with one that the HTMX
  reply contains `data-testid="run-overlay"`; replace the launcher with a held list and run the
  job.
- `test_plan_routes.py` `test_page_and_swapped_partial_keep_the_same_test_ids`: get the partial
  from `GET /plans/{pid}/slots/{slot_id}/options` with `HX-Request` (no mutation, same partial).
- `test_plan_run.py` `test_done_keeps_a_warning_and_a_regenerate_run_has_no_read_step`:
  `run.steps[0]` is now `sort`, which starts `skipped`. Assert that, and make the
  "snapshot did not change" check on `run.steps[1]` (`build`, waiting).

Unit and integration tests hold jobs through `app.state.run_launcher`; every held job is run
before the test ends. No sleeps.

## Risks

- An unexpected (non-Mealie) error after the slots were replaced would show a failed overlay over
  a stale plan page, whose slot ids no longer exist; reloading fixes it. This is T050 follow-up
  L1 and is not fixed here. A Mealie error cannot cause it.
- The other T050 follow-ups (failed poll, launcher raising, found count clamp, `hx-validate`
  message) now also apply to Regenerate and stay out of scope.
- If a run is already active, Regenerate shows that run (possibly another plan's) and does not
  queue (ADR-015).
- A tiny window remains between a Make plan run's commit and `reporter.planned`, in which the plan
  could be listed. It is harmless (the plan exists) and not worth a new hook.
- The list is not paginated; acceptable for a single household.

## Decisions

- A regenerate run is created with `sort` already `skipped` — the first overlay must show it, and
  AT-040 reads it before the job runs.
- `GET /plans` reads the plans before asking the registry which to hide — the other order can list
  an active run's plan.
- "Newest first" means by creation time, then id — not by the plan's start date; it is the plan
  just made that the user is looking for.
- Only an active Make plan run hides a plan; a plan being regenerated, or left by a failed run, is
  listed — it exists and can be opened.
- List page wording is "Your plans", "No plans yet", "Plan your meals", and the link reads "See
  your plans" — the PRD gives no wording.
- `plans-link` sits below the form — it leaves the `new-plan.png` layout above it unchanged.
- The list is not paginated or limited — the scope is date range and link only.
- A small browser layout test is added for the Regenerate overlay and the list — QA needs
  screenshots for the screen criterion; the full flows remain T052's.
