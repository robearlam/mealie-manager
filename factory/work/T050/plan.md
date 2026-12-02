# T050 — Make plan progress overlay: Plan

Task: T050. Run: RUN-2026-12-02-T050-PLAN. Base commit: 9dfda05c36b3fedaef29f45ebde3901a946cd95f.
Binding: ADR-015. PRD 005 N1 (`factory/prds/005-mealie-manager-plan-run-fixes.md`).

## Goal

Pressing **Make plan** shows a five-step progress overlay while the work runs in a background
thread, then opens the new plan. `POST /plans` without HTMX behaves as today. Both paths go
through `services/plan_run.py`.

## Acceptance Criteria

PRD acceptance test: **AT-039** (`tests/acceptance/test_f38_progress_overlay.py`).

1. AT-039's five tests pass with only the skip markers (and the then-unused `import pytest`)
   removed; `AT-039` is `enabled = true` in `factory/backlog/acceptance.toml`.
2. `POST /plans` with `HX-Request: true` and a valid form returns 200 with the overlay partial
   (`run-overlay`, `role="dialog"`, `aria-modal="true"`), five steps in order, one element with
   `hx-get="/runs/<id>"`, and no close control. The launcher is called once.
3. The same request with an invalid form returns 422, the `partials/plan_form.html` section with
   the exact field messages, `HX-Retarget: #plan-form`, `HX-Reswap: outerHTML`; no run starts.
4. `POST /plans` without HTMX answers 303 to `/plans/{id}`, never calls the launcher, and shows
   the same Mealie error and 422 pages as today.
5. Every step shows its state as text (`Waiting`, `Running`, `Done`, `Skipped`, `Warning`,
   `Failed`) and as `data-state`.
6. Without a provider with a model, `sort`, `search`, `check` are skipped from the start of the
   job. With target 0, `search` and `check` are skipped once the plan is built. With nothing
   pending, `sort` is skipped.
7. Classification failure: `sort` is `warning` with the plan page's message; later steps run.
8. A web-search error (first or follow-up request): `search` is `warning` with its message.
   `check` is `skipped` if the first request failed, else `done`. A Mealie error while checking
   makes `check` `warning`. A shortfall alone leaves `check` `done`.
9. `check` shows `<n> of <target> found` (`run-found`).
10. A `MealieError` that stops the plan fails the running step with its `user_message`, stores no
    plan, and offers **Back to the form** (`run-back`). Dismiss returns an empty body.
11. A second start while a run is active returns that run's overlay and launches nothing.
12. An unexpected worker error ends the run `failed` with "Something went wrong"; the log holds
    the error type only (no message, no traceback).
13. `GET /runs/{unknown}` answers `HX-Redirect: /plans`. A finished run answers
    `HX-Redirect: /plans/{id}`. Both `/runs` routes require login.
14. The discovery message is stored in `plans.discovery_status`, shows on the first plan page
    render only, and no session flash remains. Find more shows its result and leaves nothing
    stored.
15. The overlay uses tokens only, works at 1280px and 375px, light and dark. The plan form page
    looks as before (the overlay container adds no space).
16. No test sleeps to wait for a step; no SQLite write transaction is held across a network
    call; `factory/validate all` passes (existing browser flows included).

## Design

### Run model and reporter

New `services/progress.py` (no service imports, so planning, classification and suggestion can
import it without a cycle with `plan_run`):

```python
class RunStep(StrEnum): READ="read"; SORT="sort"; BUILD="build"; SEARCH="search"; CHECK="check"
class StepState(StrEnum): WAITING, RUNNING, DONE, SKIPPED, WARNING, FAILED  # lower-case values

class ProgressReporter(Protocol):
    def start(self, step: RunStep) -> None: ...
    def done(self, step: RunStep) -> None: ...      # does not overwrite WARNING
    def skip(self, step: RunStep) -> None: ...
    def warn(self, step: RunStep, message: str) -> None: ...
    def found(self, count: int, target: int) -> None: ...
    def planned(self, plan_id: int) -> None: ...

class NullReporter: ...                              # no-op implementation, the default
NO_PROGRESS: ProgressReporter = NullReporter()
```

### `services/plan_run.py`

- `run_create(plans, finder, request, reporter=NO_PROGRESS) -> int`:
  `plan_id = plans.create(request, reporter)`; `reporter.planned(plan_id)`; discover with
  `max_requests=MAX_SEARCH_REQUESTS` (if `finder is None`, skip `search` and `check`);
  `plans.set_discovery_status(plan_id, status)`; return the id. `MealieError` propagates.
- `run_regenerate(plans, finder, plan_id, seed, reporter=NO_PROGRESS) -> bool`: skip `sort`,
  `plans.regenerate(plan_id, seed, reporter)`; False for an unknown plan; then `planned`,
  discover and store the status (None clears the old one). A `MealieError` from regenerate
  changes nothing, including the stored status.
- `RunKind(StrEnum)`: `create`, `regenerate`. `RunStatus(StrEnum)`: `running`, `finished`,
  `failed`.
- Frozen snapshots: `StepView(step, state, message: str | None)`,
  `RunView(id, kind, status, plan_id, steps: tuple[StepView, ...], found: int | None,
  target: int | None)`.
- `PlanRunRegistry` (all access under one `threading.Lock`; returns snapshots, never live
  objects):
  - `start(kind, plan_id=None) -> tuple[RunView, bool]`: the active run and `False` if one is
    running, else a new run (`secrets.token_urlsafe`) and `True`. The check and the insert are
    one locked operation. Create runs have all five steps; regenerate runs omit `read`.
  - `get(run_id) -> RunView | None`
  - `reporter(run_id) -> ProgressReporter`: writes into that run; calls for a step the run does
    not list are ignored.
  - `finish(run_id)`, `fail(run_id, message)`. `fail` marks the running step failed; if none is
    running, the first waiting step; if none is waiting, the last step.
  - Keeps only the last 10 finished or failed runs; the active run is never pruned.
- `type RunLauncher = Callable[[Callable[[], None]], None]`; `launch_in_thread(job)` starts
  `threading.Thread(target=job, daemon=True)`.
- `RunEnvironment` (frozen dataclass): `session_factory`, `secret_key`, `mealie_transport`,
  `finder_factory`, `classifier_factory`, `clock`.
- `build_plan_service(session, client, providers, clock)` and
  `build_suggestion_service(session, client, providers, clock) -> SuggestionService | None`:
  the shared builders. `web/deps.py` `get_plan_service` and `get_suggestion_service` call them.
- `execute_run(env, registry, run_id, work)`: the job body. It opens its own session, builds
  `ProviderService`, reads `MealieSettingsService(...).connection()`, opens a `MealieClient`
  (or `nullcontext(None)`), builds both services, and when `providers.active_name() is None`
  skips `sort`, `search`, `check` on the reporter before doing the work. `work` is a callable
  `(plans, finder, reporter) -> None` (a `partial` over `run_create` with the `PlanRequest`).
  On success `finish`. `except MealieError` gives `fail(run_id, exc.user_message)`.
  `except Exception` (the second allowed one) logs
  `"Plan run failed: error=%s", type(exc).__name__` and gives `fail(run_id, RUN_FAILED)`.
  The session and client are closed by their `with` blocks. Split helpers to stay under about
  40 lines each.

### Service reporting

- `PlanService.create(request, reporter=NO_PROGRESS)`: `start(READ)`, refresh, `done(READ)`,
  classify (reports `SORT`), `start(BUILD)`, planner and store, commit, `done(BUILD)`.
  `start(BUILD)` must come before `_generate` (AT-039 observes it at the mealplans request).
- `PlanService.regenerate(plan_id, seed=None, reporter=NO_PROGRESS)`: after the unknown-plan
  check, `start(BUILD)`, refresh, classify with no reporter; if it failed,
  `warn(BUILD, message)`; generate, commit, `done(BUILD)`.
- `ClassificationService.classify(reporter=NO_PROGRESS)`:
  - no provider with a model: `skip(SORT)`.
  - classifier cannot be built: `start(SORT)`, `warn(SORT, message)`; result unchanged.
  - nothing pending (no new or changed recipe and no unlabelled ingredient key): `skip(SORT)`,
    no request. Factor the pending computation out of `_run` so both use it.
  - otherwise `start(SORT)`, run, then `warn(SORT, message)` or `done(SORT)`.
  - `PlanService` without a classification service skips `SORT` itself.
  - Add `failure_message(result, provider_name) -> str | None` here (recipe message wins).
    The reporter and `PlanService.regenerate` use it with `providers.active_display_name()`.
    `pages._classify_text` stays as it is (it reads stored plan flags).
- `SuggestionService.discover(plan_id, max_requests=1, reporter=NO_PROGRESS)`:
  - every early return (no provider, unknown plan, target 0, `finder()` is None) first does
    `skip(SEARCH)`, `skip(CHECK)`.
  - `start(SEARCH)` before building the finder and asking.
  - after the first reply: `done(SEARCH)`, `start(CHECK)`, `found(0, target)`.
  - after each URL is considered: `found(run.stored, target)`.
  - `check` stays running during follow-up searches; `done(CHECK)` when the loop ends.
  - Mealie error string from `_process`: `warn(CHECK, error)`.
  - `LlmError`: `warn(SEARCH, exc.user_message)`, then `skip(CHECK)` if no reply ever arrived,
    else `done(CHECK)`. Track this with a flag on `_Run`.
  - The per-suggestion commit at `_consider` already satisfies the SQLite rule; keep it.

### Discovery message (data model)

Column `plans.discovery_status` already exists (revision `0009`); no migration.
`PlanRepository.set_discovery_status(plan_id, value)`.
`PlanService.set_discovery_status(plan_id, message)` writes and commits.
`PlanService.take_discovery_status(plan_id) -> str | None` returns the stored text and, if there
was one, clears it and commits.

### Routes (HTTP surface)

- `POST /plans`, after `PlanForm` validation:
  - HTMX + invalid: render `FORM_PARTIAL`, 422, headers `HX-Retarget: #plan-form`,
    `HX-Reswap: outerHTML`.
  - HTMX + valid: `registry.start(RunKind.CREATE)`; only if new, call
    `request.app.state.run_launcher(job)`; render `partials/run_overlay.html` with the run (the
    active one otherwise). Read `app.state` (launcher, transport, factories, clock) at request
    time: AT-039 replaces `run_launcher` and `mealie_transport` after `create_app`.
  - not HTMX: `run_create(service, finder, plan_form.to_request())`; `MealieError` renders the
    page as today; 303 to the plan.
- `GET /plans/{plan_id}`: `discovery_status=service.take_discovery_status(plan_id)`.
- `POST /plans/{plan_id}/regenerate` (still synchronous, HTMX or not, until T051):
  `run_regenerate(...)`, then render with `take_discovery_status(plan_id)`. Errors and 404 as
  today.
- `POST /plans/{plan_id}/suggestions/find`: after discovery call
  `plans.take_discovery_status(plan_id)` and discard it; show the fresh result as today.
- Remove `FLASH_KEY` and `_discover`.
- New `web/routes/runs.py`, added to `GUARDED_ROUTERS`:
  - `GET /runs/{run_id}`: unknown gives 204 with `HX-Redirect: /plans`; finished gives 204 with
    `HX-Redirect: /plans/{plan_id}`; running or failed renders the overlay partial.
  - `GET /runs/{run_id}/dismiss`: 200, empty HTML body. No registry change.
- `main.py`: `app.state.runs = PlanRunRegistry()`,
  `app.state.run_launcher = overrides.run_launcher or launch_in_thread`,
  `Overrides.run_launcher: RunLauncher | None = None`.

### UI

`plan_new.html`: `<div id="run-overlay"></div>` after the closing `.plan-layout` div (outside
the flex layout and outside the form).

`plan_form.html`, the Make plan button:

```html
<button type="submit" hx-post="/plans" hx-target="#run-overlay" hx-swap="innerHTML"
        hx-validate="true" hx-disabled-elt="this">Make plan</button>
```

The form keeps `method="post" action="/plans"` and its `hx-get` re-render. The button inherits
`hx-include="this"` from the form, which is harmless. `hx-validate` keeps today's native
min/max checks.

`partials/run_overlay.html`:

```
div.run-overlay  data-testid="run-overlay" role="dialog" aria-modal="true"
                 aria-labelledby="run-title"
                 (running only) hx-get="/runs/{id}" hx-trigger="load delay:700ms"
                                hx-target="this" hx-swap="outerHTML"
  div.run-panel
    h2#run-title     "Making your plan" | "Regenerating your plan"
    ol.run-steps
      li.run-step    data-testid="run-step-<name>" data-state="<state>"
        span.run-icon   aria-hidden="true", empty (drawn by CSS)
        span.run-label  step label
        span.run-state  state word
        p.run-message   data-testid="run-step-message"   (only with a message)
        span.run-found  data-testid="run-found"          (check step, target known, not
                                                          skipped; "<n> of <target> found")
    (failed only) button type="button" data-testid="run-back"
                  hx-get="/runs/{id}/dismiss" hx-target="#run-overlay" hx-swap="innerHTML"
                  "Back to the form" (create) | "Close" (regenerate)
```

Labels, exactly: `read` "Reading recipes from Mealie", `sort` "Sorting recipes into meals",
`build` "Building the plan", `search` "Searching the web for new recipes", `check` "Checking web
recipes with Mealie". Strings (labels, state words, titles, buttons, "Something went wrong",
"{found} of {target} found") go in `mealie_manager/messages.py` or the template; those that
tests or services use go in `messages.py`. Do not use `role="status"` inside the overlay. No new
inline script.

`app.css` (tokens only for colour, spacing, radius):
- `.run-overlay`: `position: fixed; inset: 0; z-index: 10` (above the sticky `.plan-actions`),
  flex centred, `overflow: auto`, padding `--space-4`, background
  `color-mix(in srgb, var(--ground) 85%, transparent)`.
- `.run-panel`: max-width 440px, width 100%, `margin: auto`, `--surface`, 1px `--line`,
  `--radius-md`, `--shadow-card`, padding `--space-6`.
- `.run-steps`: no list style or padding, column with `--space-3` gap. `.run-step`: grid of
  icon, label, state; message and found count on a second row under the label;
  `overflow-wrap: anywhere`.
- `.run-icon`: 20px circle. waiting: 2px `--line` border. running: 2px `--line` border with
  `--basil` top, CSS spin animation. done: `--success-tint` fill, `--success` "✓". skipped:
  `--ink-muted` "–" and muted label. warning: `--saffron-tint` fill, 2px `--saffron` border,
  `--ink` "!". failed: `--danger-tint` fill, `--danger` "✕"; message in `--danger`.
- `@media (prefers-reduced-motion: reduce)`: no spin.
- The Back button uses `.btn-secondary`; the global phone rule already gives it 44px.

Mockup: `new-plan.png` covers only the page behind, which must not change. The overlay follows
the design standard and tokens.

## Approach

One orchestration (`run_create`, `run_regenerate`) with an optional reporter, used by the
synchronous routes and by a daemon thread; in-memory registry; HTMX polling. No new dependency
and no schema change.

Files:
- new: `services/progress.py`, `services/plan_run.py`, `web/routes/runs.py`,
  `web/templates/partials/run_overlay.html`, `tests/integration/test_plan_run.py`,
  `tests/integration/test_run_routes.py`
- changed: `services/{planning,classification,suggestion}.py`, `db/repositories.py`,
  `web/routes/pages.py`, `web/deps.py`, `main.py`, `messages.py`,
  `web/templates/pages/plan_new.html`, `web/templates/partials/plan_form.html`,
  `web/static/app.css`, `tests/acceptance/test_f38_progress_overlay.py`,
  `factory/backlog/acceptance.toml`

All paths under `src/mealie_manager/` unless they start with `tests/` or `factory/`.

## Slices

1. `services/progress.py`; reporter arguments on classification, planning and suggestion, with
   unit-style service tests using a recording reporter. Existing tests stay green.
2. `plan_run.py` orchestration (`run_create`, `run_regenerate`, builders) and the stored
   discovery message; switch the synchronous routes to it and drop the session flash.
3. Registry, launcher, `execute_run`; registry and worker tests.
4. Routes (`HX-Request` branch, `runs.py`, `main.py` wiring), overlay template, button
   attributes, `messages.py`.
5. CSS; check at 1280px and 375px, light and dark.
6. Enable AT-039, set the manifest flag, run `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1, 2, 5, 6, 7, 9, 10, 13 (finished) | AT-039 |
| 3 | `test_run_routes`: HTMX invalid form: 422, exact messages, both headers, no job held |
| 4 | AT-039 no-JavaScript test; existing `test_plan_routes` |
| 5 | `test_run_routes`: each rendered step contains its state word; no `run-back` while running |
| 6 | `test_run_routes`: suggestion count 0 (no empty slot) gives `search`, `check` skipped; `test_plan_run`: nothing pending gives `sort` skipped and no classifier request |
| 8 | `test_run_routes`: rejected key at search: `search` warning with message, `check` skipped; `test_plan_run` (recording reporter): follow-up LLM error gives `search` warning, `check` done; Mealie error while scraping gives `check` warning; shortfall leaves `check` done |
| 10 | `test_run_routes`: Mealie error at the mealplans request fails `build`, no plan stored |
| 11 | `test_run_routes`: two HTMX posts give the same run URL and one held job |
| 12 | `test_run_routes`: `plan_meals` monkeypatched to raise `RuntimeError("secret text")`: state failed, "Something went wrong", `caplog` has `RuntimeError` and not "secret text" |
| 13 | `test_run_routes`: unknown id gives `HX-Redirect: /plans`; both routes redirect without a session, with and without HTMX |
| 14 | existing `test_plan_discovery_routes` (flash-once and regenerate tests); add: a held HTMX run's message shows on the first plan view only; Find more leaves the column null |
| registry | `test_plan_run`: one active run, pruning to 10, `fail` step choice, `done` keeps `warning`, regenerate run has no `read` |
| `run_regenerate` | `test_plan_run`: `sort` skipped, classification failure warns `build`, unknown plan returns False |
| 15 | manual check against the design standard; existing CSS/token tests |
| 16 | existing browser flows (real thread through `live_server`); `factory/validate all` |

Tests hold jobs by replacing `app.state.run_launcher` with `list.append` and run them in the
test thread. Every held job is run before the test ends, except where the test only inspects
the initial overlay; run it then too. No `sleep`, no real thread in unit or integration tests
(`launch_in_thread` is covered by the browser flows).

## Risks

- Browser flows now go through a real thread and 700ms polling. They wait on `plan-grid`, which
  should be enough; if one is flaky, raise that expectation's timeout, never sleep. A browser
  test must not end while its run is still active.
- The form's `hx-get` on change and the button's `hx-post` share a form: verify in a browser
  that editing a field then clicking Make plan, and pressing Enter in a field, both start a run.
- `GET /plans` does not exist until T051, so an unknown run id lands on an error (accepted in
  the task notes).
- A failed poll (network blip) stops polling; reloading the page and pressing Make plan again
  returns the active run's overlay.
- The overlay is not a focus trap (ADR-015); a second activation returns the active run.
- Worker and request threads share SQLite; keep every write followed by a commit before the
  next network call.

## Decisions

- The reporter protocol lives in `services/progress.py`, not `plan_run.py` — `plan_run` imports
  the services that need the protocol, so defining it there would be a cycle.
- The reporter has `planned(plan_id)` — the registry needs the id as soon as the plan exists,
  for the redirect and for T051's list.
- AI-off skips are set by the worker before the work starts; target-0 skips are set after
  building — the target depends on the empty slots.
- A failure with no step running marks the first waiting step, else the last — the overlay must
  always show a failed step.
- A follow-up search failure leaves `check` done; a first-request failure skips it — ADR-015
  names only the `search` state.
- Overlay titles are "Making your plan" and "Regenerating your plan" — the PRD gives none and a
  dialog needs a name.
- State words are Waiting, Running, Done, Skipped, Warning, Failed — they mirror the PRD's state
  names.
- The warning step uses `--saffron` and `--saffron-tint` — the PRD asks for amber and no other
  amber token exists, although saffron otherwise means shared ingredients.
- Finished and unknown runs answer 204 with `HX-Redirect` — no body is needed.
- The synchronous Regenerate and Find more routes take (clear) the stored message when they show
  a result — otherwise it would show a second time.
- `run_regenerate` and its step reporting are built and tested now; the HTMX Regenerate path
  stays synchronous until T051 — the task puts only the overlay out of scope.
- The Make plan button sets `hx-validate="true"` — keeps the browser's field checks that a
  native submit gave.
