# T051 — Regenerate overlay and plan list: Build

Run: RUN-2026-12-02-T051-BUILD. Commit: d34ec91.

## Summary

- `POST /plans/{id}/regenerate` with `HX-Request` starts a background `REGENERATE` run and returns
  the overlay; an unknown plan is 404 before a run is registered. Without the header it is
  unchanged.
- A regenerate run is created with `sort` already `skipped`. Added `regenerate_work` and
  `PlanRunRegistry.active_create_plan_id`.
- New `GET /plans` (newest first, date range and link, hides the plan of an active Make plan run),
  `PlanRepository.newest_first`, `PlanService.summaries`, and `plans-link` on the plan form page.
  This also fixes the unknown-run redirect to `/plans`, which answered 405.
- The plan page has `#run-overlay` outside `#plan-grid`; the Regenerate form targets it.
- No new dependency, migration or CI change. The slices were implemented in plan order and
  validated together at the end; one validate round, which passed.

Screens: the task names `plan-review.png`, but `factory/validate screens` is not configured in
`factory.toml`, so no `factory/screens/` screenshot test was added. The plan page's markup changes
are only the form's htmx attributes and an empty container. Browser screenshots of the Regenerate
overlay, plan list and `plans-link` (1280 light, 375 dark) are written to `test-results/`; I looked
at the overlay (both widths), the list (both widths) and the form link (375).

Assumptions and follow-ups:

- The list page's "Plan your meals" link reuses the `plans-link` CSS class for the 44px target.
- `factory/decisions.md` (modified by the plan step) and `factory/work/T051/` are not in the
  commit.
- The follow-ups listed under Risks in the plan remain open.

## Files Changed

Source (`src/mealie_manager/`):

- `services/plan_run.py`, `services/planning.py`, `db/repositories.py`
- `web/routes/pages.py`, `web/routes/runs.py` (`_registry` renamed `run_registry`; `start_run`
  takes `plan_id`)
- `web/templates/pages/plan.html`, `pages/plan_new.html`, `pages/plan_list.html` (new),
  `partials/plan_grid.html`
- `web/static/app.css`

Tests and backlog:

- `tests/acceptance/test_f39_regenerate_and_plan_list.py` (skip markers and `import pytest` removed)
- `tests/integration/test_run_routes.py`, `test_plan_run.py` (new tests)
- `tests/browser/test_run_overlay.py` (new layout test)
- Existing HTMX Regenerate tests updated as the Test Plan lists: `test_plan_discovery_routes.py`,
  `test_plan_insights.py`, `test_classification_plan.py`, `test_plan_editing.py`,
  `test_plan_routes.py`, `test_plan_run.py`
- `factory/backlog/acceptance.toml`

## Validation Evidence

`factory/validate all`: PASS (3/3)

- lint (`ruff check`, `ruff format --check`): PASS, 222 files already formatted
- typecheck (`mypy`): PASS, no issues in 217 source files
- test (`pytest`): PASS, 1627 passed, 20 skipped, 9 deselected, 3 warnings

`factory/validate screens`: did not run ("not configured in factory.toml [validate]").

`uv run ruff format .` was run before validation (1 file reformatted).

AT-026 (`test_f25_regenerate.py`) is unchanged and is part of the passing run.

## Acceptance Tests Enabled

- AT-040 (`tests/acceptance/test_f39_regenerate_and_plan_list.py`, 2 tests), `enabled = true`.

## Standards Additions

- Test ids: `plan-list`, `plan-list-item-<id>`, `plans-link`.
- File location: `web/templates/pages/plan_list.html`.
