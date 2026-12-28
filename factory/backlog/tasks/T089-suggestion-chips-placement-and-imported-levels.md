# T089 — Show levels on suggestion cards, place by points and keep them on import
Epic: E35
Milestone: M18
Depends on: T088
Size: M
Priority: 40
Acceptance tests: AT-081

## Summary

A suggestion card shows the same level chips as a planned recipe, a swap is offered when it gives
more preference points, and an approved recipe shows its levels on its slot at once (PRD 014 C4, N2,
ADR-029, ADR-030).

## Scope

In scope:
- Level chips on suggestion cards from the stored levels, through `domain/insights.py`, with
  `(est.)` for AI levels, in the neutral chip style of T084.
- `SuggestionFit.points`; `place` takes the library's points (Mealie levels merged with AI levels)
  and swaps only when (total points, reuse) is strictly better; ties go to the earlier slot. Filling
  an empty slot is unchanged.
- On import, the suggestion's AI levels are written to `recipe_ai_levels` with the read-back
  recipe's `date_updated`, on both approval and allow-listed auto-import.

Out of scope: counted meals in placement and highlighting (T091), editing levels.

## Acceptance Criteria

- [ ] AT-081 is enabled and passes.
- [ ] Unit tests for `place`: more points with less reuse swaps; equal points and more reuse swaps;
      fewer points never swaps; with no points the choice is as today.
- [ ] An auto-imported recipe shows its levels on the slot without another classification.
- [ ] A browser check shows a card with chips at 375 px with no sideways scroll.
- [ ] `factory/validate all` passes.

## Notes

T083 and T084 left placement choosing on reuse only until suggestions had levels; this closes it.
