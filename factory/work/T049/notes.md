# T049 notes

## Resumed after the stray-file park
- The stray file is gone. Code is in 7a46c87.
- `advance` then refused the resumed Build pass (no new commit). The same Build agent was asked to
  commit its updated record (f2e4a88, record only). That resume ran in the background, so it was
  stopped; the commit had already landed.

## Correctness pass and QA
- 2 findings, both confirmed by QA as non-blocking: settle window (Medium), test selectors and htmx
  internal (Low). QA verdict: Pass With Minor Issues (see `qa.md`).
- The settle window replaces the whole AI providers section (not a full-page reload); reload needed,
  nothing saved.

## Not verified
- `factory/validate screens` isn't configured. QA did not compare the screen with the mockup; only
  Build did, by eye, in its first run.

## Follow-ups
- Check key swap hardening: `hx-swap="outerHTML settle:0ms"` (checked by reading htmx source, not
  run); then drop the browser test's `htmx-internal-data` wait and use `tid("provider-picker")`.
