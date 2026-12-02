# T050 — Make plan progress overlay: Build

Task: T050. Run: RUN-2026-12-02-T050-BUILD. Base commit: 9dfda05c36b3fedaef29f45ebde3901a946cd95f.

## Summary

Make plan over HTMX now starts a background run and shows the five-step overlay, then opens the
plan. `POST /plans` without HTMX and the synchronous Regenerate go through the same
orchestration in `services/plan_run.py`. The discovery message is stored in
`plans.discovery_status` and replaces the session flash. All plan slices are done, with no new
dependency, schema change or CI change.

Carry-forward (`hx-validate` and inherited `hx-include`), checked in Chromium by
`tests/browser/test_run_overlay.py`:
- Editing a field and then clicking Make plan, or pressing Enter, sends exactly one HTMX
  `POST /plans` with the edited value, and the plan opens.
- An out-of-range value halts the request (`htmx:validation:halted`) and no run starts.
- **Limit:** the halt is silent. The vendored HTMX calls `checkValidity` but never
  `reportValidity`, so the browser shows no validation bubble, unlike the old native submit.
  The plan's attributes were kept as written. In normal use the form's change re-render already
  replaces out-of-range values with defaults, so this is hard to reach.

One ordering difference from the plan: `PlanService.regenerate` reports the classification
warning on `build` after generating and committing, not before. With the warning set first, a
Mealie error during generation would have found no running step and marked `search` as failed.

## Files Changed

New:
- `src/mealie_manager/services/progress.py`
- `src/mealie_manager/services/plan_run.py`
- `src/mealie_manager/web/routes/runs.py`
- `src/mealie_manager/web/templates/partials/run_overlay.html`
- `tests/integration/test_plan_run.py`
- `tests/integration/test_run_routes.py`
- `tests/browser/test_run_overlay.py` (added for the carry-forward and the layout check)

Changed:
- `src/mealie_manager/services/{classification,planning,suggestion}.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/web/routes/pages.py`, `web/deps.py`, `main.py`, `messages.py`
- `src/mealie_manager/web/templates/pages/plan_new.html`, `partials/plan_form.html`
- `src/mealie_manager/web/static/app.css`
- `tests/acceptance/test_f38_progress_overlay.py` (skip markers and unused import removed only)
- `factory/backlog/acceptance.toml`

Overlay labels, state words and titles are in the template. Only "Something went wrong" is in
`messages.py`, as no test or service needs the others from there.

## Validation Evidence

`factory/validate all`, final run: PASS (3/3).
- lint: PASS (ruff check clean, 222 files formatted)
- typecheck: PASS (mypy, no issues in 217 source files)
- test: PASS (1610 passed, 22 skipped, 9 deselected)

The skips are the contract tests (`MEALIE_TEST_URL` not set) and pending acceptance tests of
other tasks.

One earlier `factory/validate all` run failed (1 failed, 1608 passed). The new phone-width
browser test compared viewport coordinates, and the click had scrolled the page. It now
compares document coordinates.

Other commands: `uv run ruff format .`; `uv run pytest tests/browser/test_run_overlay.py`
(final: 6 passed).

Screen check: I read the browser test's screenshots (`test-results/`, not committed): 1280px
light waiting and failed, 375px dark waiting and mixed states. The overlay has no mockup and
uses tokens. The form's position and the page height are unchanged by the overlay container
(asserted before and during the run).

## Acceptance Tests Enabled

- AT-039 (`tests/acceptance/test_f38_progress_overlay.py`): five tests enabled and passing;
  `enabled = true` in `factory/backlog/acceptance.toml`.

## Assumptions and Follow-ups

- Follow-up: decide whether the silent validation halt needs a visible message. One option is
  to drop `hx-validate`, so the server's 422 shows the exact field messages in the form.
- An unknown run id redirects to `/plans`, which arrives with T051 (accepted in the task).
- `factory/decisions.md` (modified before this run) and `factory/work/T050/` are not part of
  the code commit.

## Standards Additions

None. The overlay `data-testid`s and `/runs` routes are already in the design standard.
