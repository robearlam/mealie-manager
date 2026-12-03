# T056 Build — Auto-import slots and Find more

Task: T056
Run: RUN-2026-12-03-T056-BUILD-2
Base commit: c9dd3cb43234bc27000b27c1143991eaab4f09dc
Previous pass: RUN-2026-12-03-T056-BUILD (code commit 86ac198)

## Summary

Fix pass after Ship (RUN-2026-12-03-T056-SHIP) sent the task back: "factory/validate all failed
before push". **The failure was not reproduced, its cause is unknown, and nothing was fixed.** No
source, test or CI file changed in this pass; only this record did.

What is known about the failed run, from the factory's trace (`.factory/traces/events.jsonl`,
2026-12-03T04:37:53Z):

- lint passed and typecheck passed; only `test` failed (exit 1, 118.96s). Passing runs in the same
  task took 115s to 118s, so the duration says nothing about the cause.
- The trace records no test names or output. No Ship log with the pytest output was found; the
  session log read (`.factory/logs/session-20261203T042148Z.json`) holds only the orchestrator's
  summary. So the failing test is unknown, and it may or may not be one this task touched.

The T056 work itself, unchanged from the previous pass: after a placed auto-import, discovery
reloads the slot states and re-applies this run's pending placements except on leftover slots; the
suggestion status line and the Find more form now show on a plan with no suggestions.

An intermittent failure is suspected, since the same code has passed every other run, but that is
an inference. It can recur at Ship.

## Files Changed

- This pass: `factory/work/T056/build.md` only.
- Task so far (86ac198): `src/mealie_manager/services/suggestion.py`,
  `src/mealie_manager/web/templates/partials/plan_grid.html`, `factory/backlog/acceptance.toml`,
  `tests/acceptance/test_f42_auto_import_slots.py`, `tests/acceptance/test_f43_find_more.py`,
  `tests/integration/test_suggestion_service.py`, `tests/integration/test_suggestion_routes.py`,
  `tests/browser/test_suggestions.py`.

## Validation Evidence

All runs below were on the code at 28df6a4, and all passed.

- `factory/validate all`, four times in this pass: each PASS (3/3).
  - lint: PASS (234 files formatted)
  - typecheck: PASS (229 source files)
  - test: PASS each time, 1664 passed, 46 skipped, 12 deselected (116s to 117s of pytest time).
    Contract tests skip without `MEALIE_TEST_URL`.
- The orchestrator reported one more `factory/validate all` PASS (3/3) with the same counts before
  this pass.
- `uv run --locked pytest tests/browser/test_suggestions.py` listed 15 times with
  `--keep-duplicates -q`: 15 passed.
- `uv run --locked pytest tests/browser`, twice: 33 passed each time.
- `uv run --locked pytest tests/integration/test_suggestion_service.py
  tests/integration/test_suggestion_routes.py tests/acceptance/test_f42_auto_import_slots.py
  tests/acceptance/test_f43_find_more.py -q`, four separate processes (so four hash seeds): 90
  passed each time.

Not tried: running under CPU load, forcing particular `PYTHONHASHSEED` values or another `TZ`, and
reproducing the environment of the factory process that runs Ship.

By reading only: the T056 tests use `FixedClock` and explicit seeds, and the failed run was at
15:37 local (04:37 UTC), not near midnight in either, so a date boundary looks unlikely.

## Acceptance Tests Enabled

- AT-043 (`tests/acceptance/test_f42_auto_import_slots.py`): enabled, passes.
- AT-044 (`tests/acceptance/test_f43_find_more.py`, both tests): enabled, passes.

## Assumptions and Follow-ups

- Follow-up for the factory: Ship keeps no output from a failed `factory/validate all`, although its
  send-back reason points to the Build report. Saving that output would make a recurrence
  diagnosable.
- If Ship fails again, capture the failing test name before another fix pass.
- A status message on a plan with no suggestions has no route test of its own; the template holds a
  single copy of the line, and the with-suggestions test asserts it appears once.
- The visual check from the previous pass was not repeated, as no UI file changed.
  `factory/validate screens` is not configured in this project.

## Standards Additions

None.
