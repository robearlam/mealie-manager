# T016 notes

- Plan written; Build committed 5622f3c. I re-ran `factory/validate all`: pass (624 passed, 37 skipped).
- Correctness pass (/code-review medium): 7 findings (4 important, 3 nit), all passed to QA. QA: 0 blocking; 3 rejected as contradicting plan decisions or wrong (SQLAlchemy syncs bulk UPDATE; keys already normalised), the rest confirmed non-blocking Low/Medium. Verdict: Pass With Minor Issues.
- I first gave QA the wrong artifact path (review.md); corrected to qa.md. Stale `factory/work/T016/review.md` could not be deleted (rm denied) — duplicate of qa.md, safe to remove.
- Decision recorded in factory/decisions.md (cooks/leftover/NULL-target handling for T017/T018).

## Follow-ups
- Add `place` docstring line on `cooks` (exclude target slot's own cook), index `suggestions.plan_id`, type repo `status`/`placement` as enums, split combined truth-table tests. Carry into T017/T018: pass `cooks` without target's own date; treat fill/swap with NULL target as unplaced.
