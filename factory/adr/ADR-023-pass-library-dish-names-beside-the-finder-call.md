# ADR-023: Pass the library's dish names beside the finder call

Date: 2026-12-04

## Status

Accepted (RUN-2026-12-04-PROJECT-ARCHREV)

Amends ADR-020 (its **Search** paragraph; clarifications to the classification step, web titles and
test fakes) and ADR-007 (finder protocol). The rest of ADR-020 stands and is built in increment 8.

Amended by ADR-030: preferences and meals also reach the search beside the call, through `prefer`.

## Context

PRD 008 delivers PRD 007 C1, which ADR-020 designed and nothing built. ADR-020 gave
`find_recipe_urls` a fifth argument, `dish_names`. The active test
`test_f43_find_more_after_a_failed_search_finds_suggestions` (AT-044) replaces `find_recipe_urls`
with a stand-in that takes exactly the four earlier parameters, in a run whose library has a dish
name. The PRD does not supersede it, so the call must not change.

## Decision

**Finder.** `find_recipe_urls(ingredients, count, exclude_domains, exclude_urls=())` keeps its
signature and its call. `RecipeUrlFinder` gains a method beside it:

`avoid_dishes(dish_names: Sequence[str]) -> None`

It replaces the names that this finder's later searches ask the provider to avoid; an empty
sequence clears them. It makes no request. The three adapters share one implementation in
`clients/llm/base.py` (a mixin with an empty default) and pass the names to
`build_prompt(ingredients, count, exclude_domains, exclude_urls=(), dish_names=())`. With no names
the prompt is the same as today's.

`SuggestionService` calls `avoid_dishes` with the sorted, unique names it holds before every
`find_recipe_urls` call, so a name added by an auto-import reaches the next search. The call is
never conditional on the finder's type or signature.

**Classification failure.** `plans.classification_failed` for a web title is set by a repository
method that sets only that flag to true and never clears `ingredients_failed`; it is committed at
once, before the next network call. Only a failed request (`LlmError`, including a cut-off reply,
or a classifier that cannot be built) is a failure. A reply that merely leaves the title out, or
gives a bad value, means that page is checked by URL only, with no flag and no notice.

**Fakes.** `FakeUrlFinder.avoid_dishes` keeps the names, and `find_recipe_urls` copies them into
`FinderCall.dish_names` (default `()`). `FakeClassifier` gains `classify_dish_names`, which runs its
JSON reply through the real parser; logs each request in the same `requests` list with kind
`"dishes"`; offers `dish_name(title, name)` to script a title and `fail_dishes` to fail only these
requests (`fail` still fails every request). The default name is the normalised title.

## Consequences

- AT-044 and every other earlier acceptance test stay unchanged.
- The finder holds state between `avoid_dishes` and the search. A finder is used by one run at a
  time and is told the names before every search, so nothing stale is sent by the service.
- A caller that never calls `avoid_dishes` gets today's search; URL and name drops still apply to
  replies.

## Alternatives Considered

- **ADR-020's fifth argument:** breaks AT-044.
- **Pass it only when there are names, or inspect the signature:** AT-044's run has names, and
  inspection would make behaviour depend on the shape of a stand-in.
- **A second search method `find_other_recipe_urls`:** the service would stop calling
  `find_recipe_urls`, so AT-044 and the progress overlay test would no longer intercept the search.
- **Names given to the finder factory:** changes `FinderFactory` and `ProviderService`, and could
  not add a name between searches.
