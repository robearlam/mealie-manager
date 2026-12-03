# T062 — orchestrator notes

## State: parked, needs a human repair

The QA run overwrote `factory/decisions.md` by mistake (uncommitted; HEAD is intact).
The orchestrator's `git restore factory/decisions.md` was denied by the permission mode.

Repair:
1. Copy everything below `APPEND AFTER RESTORING` in `factory/decisions.md`.
2. `git restore factory/decisions.md`
3. Append the copied lines (five Plan decisions, two QA resolutions) to the end.
4. Delete the empty stray file `factory/work/T062/.keep-check`.
5. Resume T062 and rerun QA. No Build pass is needed.

If the damaged file has been committed since, restore it from `a8600b3` instead of HEAD.

## Stages

- Build: `1de37d6`; Build reported `factory/validate all` passing, and QA reran it (3/3).
- Correctness pass: 4 findings. QA confirmed 1 (doubled `www.`, Low) and 3 (label wrap, Medium),
  both non-blocking; 2 and 4 are spec questions where the code follows ADR-022.
- QA verdict: Issues Found, only because of the damaged file. On the code alone it would be
  Pass With Minor Issues. Not sent back to Build.
- Orchestrator error: one extra no-op QA-agent dispatch ("reply ok") before the real review.

## Not verified

- `factory/validate screens` is not configured; dark mode was not viewed.

## Follow-ups

- Tidy the site checkboxes: stop long site names splitting mid-name on the card; make `list_site`
  and the stored list entry agree for repeated `www.` prefixes, with a unit test.
