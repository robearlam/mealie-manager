# T030 notes

- Build blocked once on `test_f17_extra_option_shows_no_change` (fixture shared nothing with plan; ADR-007 step 6 drops it). Decision in factory/decisions.md: added `chicken` to fixture; ADR and services/suggestion.py unchanged.
- Correctness pass: 6 findings. QA rejected 1 (target slot unreachable today), 2 (accepted fixture decision), 3, 4 (intended, matches mockup/plan); 5 and 6 kept as non-blocking nits.
- QA verdict: Pass With Minor Issues. Visual pass (1280/375px, light/dark) not verified by anyone.
- `factory/decisions.md.new` was a tracked placeholder file; QA overwrote it with `x`, and I restored it with git checkout.

## Follow-ups
- Add `suggestion-placement` to the design standard's test-id list (`.claude/skills/`, which agents can't edit).
- Manual visual check of suggestion cards (1280/375px, light/dark), possibly in T031.
- Tests: an approval changing a remaining card's figure; an auto-imported card.
- Make the placement date label locale-independent; skip saving computation for non-pending rows.
