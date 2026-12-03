# T062 — orchestrator notes

## State: QA passed (REV3), at Ship

## Earlier park (resolved)

A QA run overwrote `factory/decisions.md`; repaired in `2c6816f`. QA REV3 checked it is intact.

## Stages

- Build: `1de37d6`; no later Build pass. QA REV3 reran `factory/validate all` (3/3).
- Correctness pass (REV3): 2 findings. Doubled `www.` confirmed, including an uncaught
  `InvalidSiteRuleError` (HTTP 500) for `www.www.com` (traced, not executed; no partial state),
  Medium, non-blocking. Block checkbox on a read-back-waiting card is a spec question; code
  follows ADR-022.
- QA verdict: Pass With Minor Issues.
- Earlier round's orchestrator error: one extra no-op QA-agent dispatch.

## Not verified

- `factory/validate screens` is not configured; dark mode was not viewed.

## Follow-ups

- Tidy the site checkboxes: make `list_site` and the stored list entry agree for repeated `www.`
  prefixes (today `www.www.com` gives a 500), with unit tests; stop long site names splitting
  mid-name on the card.
