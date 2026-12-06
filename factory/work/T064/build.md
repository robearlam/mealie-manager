# Build Record — T064: Ask the web search for dishes the library lacks

Task: T064
Run: RUN-2026-12-06-T064-BUILD

## Summary

Every web search now tells the provider which dishes the library already has and asks for other
dishes (ADR-023). The `RecipeUrlFinder` port gained `avoid_dishes`, held by a new `FinderMixin`
that the three adapters inherit. `build_prompt` takes `dish_names` and adds a data-marker line, a
"Find other dishes" line and one `- name` line per name after the seen-pages block; with no names
the prompt is unchanged. `SuggestionService._ask` calls `finder.avoid_dishes(sorted(run.dish_names))`
before each `find_recipe_urls`, so a dish auto-imported earlier in the run reaches the next search.
`find_recipe_urls` is unchanged.

Assumptions and follow-ups: none. No CI change. No standards additions.

## Files Changed

- `src/mealie_manager/clients/llm/base.py`: protocol method, `build_prompt(dish_names)`, `FinderMixin`.
- `src/mealie_manager/clients/llm/anthropic.py`, `openai.py`, `gemini.py`: inherit `FinderMixin`, pass `self._avoided_dishes`.
- `src/mealie_manager/services/suggestion.py`: `_ask` calls `avoid_dishes`.
- `tests/unit/test_llm_prompt.py`, `tests/unit/test_finder_mixin.py` (new): prompt and mixin tests.
- `tests/integration/test_llm_anthropic.py`, `test_llm_openai.py`, `test_llm_gemini.py`: request carries names, `avoid_dishes` makes no request, no section by default.
- `tests/integration/test_suggestion_service.py`: names on every search; mid-run import reaches next search.
- `tests/acceptance/test_f55_search_avoids_dishes.py`: skip marker (and its now-unused `pytest` import) removed, assertions untouched.
- `factory/backlog/acceptance.toml`: AT-056 `enabled = true`.

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (245 source files); test pass, 1916 passed, 21 skipped, 12 deselected.
- One earlier round failed lint (three E501 lines in the adapters) and typecheck (two comparison-overlap errors in the new mixin test); both fixed in round 2.

## Acceptance Tests Enabled

- AT-056 `tests/acceptance/test_f55_search_avoids_dishes.py::test_f55_the_search_lists_the_library_dish_names`: enabled in `factory/backlog/acceptance.toml`, passes.
