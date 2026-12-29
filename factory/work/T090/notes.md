# T090 notes

- Build 88a82e5: validate all passed. Migration is 0015 (ADR-032 says 0014, which T089 took).
- Until T091: chips, "to buy", swaps and suggestions ignore counted meals (by plan).

- Correctness pass: 2 nits (swap ignores counted meals; insights chips ignore them). QA
  confirmed both, non-blocking, T091 scope. QA: Pass With Minor Issues.

## Follow-ups
- At 375 px the new checkbox label wraps and sits tight against its box borders (cosmetic).

## Carry-forward to T091
- Swap (`services/plan_editing.py`) and `plan_insights` (`services/planning.py`) must take counted
  meals into account.
- AT-083 `no_repeat_off_blocks_nothing` and `save_leaves_the_counted_entry_alone` would pass
  without counting anything (QA).
- AT-083 (`tests/acceptance/test_f82_reuse_mealie_meals.py`): most examples plan one day from
  2026-12-28 with the counted meal on 2026-12-29, outside the plan, so ADR-032 does not count it.
  Build expects `counted_ingredients_drive_the_choice`, `the_counted_meals_stay_until_regenerate`
  and `the_web_search_is_asked_to_use_counted_ingredients` to fail as written (read, not run).
  Logged in factory/decisions.md.
