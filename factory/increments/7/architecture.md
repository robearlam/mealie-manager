# Architecture Review — Increment 7

Date: 2026-12-03

## Summary <!-- required -->

The existing architecture holds. There is no new layer, service, dependency or route. The four
changes fit the current ports, import path and forms.

- **C1 (same dish):** a new classifier method, label table (revision `0012`), pipeline drop rule and
  finder argument. See ADR-020.
- **C2 and C3 (block or allow from the card):** one flag on each existing form and service method,
  using `SiteRulesService.add`. See ADR-022.
- **C4 (parse ingredients):** new `MealieClient` methods and a small
  `services/ingredient_parsing.py` inside the one import path. See ADR-021.

Points for planning:

- Dish names go in their own table, not the nullable column the intake mentions (reason in ADR-020).
  Existing meal-fit labels are still kept.
- The parsed update must also set the recipe's `disableAmount` setting to false, or Mealie hides the
  quantity, unit and food. Neither the PRD nor the intake mentions this.
- The Mealie parser, food, unit and update shapes in ADR-021 are not verified. The task that adds
  them must confirm them against v2.8.0 with contract tests (these run in CI) and correct the fake.
  Do this task early.

## ADR Changes <!-- required -->

New:

- ADR-020: dish names to drop web recipes the library already has.
- ADR-021: imported recipes have their ingredients parsed in Mealie.
- ADR-022: block or allow a site from the suggestion card.

None superseded. Amendment notes were added to the Status of ADR-005, ADR-007, ADR-011, ADR-016 and
ADR-018.

## Stack Changes <!-- required -->

None. `factory/stack.toml`, CI and the pinned Mealie are unchanged.

## Standards Changes <!-- required -->

- `design-standard.md`: new test ids and form fields, parsing added to the allowed Mealie writes,
  dish names added to the stored labels and data, timeouts.
- `testing-standard.md`: fake defaults for the parser and dish names, and contract cleanup of foods
  and units.
- `AGENTS.md`: dish-name label, same-dish drop and ingredient parsing conventions.
