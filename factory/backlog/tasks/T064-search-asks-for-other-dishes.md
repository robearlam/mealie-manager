# T064 — Ask the web search for dishes the library lacks
Epic: E24
Milestone: M9
Depends on: T063
Size: S
Priority: 90
Acceptance tests: AT-056

## Summary

The web-search request lists the library's dish names and asks for other dishes (PRD 008 C1,
ADR-023).

## Scope

In scope:
- `RecipeUrlFinder.avoid_dishes(dish_names)`, one shared implementation in `clients/llm/base.py`
  used by the three adapters.
- `build_prompt(..., dish_names=())` lists the names, marked as data, and asks for other dishes.
- `SuggestionService` calls `avoid_dishes` with the sorted, unique names it holds before every
  search (Make plan, Regenerate, Find more).

Out of scope: any change to the `find_recipe_urls` signature or call; capping the list; the drop
rule (T063).

## Acceptance Criteria

- [ ] AT-056 is enabled and passes.
- [ ] AT-044 and the other earlier acceptance tests pass unchanged.
- [ ] With no names the prompt is the same as today's.
- [ ] A name added by an auto-import reaches the next search of the same run.
- [ ] `avoid_dishes` is never conditional on the finder's type or signature, and makes no request.
- [ ] `factory/validate all` passes.

## Notes

`FakeUrlFinder.avoid_dishes` and `FinderCall.dish_names` already exist.
