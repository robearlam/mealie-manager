# T084 — Show level chips and preference figures on the plan
Epic: E34
Milestone: M17
Depends on: T083
Size: M
Priority: 20
Acceptance tests: AT-078, AT-079

## Summary

Each recipe slot shows a chip for every ticked preference whose level is known, and the summary bar
says how many cooked meals match (PRD 014 N2, ADR-029).

## Scope

In scope:
- Chips and `N of M` figures computed in `domain/insights.py`; chips `level-calorie`,
  `level-protein`, `level-cost` inside the slot element; `summary-lower-calorie`,
  `summary-higher-protein`, `summary-lower-cost`.
- The `(est.)` suffix for a level whose source is the AI (no AI levels exist until T085).
- Neutral chip styling from the design tokens, in light and dark, at desktop and phone width.
- Refresh after swap, clear, regenerate and approve.

Out of scope: chips on suggestion cards (they need preview levels, M18), AI levels (T085), editing
levels.

## Acceptance Criteria

- [ ] AT-078 and AT-079 are enabled and pass.
- [ ] Unit tests cover the chip text for every measure and level, with and without `(est.)`, not
      known, and the figures with no cooked slot.
- [ ] Leftover and empty slots show no chip; a plan with no preference shows no chip or figure.
- [ ] Chips say the level in words, use only token variables and are neither saffron nor beet.
- [ ] The plan page does not scroll sideways at phone width with all three preferences ticked.
- [ ] `factory/validate all` passes.

## Notes

The mockups in `factory/design/screens/` predate these chips and figures, so no screen is matched
for them; use the existing chip and summary components and `factory/design/design.md`.
