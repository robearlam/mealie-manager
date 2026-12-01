# T026 notes

- Plan written and advanced. First Build was blocked on deleting Pico; a human removed it (194416b). Build REV2 committed 3a02540.
- I re-ran `factory/validate all`: PASS (1052 passed, 34 skipped).
- Correctness pass (medium): 8 findings. QA confirmed 1, 2 (partly), 3, 6, 8 as low and non-blocking, and rejected 4, 5 and 7. QA gave Pass With Minor Issues. The QA verdict is in `qa.md` (authoritative). `review.md` also exists and has two stale statements.
- Not verified by anyone: slice 5, the visual comparison against `factory/design/screens/*.png` (desktop and phone, light and dark). The font sha256 pins were not recomputed (they come from `factory-fetch --sha256`; `factory/vendor.lock.json`). A human should do the visual check.

## Follow-ups

- Tidy the T026 frame CSS: `.plan-grid` first-cell selectors (`th[scope=row]`), `.slot-actions a` 44px phone target, nav wrap at 320px, tighten `aria-current` to `/plans` or `/plans/`, consider vendoring Inter 700. T028 owns the plan grid, so fold the grid fix there.
- Manual visual pass with screenshots.
