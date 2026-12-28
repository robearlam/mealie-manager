# QA Review — T088: Tell the web search the preferences and meals, and drop bad matches

Task: T088
Run: RUN-2026-12-29-T088-QA
Date: 2026-12-29
Base: d56de615d529ca262c79d036a8fff1e4533ca903 (head 99b1fe6)

## Verdict

Pass With Minor Issues

All criteria are met in the code and tests. One Medium spec question, not blocking. The live smoke test was not run.

## Acceptance Criteria Review

Criteria are numbered as in the plan, which covers the task's six. `factory/validate all` was run for this review: PASS 3/3 (2254 passed, 61 skipped, 12 deselected).

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Each adapter's request holds the three fixed phrases and both meal names; `prefer` makes no request | Met | `clients/llm/base.py` `build_prompt` and `FinderMixin.prefer`; `anthropic.py`, `openai.py` and `gemini.py` pass both values. `test_request_prompt_states_the_preferences_and_meals` in each adapter's test file. |
| 2 | With nothing ticked the request differs by the meals line only | Met | `test_prefer_without_preferences_adds_the_meals_line_only` in each adapter's test file; `test_llm_prompt.py`. |
| 3 | `find_recipe_urls` unchanged; `prefer` called before every search with the plan's stored values | Met | `services/suggestion.py` `_ask` is the one search call site; `_start` reads `plan.preferences` and `plan.meals`. `test_every_search_carries_the_plans_preferences_and_meals` covers a multi-search run and Find more. |
| 4 | A high-calorie preview is not stored or imported, its URL is excluded, the shortfall is asked for | Met | `_consider` returns before placement, `add` and auto-import. `test_a_poor_match_is_not_stored_and_the_next_search_asks_for_the_shortfall`, `test_a_poor_match_on_an_allowed_site_is_not_imported`. |
| 5 | Unknown or medium is kept | Met | `test_unknown_medium_and_mealie_low_previews_are_kept`. |
| 6 | Mealie's figure wins measure by measure; failed or missing classification leaves the figures | Met | `_preview_levels` uses `merge_levels`; the parametrised tests in both directions and `test_a_failed_classification_leaves_only_the_mealie_figures`. |
| 7 | Nothing ticked drops nothing | Met | `test_nothing_is_dropped_without_a_preference_and_every_known_level_is_stored`. |
| 8 | `test_scrape` returns nutrition, or an empty one | Met | `clients/mealie.py` `_scrape_preview`; `test_scrape_reads_nutrition`, both cases. |
| 9 | No extra LLM request | Met | `services/classification.py` takes levels from the same reply as the meal fit; the test asserts one recipe request. |
| 10 | Known levels stored; unknown absent; no figure stored | Met | `level_record`; stored JSON asserted with both sources; `test_level_record_holds_known_measures_only`. |
| 11 | `0014` gives existing suggestions `{}` | Met | `0014_suggestion_levels.py`; `test_0014_gives_existing_suggestions_empty_levels`. |
| 12 | The live smoke test reports preview nutrition | Met in code, not run | `tests/smoke/test_plan_run.py` wraps `MealieClient.test_scrape` and warns with the counts before asserting; no `filterwarnings` setting turns that warning into an error. The test makes billed calls and was not run, so whether real previews carry nutrition is unverified. |
| 13 | Earlier search tests pass unedited; `factory/validate all` passes | Met | The test diff only adds, apart from import lines and the migration head moving from `0013` to `0014`. No acceptance test file changed. Validation passed. |

Not run: the smoke test (criterion 12's live report) and the Mealie contract tests (`MEALIE_TEST_URL` not set). There is no contract test for preview nutrition, as the task's notes say.

No mockup is named by the task, so no screen comparison applies. `.github/` is unchanged. AT-081 stays skipped and untouched.

## Correctness Pass Findings

| Finding | Resolution |
|---|---|
| 1. `services/suggestion.py:506`: with Lower calorie ticked, a kilojoule value ("1500 kJ") is read as kcal, overrides an AI "low", and the page is silently dropped | Spec question, non-blocking (issue 1). Confirmed by reading `calorie_level`, `merge_levels` and `poorly_matches`. It follows PRD 014 N1 (first number in the value) and ADR-029, which accepts that kJ values give wrong levels. Resolution added to the decision log. |
| 2. `services/suggestion.py:315`: `_import_and_apply` caches only Mealie's levels and does not carry `row.levels` over | Rejected as a T088 defect. The behaviour is as described and predates this task, but writing the suggestion's AI levels on import is T089's scope, with its own acceptance criterion for auto-import; T088 lists it as out of scope. `row.levels` keeps each level's source, so T089 has what it needs. |

## Issues

| # | Severity | Blocking | Issue | Why it does not block |
|---|---|---|---|---|
| 1 | Medium | No | A page giving energy in kilojoules is levelled as high calorie (`domain/levels.py:55-62`), so with Lower calorie ticked it is neither queued nor imported, also on an Always allow site (`services/suggestion.py:505-507`). Whether real Mealie previews keep the unit is unverified. | The code does what PRD 014 N1, ADR-029 and ADR-030 say. Changing it is a spec decision. |

### Follow-ups

One candidate task, "Handle kilojoule nutrition values": after the hand-run smoke test shows what real previews carry, amend ADR-029 so that a value marked kJ is converted or treated as not known, for library recipes and previews alike.

## Test Coverage Review

- Criteria 1 to 11 each have a test that depends on the new code: the new method, field, column or drop rule.
- Criterion 3: Make plan and Regenerate are not driven separately for `prefer`; they share the one call site that the service test exercises.
- Criterion 12: the reporting code has no automated run; the smoke test is deselected by design.
- Criterion 13: the full suite passed in this review.
- No new subclass or stand-in of an internal interface; the shared fakes were extended under the names the testing standard gives. The smoke test's wrapper calls the real client method and is not an acceptance test.
