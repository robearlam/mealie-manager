# T038 — Suggestion swaps and canonical figures
Epic: E11
Milestone: M4
Depends on: T033, T035, T036, T037
Size: M
Priority: 30
Acceptance tests: AT-025, AT-028

## Summary

Web suggestions are classified before placement, a not-a-meal suggestion is dropped, a suggestion
is placed as a swap for the slot where reuse rises most, and the summary bar, chips and card text
compare ingredients by canonical name when a provider is linked. This completes the classification
behaviour. (ADR-011, ADR-012; PRD C5b, N2, C8.)

## Scope

In scope:
- Design: factory/design/screens/web-suggestions.png and plan-review.png. Nothing is restyled;
  the cards, chips and summary bar must still match their mockups at desktop and phone width.
- Suggestion service: classify each suggestion from its test-scrape data (name and ingredients)
  through the classification service before placement. One classified as not a meal, or fitting
  none of the plan's meals, is dropped. A suggestion's slot must fit its meal.
- Placement: a swap for the slot where replacing the recipe gives the highest reuse score
  (`domain/reuse.py`), only if that score is strictly higher than the current plan's. Fill
  placement for empty slots is unchanged. Otherwise it stays an extra option (`none`) with
  `no change to the shopping list`.
- Insights: summary bar, shared chips (`shared-<ingredient>` with the canonical name and `×N`) and
  the card saving text use the resolved names of the planner (T036); without a provider they use
  keys as today and keep their wording.
- Update suggestion unit and integration tests for the new swap rule.
- AT-028 is turned on here: it needs the classification service (T033), meal fit (T035) and
  suggestion classification (this task). Check each of its tests, including labels-only storage
  and cache surviving provider removal.

Out of scope: a new UI for classifications; writing anything classification-related to Mealie.

## Acceptance Criteria

- [ ] AT-025 and AT-028 are enabled (`skip` markers removed, nothing else changed) and pass.
- [ ] AT-010, AT-011, AT-012, AT-013, AT-015, AT-016 and AT-018 pass unchanged.
- [ ] Plan figures come from `domain/insights.py`, and the planner, insights and swap scoring use
      the same resolver (a unit test over a mixed classified and unclassified plan).
- [ ] The plan and review screens still match their mockups at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes

If a unit test shows an unchanged earlier acceptance test (AT-010 to AT-018) is contradicted by the
reuse rule, report it instead of editing it.
