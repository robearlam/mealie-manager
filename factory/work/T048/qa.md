# T048 QA Review — Remove the approximate notice

Run: RUN-2026-12-02-T048-QA
Base: `cdca7a8fd9096113b63f1fe1a74a2e8fc48c7d84`, head: `7edf7ac`

## Verdict

Pass With Minor Issues

No blocking issues. `factory/validate all` passed when re-run (3/3; 1530 passed, 35 skipped,
9 deselected). The visual comparison with the mockups could not be run, so the visual part of the
mockup criterion is not counted as passed.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| AT-037 is enabled and passes (plan AC1) | Met | Skip marker and the unused `import pytest` removed, assertions unchanged in the diff; `acceptance.toml` has `enabled = true`; the test suite passes. |
| `plans.exhaustive` is still stored, False for a cut-short search (plan AC3) | Met | No change to planner, services or db. The three tests in `tests/integration/test_plan_routes.py` assert `[False]` for a cut-short create and regenerate, and `[True]` for a complete one. |
| Screen matches the mockup's layout, components and states at desktop and phone width (plan AC5) | Visual check not run; static evidence only | `factory/validate screens` fails with "not configured in factory.toml", so no built screen was viewed at either width. See below. |
| `factory/validate all` passes (plan AC6) | Met | Re-run in this QA round: lint, typecheck and test all PASS. Contract tests skipped (`MEALIE_TEST_URL` unset). |
| No notice on create, reload or regenerate (plan AC2) | Met | The only template line that rendered it is deleted. AT-037 covers create and reload; the integration tests also cover regenerate. A stored `exhaustive = False` plan has nothing left to render it. |
| No `PLAN_APPROXIMATE`, `approximate_text` or `plan-approximate` under `src/` (plan AC4) | Met | `git grep` over `src` finds none. |

Mockup criterion, what was checked without screenshots:

- `plan-review.png` and `plan-review-phone.png` were read; neither shows the notice.
- The template diff deletes one whole conditional paragraph and adds no wrapper or placeholder.
- The notice had no rule of its own. A search of `app.css` for the selectors that could depend on
  it (`role="status"`, `last-child`, `last-of-type`) found no positional rule on the notice's
  neighbours. The page therefore has the same markup an exhaustive plan already had.
- Not checked: rendered spacing and appearance at about 1280px and 390px. The plan assigned that
  view to QA, and QA has no permitted way to render it here.

Design and standards: the change matches the plan's file table. No route, data model, migration or
`.github/` change. The only acceptance test file touched is this task's own.

## Correctness Pass Findings

| Finding | Resolution |
|---|---|
| `services/planning.py:339` (declared at line 105): `PlanView.exhaustive` is dead; its only reader was the removed template line. | The fact is correct: nothing in `src/mealie_manager/web` reads it now. Keeping it is a recorded decision (T048 Plan, in `factory/decisions.md`, and the plan's Approach and Risks). Spec question, non-blocking; not sent back. Recorded as issue 1. |

## Issues

Blocking: none.

Non-blocking:

1. **Low (spec question)** — `PlanView.exhaustive` (`src/mealie_manager/services/planning.py:105`,
   set at line 339) has no reader. It doesn't block because keeping it was decided in planning and
   it changes no behaviour. Resolution: keep it in this task. This resolution is **not yet in
   `factory/decisions.md`**: no Edit tool was available in this QA run, and the whole log was not
   rewritten for one entry. Line to append:

   ```
   ## T048 QA (RUN-2026-12-02-T048-QA)

   - T048 (RUN-2026-12-02-T048-QA): The correctness-pass nit that `PlanView.exhaustive` is now unread contradicts the plan decision to keep it. Spec question, non-blocking; the field stays in this task.
   ```

Notes for Ship (not code issues):

- `factory/decisions.md` (planning entries) and `factory/work/T048/` are not in Build's commit
  `7edf7ac`. They need to be committed with the task records.
- This file is the review of record. `factory/work/T048/review.md` is a copy written to the path
  named in the dispatch prompt.
- `factory/work/T048/.qa-note` is an empty file created by mistake in this QA run. Delete it; do
  not commit it.
- `factory/validate screens` is not configured in `factory.toml`, so UI tasks get no screenshot
  comparison.

## Test Coverage Review

| Criterion | Test that would fail without the change |
|---|---|
| AT-037 / no notice on create and reload | `test_f36_a_cut_short_search_shows_no_notice`; Build records that it failed before the change. |
| No notice on regenerate | `test_cut_short_plan_stores_the_flag_and_shows_no_notice` and `test_regenerate_reevaluates_the_flag` assert the text and test id are absent. |
| Flag still stored and re-evaluated | The three updated integration tests read `Plan.exhaustive` from the database. These guard unchanged behaviour, so they are not expected to fail without the change. |
| Mockup match | No automated test, and the visual check was not run. |

The replaced integration assertions required the notice, which PRD 005 C4 removes. The new ones
check the stored flag directly, so the re-evaluation on regenerate is still covered.

## Follow-ups

No candidate follow-up task for the code. Issue 1 is a recorded decision. Configuring
`factory/validate screens` is a factory setup matter for a person to decide.
