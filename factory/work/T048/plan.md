# T048 Plan — Remove the approximate notice

Run: RUN-2026-12-02-T048-PLAN
Task: `factory/backlog/tasks/T048-remove-approximate-notice.md` (epic E16, milestone M6, size S)
Sources: PRD 005 C4 (`factory/prds/005-mealie-manager-plan-run-fixes.md`), ADR-016 "Approximate plan"

## Goal

The plan page never says "Approximate plan: the search was cut short", even when the planner's
budget ran out. The planner budget and the stored `plans.exhaustive` flag do not change.

## Acceptance Criteria

- **AC1** AT-037 (`tests/acceptance/test_f36_no_approximate_notice.py`) is enabled, both by removing
  its skip marker and by `enabled = true` in `factory/backlog/acceptance.toml`, and passes with its
  assertions unchanged.
- **AC2** For a cut-short search, the create response, a reload of `/plans/{id}` and a regenerate
  response contain neither the text "Approximate plan" nor `data-testid="plan-approximate"`. This
  includes existing plans already stored with `exhaustive = False`.
- **AC3** `plans.exhaustive` is still stored: False for a cut-short search, True for a complete one,
  and re-evaluated on regenerate.
- **AC4** `PLAN_APPROXIMATE`, `approximate_text` and `plan-approximate` no longer appear anywhere
  under `src/`.
- **AC5** At desktop and phone width, the plan page has no notice and no empty element or extra gap
  where it was, matching `plan-review.png` and `plan-review-phone.png` in that respect. All other
  parts of the page are unchanged.
- **AC6** `factory/validate all` passes.

PRD acceptance test this task turns on: AT-037.

## Design

**UI only.** Delete one conditional paragraph from `partials/plan_grid.html` (the
`{% if not plan.exhaustive %}` line, between `discovery-status` and the suggestions section).
Nothing replaces it. The full page and the HTMX swap share this partial, so one edit covers both.

No route, data model or migration change. `app.css` has no rule specific to the notice (it was
styled by the generic `[role="status"]` rules, which other elements use), so no CSS changes.

## Approach

Files:

| File | Change |
|---|---|
| `src/mealie_manager/web/templates/partials/plan_grid.html` | remove the `plan-approximate` line |
| `src/mealie_manager/web/routes/pages.py` | remove the `PLAN_APPROXIMATE` import and the `approximate_text=PLAN_APPROXIMATE` argument in `_render_plan` |
| `src/mealie_manager/messages.py` | remove `PLAN_APPROXIMATE`, its `# Planner cut-off (F04)...` comment and the spare blank line |
| `tests/acceptance/test_f36_no_approximate_notice.py` | remove the skip marker and the then-unused `import pytest` |
| `factory/backlog/acceptance.toml` | AT-037 `enabled = true` |
| `tests/integration/test_plan_routes.py` | update the three notice tests (see Test Plan) |

Leave as they are: `domain/planner.py`, `services/planning.py` (including `PlanView.exhaustive` and
`MAX_NODES`), `db/` (column, repository methods, migration `0002`), and the existing planner and
migration tests.

## Slices

1. **Enable the acceptance test.** Remove the marker and `import pytest`, and flip AT-037 in
   `acceptance.toml`. Check that it fails on the "Approximate plan" assertion with
   `uv run pytest tests/acceptance/test_f36_no_approximate_notice.py`.
2. **Remove the notice.** Edit the template, `pages.py` and `messages.py`. AT-037 now passes.
3. **Update the integration tests** in `test_plan_routes.py`, then run `factory/validate all`.

## Test Plan

In `tests/integration/test_plan_routes.py`, replace `APPROXIMATE` and `_assert_approximate` with one
helper that takes a response and asserts both `"Approximate plan" not in response.text` and
`not page(response).has("plan-approximate")`. Keep `_BUDGET`, `_four_recipes` and the `Page` import
(other helpers use it). Rename the tests to say what they now prove:

| Existing test | Suggested name | Asserts |
|---|---|---|
| `test_cut_short_plan_shows_the_message_on_create_and_reload` | `test_cut_short_plan_stores_the_flag_and_shows_no_notice` | no notice on create and reload; stored flags `[False]` |
| `test_exhaustive_plan_has_no_message_on_create_or_reload` | `test_exhaustive_plan_stores_the_flag_and_shows_no_notice` | no notice on create and reload; stored flags `[True]` |
| `test_regenerate_reevaluates_the_flag` | keep the name | stored flags `[False]` after the cut-short create, `[True]` after a normal regenerate, `[False]` after a cut-short regenerate; no notice on either regenerate response or the following reload |

The regenerate test must read the flag from the database with `_rows(app, Plan)` (add the `app`
fixture), because the page no longer reflects it. Keep its `monkeypatch.context()` so the budget is
restored before the normal regenerate.

| Criterion | Proof |
|---|---|
| AC1 | AT-037 |
| AC2 | AT-037 (create, reload); the three integration tests (including regenerate). Stored plans need no separate test: reload renders from the stored `False` flag |
| AC3 | the three integration tests; `tests/unit/test_planner.py`, `test_planner_reuse.py` and `tests/integration/test_migrations.py` unchanged |
| AC4 | search `src/` for `PLAN_APPROXIMATE`, `approximate_text`, `plan-approximate`: no matches |
| AC5 | QA views a cut-short plan at about 1280px and 390px; the diff removes only the one paragraph |
| AC6 | `factory/validate all` |

## Risks

- Removing only the skip marker leaves `import pytest` unused and fails lint. Slice 1 removes both.
- The mockups differ from the built page in ways unrelated to this task (for example the heading
  text). QA should judge only the notice's absence and that nothing else changed.
- `PlanView.exhaustive` has no web reader after this change. This is expected, not dead code to
  clean up here.

## Decisions

- Remove `import pytest` from the AT-037 file along with the marker — it would be unused and fail
  lint; no assertion changes.
- Flip AT-037 to `enabled = true` in `acceptance.toml` in this task — earlier tasks did the same and
  the manifest tracks what is on.
- Keep `PlanView.exhaustive` — the task removes only the display, and the field mirrors the stored
  flag that stays.
- The mockup criterion covers only the absence of the notice and no leftover gap — other differences
  from the plan mockups are outside this task's scope.
