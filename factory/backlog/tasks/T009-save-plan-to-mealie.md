# T009 — Save plan to Mealie
Epic: E4
Milestone: M1
Depends on: T007
Size: L
Priority: 20
Acceptance tests: AT-005, AT-006

## Summary

Write the plan to Mealie as meal-plan entries and a new shopping list, and report per-slot
results, including partial failure (PRD features 10 and 9).

## Scope

In scope:
- `MealieClient` methods for creating a meal-plan entry (recipe entry, or a note titled
  "Leftovers: <name>"), creating a shopping list, and add-recipe-to-list; `FakeMealie` handlers,
  `fail_mealplan_on`, and contract tests that clean up after themselves.
- `services/save.py` and `POST /plans/{plan_id}/save`: one entry per date and meal with a recipe,
  `entryType` breakfast, lunch or dinner; shopping list "Mealie Manager <start>–<end>" (en dash)
  with each cooked recipe added once, none for leftover slots.
- Per-slot results in `data-testid="save-result-<date>-<meal>"` saying saved or failed; no
  rollback; the plan status becomes `saved` or `partial`. Saving twice warns and makes a second
  list.
- Integration tests including a Mealie error mid-save.

Out of scope: rollback, idempotent re-save, importing recipes.

## Acceptance Criteria

- [ ] AT-005 and AT-006: skip markers removed from `test_f09_never_invent.py` and
      `test_f10_save_plan.py`; all pass.
- [ ] Only `save` writes to Mealie in this milestone.
- [ ] `factory/validate all` passes.

## Notes

Entries are only written for slots with a Mealie recipe id or a leftover note.
