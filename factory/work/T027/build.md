# T027 Build: Plan insights, summary bar, shared chips and servings line

Run: RUN-2026-12-01-T027-BUILD

## Summary

Added the pure `domain/insights.py` (`PlanInsights`, `plan_insights`, `suggestion_saving`, `format_saving`) and wired it into `PlanService.get`, so every plan render shows a summary bar (to buy, shared, from leftovers), `shared-<key>` chips with `×N`, and a `serves S · cooking for P` line in each recipe slot. The suggestions section now has `id="suggestions"`, and `summary-review` links to it when the plan has suggestions. `_union` in `domain/suggestions.py` became the public `union_keys` and is reused. No routes, schema, Mealie or LLM changes.

Design: summary labels follow `factory/design/screens/plan-review.html` ("ingredients to buy", "shared across meals", "from leftovers"; the first and last switch to singular for 1). No CSS added (T028 styles it).

AT-004 and AT-006 (the carry-forward risk) were re-run after the template change and pass unchanged. Three existing integration tests in `tests/integration/test_plan_routes.py` compared whole slot text with the recipe name, which the new servings line and chips legitimately extend. I added a small `_name` helper there that takes the text before the servings line. No acceptance test assertion was changed.

`factory-verify headings plan.md` is not possible: the command takes a template name and reports `template plan.md not found`. `factory-verify headings build.md` was run and the headings below match it.

## Files Changed

- `src/mealie_manager/domain/insights.py` (new)
- `src/mealie_manager/domain/suggestions.py` (`_union` renamed to `union_keys`)
- `src/mealie_manager/services/planning.py` (`SlotView.servings/shared`, `PlanView.insights`, `PlanService.get`)
- `src/mealie_manager/web/templates/partials/plan_grid.html`
- `tests/unit/test_insights.py` (new)
- `tests/integration/test_plan_insights.py` (new: clear with and without HTMX, regenerate, swap)
- `tests/integration/test_plan_routes.py` (`_name` helper for slot text)
- `tests/acceptance/test_f14_plan_summary.py`, `test_f15_shared_chips.py`, `test_f16_servings_line.py` (skip markers removed; unused `pytest` import removed)
- `factory/backlog/acceptance.toml` (AT-015, AT-016, AT-017 `enabled = true`)

## Validation Evidence

- `factory/validate lint`: not run alone; part of `all`.
- `factory/validate all`: PASS (3/3). lint PASS (168 files formatted), typecheck PASS (163 source files), test PASS: 1091 passed, 21 skipped (contract without `MEALIE_TEST_URL`, AT-018 pending), 3 deselected.
- Earlier rounds in this pass: round 1 failed on ruff (RUF009, E501, RUF001), mypy (one annotation) and five tests (three slot-text comparisons, two of my own wrong expectations); round 2 was green.

## Acceptance Tests Enabled

- AT-015 `tests/acceptance/test_f14_plan_summary.py` (5 tests)
- AT-016 `tests/acceptance/test_f15_shared_chips.py` (4 tests)
- AT-017 `tests/acceptance/test_f16_servings_line.py` (4 tests)

All enabled in `factory/backlog/acceptance.toml` and passing. AT-018 (T030) remains pending.

## Standards Additions

- `data-testid`: `plan-summary`, `summary-to-buy`, `summary-shared`, `summary-leftovers`, `summary-review`, `shared-<key>`.
- Anchor `id="suggestions"` on the suggestions section.
- Classes for T028: `summary`, `chips`, `chip`, `slot-servings`.

## Assumptions and Follow-ups

- The slot text now includes the servings line and chips, so tests that need the recipe name must read `data-recipe-id` or strip the servings line; T028 or a later task could add a dedicated name element and test id.
- The plan expected `shared_counts` to be a Mapping; it is stored as a sorted tuple of pairs with `count_for`, as the plan allowed.
- `suggestion_saving` and `format_saving` are unit-tested only; T030 consumes them.
- The summary-leftovers label is "meals from leftovers" rather than the mockup's "lunches", since `same_meal` mode also yields dinner leftovers.
