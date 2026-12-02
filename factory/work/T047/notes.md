# T047 notes

- Correctness pass (medium): 5 findings. QA confirmed all five, none blocking (1-2 medium; 3-5 low, pre-existing).
- QA verdict: Pass With Minor Issues.
- Not verified: no screenshot comparison with `web-suggestions.png` (`factory/validate screens` is not configured); live model smoke tests not run, so real models honouring the excluded-page list is unproven; contract tests skipped (no `MEALIE_TEST_URL`).
- `factory/decisions.md` (T047 entries) and `factory/work/T047/` were not in Build commit dd1ec77.

## Follow-ups

- Discovery is safe under concurrent requests: Regenerate or Find more during a running search can hit a stale slot id (500) or store a URL twice; an allow-listed row shows Approve/Deny while it is auto-importing (double import, or Deny overwritten). Tests for each. Affects T050/T051, which add background-run UI.
  - Optional additions (pre-existing): one scrape timeout ends the whole search as "Mealie unreachable"; create succeeds but read-back fails deletes the suggestion; empty ingredient list prompt when nothing is cooked.
