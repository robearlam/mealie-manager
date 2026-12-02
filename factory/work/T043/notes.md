# T043 notes

- Plan, Build (e24bc8a), QA all passed first time. QA verdict: Pass With Minor Issues. I reproduced nothing myself; relied on QA's own `factory/validate all` rerun (1478 passed, 28 skipped).
- Correctness pass (/code-review medium): 4 findings. QA confirmed 1 (permanent detail failure forces full re-read each plan, Medium, non-blocking, follows ADR-014), settled 1 as a spec question (list skips are removed from cache, so no stale tags), rejected 2 (concurrency race, public `detail_failed`).
- QA wrote both `review.md` (my prompt named it) and `qa.md` (what the stage hook expects). The dispatch prompt used the wrong artifact name; `qa.md` is the real one.

## Follow-ups
- Bound the tag re-read retry (ADR-014 amendment needed): stop forcing a full read once the same recipes keep failing, or retry only the failures.
- Add a plan-level test that an auth error during the first full read leaves `tags_reread_done` false.
