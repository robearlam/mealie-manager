# Increment Plan — Increment 5

Date: 2026-12-02

## Overview <!-- required -->

One new milestone, M6, as in the change PRD. The real-library fixes come first (T045 to T047),
because the progress overlay reports what they do. Two small independent changes follow (T048,
T049), then the overlay (T050, T051) and its browser and live verification (T052). Decisions:
ADR-015, ADR-016, ADR-017.

## Acceptance Test Changes <!-- required -->

- **New:** all in M6.
  - AT-034 (T045), AT-035 (T047), AT-036 (T046), AT-037 (T048), AT-038 (T049)
  - AT-039 (T050), AT-040 (T051)
- **Superseded:** None.

AT-039 observes progress from inside the mocked calls and sets `app.state.run_launcher`. It also
requires the three AI steps to show as skipped while the plan is built when no provider has a
model. A web-search warning on step 4 and a skip because the target is 0 cannot be seen through
HTTP once a run has finished; T050 covers them with integration tests.

## Tasks <!-- required -->

| Task | Title | Depends on | Size |
|---|---|---|---|
| T045 | Plain-string ingredient lines | None | S |
| T046 | Classification batches, failure message and logging | None | M |
| T047 | Web suggestion target | None | M |
| T048 | Remove the approximate notice | None | S |
| T049 | Check key and Save row | None | S |
| T050 | Make plan progress overlay | T046, T047 | L |
| T051 | Regenerate overlay and plan list | T050 | M |
| T052 | Browser flows and live smoke test | T045, T049, T051 | M |

Nothing is carried over. CI needs no change (ADR-017).
