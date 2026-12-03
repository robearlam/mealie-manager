# T056 notes

## Correctness pass
2 findings, both confirmed by QA as non-blocking spec questions (decisions in `factory/decisions.md`):
stale "Would fill (empty)" card after later leftovers (predates the task); Find more silent when
there is nothing to search for (specified behaviour).

## Not verified
- `factory/validate screens` is not configured; the mockup check was by eye on test screenshots.
- Contract tests skipped (`MEALIE_TEST_URL` unset).

## Follow-ups
- "Stale suggestion cards and idle Find more": handle a pending card whose target no longer fits
  (offer as extra or re-target); give a short message when Find more has nothing to search for
  (needs PRD wording).
