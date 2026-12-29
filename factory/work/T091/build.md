# Build Record — T091: Show counted meals in chips, swaps and the web search

Task: T091
Run: RUN-2026-12-29-T091-BUILD
Date: 2026-12-29

## Summary

**Escalated: AT-083 cannot pass as written, so it is still skipped and `enabled = false`.** The
planned behaviour is implemented and committed (`34cf33a`), and `factory/validate all` passes on
that tree. T091 is not complete.

Implemented (plan slices 1 to 3):

- `plan_insights` takes the counted recipe ids: they raise `×N` for planned names only and leave
  "to buy" alone.
- `place` takes the counted names and adds them to the reuse score.
- Swap options apply the date rule to stored counted meals (only when `no_repeat_days > 0`) and
  count their names in the preference ranking.
- The web search's ingredient list and the suggestion cards' highlighting include counted names.
- `stored_counted(plan)` reads the stored list; no new Mealie read.

### Why AT-083 cannot pass

Both faults are in `tests/acceptance/test_f82_reuse_mealie_meals.py`, which Build may only change
by removing skip markers.

1. **Counted meal outside the plan (affects 8 test cases).** `START` is `2026-12-28`, `_lunches`
   plans 1 day, and the stir-fry is on `THE_29TH` (`2026-12-29`), not a plan date, so ADR-032 does
   not count it. The PRD N4 example is a **5-lunch** plan from `2026-12-28`. T090 QA flagged this
   for T091 to settle; the T091 plan says "assertions unchanged" and does not settle it.
2. **`plan-list` when there are no plans (line 178, 1 test case).** The test asserts
   `not page(GET /plans).has("plan-list")`, but `plan_list.html` always renders
   `<ul data-testid="plan-list">`, and `tests/integration/test_run_routes.py:366` asserts it is
   there when empty. The run itself fails correctly and stores no plan
   (`test_an_unreadable_meal_plan_stores_no_plan`).

### What would unblock it

An amendment to the acceptance file (not Build's to make):

- Fault 1: set `THE_29TH = date(2026, 12, 28)`, so the entry is a dinner on the one plan date.
  Tried temporarily and reverted: 14 of the 15 test cases then passed, the remaining one being
  fault 2. The name `THE_29TH` should change with it.
- Fault 2: assert there is no `plan-list-item-<id>` element instead of no `plan-list`.
  `tests/acceptance/test_f81_describe_plan.py:97` has the same assertion and will hit the same
  failure when its task enables it.

The alternative for fault 2 is to stop rendering the empty list, which changes a template and the
existing integration test above, outside this plan.

## Files Changed

- `src/mealie_manager/db/repositories.py`: `stored_counted`
- `src/mealie_manager/domain/insights.py`: `counted` argument, docstrings
- `src/mealie_manager/domain/suggestions.py`: `counted` argument of `place`
- `src/mealie_manager/services/planning.py`: insights, counted line and card highlighting
- `src/mealie_manager/services/plan_editing.py`: swap date rule and reuse ranking
- `src/mealie_manager/services/suggestion.py`: placement and search ingredient list
- `tests/unit/test_insights.py`, `tests/unit/test_suggestions.py`,
  `tests/integration/test_plan_counted.py`: new tests

## Validation Evidence

| Command | Tree | Result |
|---|---|---|
| `factory/validate all` | AT-083 enabled, first run | FAIL: lint (2 files unformatted), typecheck pass, tests 9 failed, 2361 passed, 38 skipped, 12 deselected |
| `factory/validate all` | AT-083 enabled, after `ruff format` | FAIL: lint and typecheck pass, tests 9 failed, 2361 passed, 38 skipped, 12 deselected |
| `factory/validate all` | committed tree, AT-083 skipped | PASS 3/3: 2355 passed, 53 skipped, 12 deselected |

All 9 failures were AT-083 cases. The contract tests skipped (`MEALIE_TEST_URL` not set).

## Acceptance Tests Enabled

None. AT-083 keeps its ten skip markers and stays `enabled = false`, for the reasons above. The
acceptance file and `acceptance.toml` are unchanged from the start of this pass.

## Assumptions and Follow-ups

- `git checkout --` on the two acceptance files was denied, so the temporary edits were undone with
  the Edit tool; `git status` showed both files unmodified afterwards.
- `factory/decisions.md` and `factory/work/T091/` were left uncommitted for the factory.

## Standards Additions

None.
