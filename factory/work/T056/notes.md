# T056 notes

## Correctness pass
2 findings, both confirmed by QA as non-blocking spec questions (decisions in `factory/decisions.md`):
stale "Would fill (empty)" card after later leftovers (predates the task); Find more silent when
there is nothing to search for (specified behaviour).

## Ship send-back (BUILD-2)
Ship's `factory/validate all` failed in `test` only; no output naming the test was found. Not
reproduced at 28df6a4 (orchestrator once, Build repeatedly). Cause unknown, nothing fixed; 8e00e94
changes only the build record. It could recur at Ship: get the failing test name first.

Second correctness pass: 2 findings (same two as above), both confirmed non-blocking by QA-2.

## Not verified
- The cause of the Ship test failure.
- `factory/validate screens` is not configured; the mockup check was by eye on test screenshots.
- Contract tests skipped (`MEALIE_TEST_URL` unset).

## Follow-ups
- "Stale suggestion cards and idle Find more": handle a pending card whose target no longer fits
  (offer as extra or re-target); give a short message when Find more has nothing to search for
  (needs PRD wording).
- Ship should keep the output of a failed `factory/validate all` (factory tooling, not app code).
