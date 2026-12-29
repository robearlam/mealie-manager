# Build Record — T091: Show counted meals in chips, swaps and the web search

Task: T091
Run: RUN-2026-12-29-T091-BUILD-REV3
Date: 2026-12-29

## Summary

T091 is implemented and AT-083 is enabled and passing. `factory/validate all` passes.

The behaviour (plan slices 1 to 3) was committed earlier in `34cf33a`:

- `plan_insights` takes the counted recipe ids: they raise `×N` for planned names only and leave
  "to buy" alone.
- `place` takes the counted names and adds them to the reuse score.
- Swap options apply the date rule to stored counted meals (only when `no_repeat_days > 0`) and
  count their names in the preference ranking.
- The web search's ingredient list and the suggestion cards' highlighting include counted names.
- `stored_counted(plan)` reads the stored list; no new Mealie read.

That pass escalated because AT-083 could not pass as written. The test amendment was approved by
the human and committed in `a293e0a`. This pass did plan slice 4: removed the ten skip markers and
set AT-083 to `enabled = true`. No implementation change was needed.

## Files Changed

This pass:

- `tests/acceptance/test_f82_reuse_mealie_meals.py`: skip markers removed only
- `factory/backlog/acceptance.toml`: AT-083 `enabled = true`

Earlier in the task (`34cf33a`):

- `src/mealie_manager/db/repositories.py`: `stored_counted`
- `src/mealie_manager/domain/insights.py`: `counted` argument, docstrings
- `src/mealie_manager/domain/suggestions.py`: `counted` argument of `place`
- `src/mealie_manager/services/planning.py`: insights, counted line and card highlighting
- `src/mealie_manager/services/plan_editing.py`: swap date rule and reuse ranking
- `src/mealie_manager/services/suggestion.py`: placement and search ingredient list
- `tests/unit/test_insights.py`, `tests/unit/test_suggestions.py`,
  `tests/integration/test_plan_counted.py`: new tests

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate all` | PASS 3/3: lint pass, typecheck pass (293 files), tests 2370 passed, 38 skipped, 12 deselected |

The contract tests skipped (`MEALIE_TEST_URL` not set).

## Acceptance Tests Enabled

- AT-083 (`tests/acceptance/test_f82_reuse_mealie_meals.py`), `enabled = true`.

## Assumptions and Follow-ups

- `tests/acceptance/test_f81_describe_plan.py:97` was noted in the earlier pass as asserting there
  is no `plan-list` element when there are no plans, although the template renders the empty list.
  The task that enables it should check this. Not changed here.
- `factory/decisions.md` and `factory/work/T091/notes.md` were left for the factory.

## Standards Additions

None.
