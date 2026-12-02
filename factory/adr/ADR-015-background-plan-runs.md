# ADR-015: Background plan runs with a progress overlay

Date: 2026-12-02

## Status

Accepted (RUN-2026-12-02-PROJECT-ARCHREV)

Amends ADR-008 (the "single POST ... no background jobs" rule, for Make plan and Regenerate only),
ADR-002 (one new service module and route) and ADR-004 (one new `plans` column).

## Context

PRD 005 N1: Make plan and Regenerate show five steps in an overlay while the work runs, and the
work survives a closed or reloaded page. Without JavaScript behaviour stays as today. No new
service or dependency. The app is one uvicorn process with one SQLite file.

## Decision

**One orchestration, two callers** (`services/plan_run.py`). `run_create` and `run_regenerate` call
`PlanService` and then `SuggestionService`, report to a `ProgressReporter` (a protocol with a no-op
default) and store the discovery message on the plan. The synchronous routes and the background
worker both call them. `PlanService`, `ClassificationService` and `SuggestionService` take the
reporter as an optional argument. Routes hold none of this logic.

**Which path.** `HX-Request: true` on `POST /plans` or `POST /plans/{id}/regenerate` starts a run
and returns the overlay partial. Without it, today's synchronous behaviour. Form validation and the
unknown-plan 404 happen before a run starts. A 422 on the HTMX create path returns the form partial
with `HX-Retarget: #plan-form` and `HX-Reswap: outerHTML`.

**Triggering.** The create form already carries `hx-get` (re-render on change), so `hx-post="/plans"`
goes on the **Make plan** button, targeting an `#run-overlay` container outside the form. The
Regenerate form targets the same container instead of `#plan-grid`. The submit controls use
`hx-disabled-elt`.

**Registry** (`PlanRunRegistry` in `services/plan_run.py`, one on `app.state`). Thread-safe and in
memory: run id (`secrets.token_urlsafe`), kind, plan id, and per step a state
(`waiting|running|done|skipped|warning|failed`) and message; plus the found and target counts. Only
the last 10 finished runs are kept. At most one run is active: a start while one is running returns
the active run's overlay (double clicks, second tab). A restart loses runs.

**Worker.** One daemon thread per run, started through a launcher that `create_app(overrides=...)`
can replace, so tests hold or run the job themselves. The thread builds its own session,
`MealieClient`, `ProviderService` and services (a builder shared with `web/deps.py`) and closes them
at the end; nothing from the request is shared. Values are passed in as domain objects. It is the
second allowed `except Exception` (after `main.py`): it logs the error type only, marks the running
step failed with "Something went wrong" (assumed wording) and ends the run.

**SQLite rule.** No write transaction may be open across a network call. In particular
`SuggestionService` commits after each stored suggestion (today it holds one across the next scrape).

**Routes** (guarded):
- `GET /runs/{run_id}`: the overlay partial. While running it re-requests itself
  (`hx-trigger="load delay:700ms"`, `outerHTML`). A finished run answers `HX-Redirect:
  /plans/{plan_id}`. A failed run has no trigger and shows **Back to the form** (create) or
  **Close** (regenerate, assumed wording). An unknown id answers `HX-Redirect: /plans`.
- `GET /runs/{run_id}/dismiss`: empty body that clears `#run-overlay`. The page underneath was never
  replaced, so what was entered is still there.
- `GET /plans`: the plan list, newest first, date range and link only. It leaves out the plan of a
  Make plan run that is still active. The plan form page links to it.

**Steps.**

| Step | Create | Regenerate | Skipped when |
|---|---|---|---|
| `read` | library refresh | not listed | never |
| `sort` | classification | always shown skipped | no provider with a model, or nothing pending (`ClassificationService` answers this without a request) |
| `build` | planner, history, store | also refresh and classification | never |
| `search` | first web-search request | same | no provider with a model, or target 0 |
| `check` | scraping, and any follow-up searches | same | `search` skipped, or the first request failed |

- A `MealieError` that stops the plan fails whichever step is running, with its `user_message`.
- Classification failure: `warning` with the plan page's message on `sort` (create) or `build`
  (regenerate).
- A web-search error: `search` turns `warning` with its message (also when a follow-up request
  fails). A Mealie error while checking turns `check` to `warning`.
- `check` shows "<n> of <target> found". A shortfall alone leaves it `done`.

**Discovery message.** New column `plans.discovery_status` (nullable text, revision `0009`). It
replaces the session flash: `run_create` and `run_regenerate` store it (Regenerate clears the old
one), and the first plan page render reads and clears it. So it still shows once, and survives a
closed overlay. Find more shows its result directly and clears any stored value.

## Consequences

- Progress is lost on restart; a half-finished run may leave a plan without suggestions.
- A second, different request made during a run is not queued; the user sees the active run.
- Save or edits made in another tab during a run rely on SQLite's default busy timeout and the
  short-transaction rule.
- The overlay covers the page but is not a focus trap, because no extra JavaScript is allowed.

## Alternatives Considered

- **Server-sent events or websockets:** need extra JavaScript or an HTMX extension.
- **Progress in SQLite:** more writes competing with the run; surviving a restart is not required.
- **Task queue (Celery, RQ):** a new service; the PRD says none.
- **FastAPI `BackgroundTasks`:** tied to the request lifecycle and its dependencies' teardown, and
  harder to hold in tests.
