# T053 — Preview servings and ingredient names
Epic: E19
Milestone: M7
Depends on: None
Size: M
Priority: 90
Acceptance tests: AT-041, AT-045

## Summary

Web suggestion cards show servings and clean ingredient names from what real Mealie v2.8 sends
(PRD 006 C1 and C5, ADR-019).

## Scope

In scope:
- `_scrape_preview` only: `recipeServings`, else the first whole number in `recipeYield` (string, or
  first list entry with a number). Other type, no number or 0 gives none.
- `FakeMealie`'s test-scrape sends `recipeYield` (omitted when there are no servings) and no
  `recipeServings` by default. Land it with the parsing; update the fake's own tests.
- Free-text ingredient lines: remove bracket pairs innermost first until none is left (an unmatched
  bracket never removes the rest of the line); after the first quantity and unit, remove one
  `/ <quantity> [unit or "]` that follows directly. Other slashes stay.

Out of scope: `get_recipe` and `list_recipes`, re-reading cached or stored ingredient keys, other
unit parsing. AT-034 is superseded by AT-045; do not edit `test_f33_scrape_lines.py`.

## Acceptance Criteria

- [ ] AT-041 and AT-045 are enabled and pass.
- [ ] A unit test on `tests/fakes/recorded/mealie_v2_8_0_test_scrape.json` asserts servings 6.
- [ ] Unit tests cover list, "4.5" → 4, 0, non-string yield, and `recipeServings` taking precedence.
- [ ] Unit tests cover nested and unmatched brackets, `/ 1.5"`, `1/2` and "and/or".
- [ ] `factory/validate all` passes.

## Notes
