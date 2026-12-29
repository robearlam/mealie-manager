# QA Review — T091: Show counted meals in chips, swaps and the web search

Task: T091
Run: RUN-2026-12-29-T091-QA-REV3
Date: 2026-12-29
Base: fc012e79c73f87ede2f05b705b7953298029f3db (head ce5c420)

## Verdict

Pass With Minor Issues

All ten plan criteria are met and AT-083 is enabled and passing. The two issues are a stale docstring and a small test gap.

## Acceptance Criteria Review

Criteria are numbered as in the plan, which covers the task's four. `factory/validate all` was run for this review: PASS 3/3 (2370 passed, 38 skipped, 12 deselected).

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | `×N` counts planned slots and each counted meal | Met | `plan_insights` loops over the counted ids with repeats kept. `test_counted_meals_raise_counts_but_never_what_to_buy` counts the same id twice; AT-083 asserts `chicken ×2` for six seeds. |
| 2 | Shared needs one planned use and two uses overall | Met | Counted names are intersected with the planned names before counting. `test_counted_meals_alone_share_nothing_and_staples_and_unknown_ids_add_nothing`. |
| 3 | "To buy", saving, leftovers, preference figures, level chips and shopping list ignore counted meals | Met | `suggestion_saving` and `preference_figures` are unchanged and still get only the plan's slots; `_library_points` still gets planned ids only. Tests: `test_saving_ignores_counted_recipes_in_the_library`, AT-083 `summary-to-buy` 3 and its save case. |
| 4 | Swap date rule before and after a counted date; nothing blocked at 0 | Met | `_allowed` adds counted dates only when `no_repeat_days > 0`; `swap` uses the same list. `test_a_counted_date_blocks_the_recipe_as_a_swap_until_no_repeat_is_off` covers GET, POST and 0. See issue 2 for the direction. |
| 5 | Swap ranking on a preference plan includes counted names | Met | `_rank` extends the other cooked recipes. The ranking test puts the sharing recipe ahead of "Apple pie", which would be first without the change. |
| 6 | Placement scores reuse with counted names, now and per swap | Met | `score()` in `place` appends them in both cases. The unit test gives NONE without them and SWAP with them; the route test checks `data-placement`. |
| 7 | The search's ingredient list includes counted names | Met | `_start` adds the resolved names to `plan_keys`, which `_ask` sends. AT-083 asserts `soy sauce`, which only the counted meal uses. |
| 8 | Cards mark counted ingredients as shared | Met | `used_keys` in `_suggestion_views`. The route test finds `data-shared` on peppers and rice, which no planned recipe uses. |
| 9 | No Mealie meal-plan read on a view or for the counted meals on an edit | Met | All three services use `stored_counted(plan)`. The request log is unchanged after a page view. An edit still makes only the history read it made before. |
| 10 | No counted meals: as before; `factory/validate all` passes | Met | Every new argument defaults to empty and an empty stored list adds nothing. No existing unit or integration test changed an assertion. Run above. |

**AT-083 amendment.** The dispatch says the human approved the edit in `a293e0a`, and the commit message says the same. The diff was checked against PRD 014 N4 and does not weaken the contract:

- The counted meal moves to 2026-12-28, so it is on a date of the one-day plan. The PRD counts only meals on the plan's dates.
- The five-day no-repeat case keeps the PRD's 2026-12-29.
- The failed-run case now asserts that no `plan-list-item-<id>` exists. It still proves no plan was stored, and `/plans` always renders the empty list.
- `ce5c420` removes only the ten skip markers and sets `enabled = true`.

No other acceptance test file was touched.

Not run: the Mealie contract tests (`MEALIE_TEST_URL` not set) and the smoke tests. No criterion depends on them, because the task adds no Mealie or LLM call. The task names no mockup and changes no template or style, so `factory/validate screens` was not run. The diff has no workflow changes.

## Correctness Pass Findings

The pass reported no findings. Its note, that a counted recipe that later leaves the library cache stays in the "Counting N meals" line but drops out of chips, ranking and search until Regenerate, was confirmed by reading. It matches the recorded plan decision and ADR-032, so it is not an issue.

## Issues

| # | Severity | Blocking | Issue | Why it does not block |
|---|---|---|---|---|
| 1 | Low | No | The docstring of `PlanService._shared` (`services/planning.py:404`) still says "two or more cooked meals use", and that of `shared_ingredients` (`domain/suggestions.py:61`) still says "the plan already uses". Both now include counted meals. | Wording only; the behaviour is right. |
| 2 | Low | No | The swap route test covers only a slot before the counted date, not one after it. | `_allowed` passes the dates to `swap_allowed`, which handles both directions in one branch and is the function the plan's own cooks already use. |

### Follow-ups

- Candidate task, or part of the next change in these files: issues 1 and 2.
- T092: `tests/acceptance/test_f81_describe_plan.py:97` asserts there is no `plan-list` on `/plans`, but the page always renders it. As it stands that assertion will fail when T092 enables the test, so it needs the same human-approved amendment first.

## Test Coverage Review

- Criteria 1, 2 and 4 to 8 have tests that would fail without the change. Criteria 3, 9 and 10 say what must not change; they have direct assertions for "to buy", saving, the shopping list and page-view reads, and otherwise rest on unchanged code and the existing tests.
- The placement route test sets `no_repeat_days=7`, so the counted recipe cannot be planned itself and the shared marks can come only from the counted meal.
- The tests use the shared fakes; there is no new stand-in or subclass of an internal interface.
