# T058 notes

- Build: d99f91f, `factory/validate all` passed. QA re-ran it with the same result.
- Correctness pass (medium): 3 findings. QA: (1) non-atomic migration confirmed, Low, same gap in
  0003/0007; (2) backfill skips edited slots, spec question per ADR-018; (3) deleted list/recipe
  keeps plan `partial`, spec question per ADR-018. None blocking.
- QA verdict: Pass With Minor Issues. Its two decisions are appended to `factory/decisions.md`
  by the orchestrator (QA had no edit tool), which closes QA issue 4.
- Not verified: contract tests (no `MEALIE_TEST_URL`).

## Follow-ups

- Atomic migrations and list recovery: make SQLite Alembic upgrades transactional in `env.py`, with
  a test that fails a revision partway; decide in an ADR-018 amendment whether to recreate a list
  deleted in Mealie, and whether the backfill should count slots with a stored entry id.
