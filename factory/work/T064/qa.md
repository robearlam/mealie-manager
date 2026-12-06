# QA Review — T064: Ask the web search for dishes the library lacks

Task: T064
Run: RUN-2026-12-06-T064-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint pass, typecheck pass (245 files), test pass (1916 passed, 21 skipped, 12 deselected).

## Acceptance Criteria Review

- AT-056 enabled (skip line and unused import removed, assertions untouched; `acceptance.toml` enabled). It passes in the full run.
- AT-044 and earlier acceptance tests pass unchanged. `find_recipe_urls` signature and call are untouched; `_ask` only adds `finder.avoid_dishes(...)` before it.
- `build_prompt` with no or blank names yields today's text: the new block is gated on a non-empty cleaned list (`base.py` diff). Unit test covers it.
- With names, the block sits after the seen-pages block and before the reply line, with the data-marker line, the "other dishes" line, and one `- name` line each (whitespace collapsed). The wording avoids "instructions" and "method" ("instruction" in the singular is not a forbidden phrase; the forbidden-phrase unit test with names passes).
- Three adapters inherit `FinderMixin` and pass `self._avoided_dishes`. `avoid_dishes` replaces, `()` clears, and makes no request (mixin unit test, respx tests).
- A mid-run auto-import name reaches the next search: `run.dish_names.add(dish)` (suggestion.py:553) feeds `sorted(run.dish_names)` at each `_ask`. Integration test covers it.
- `SuggestionService` calls `avoid_dishes` unconditionally before every search (suggestion.py:409).
- No `.github/` change. The earlier-increment test diff touched only the F55 acceptance file (marker removal), so no weakened assertions.
- No mockup named; UI screens not applicable.

## Correctness Pass Findings

1. base.py:129, unbounded list of names (claimed important): Confirmed as a real property, rejected as a defect. The plan's Risks section records "A long library makes a long prompt; capping is out of scope per the task", and ADR-023 specifies passing "the sorted, unique names it holds" with no cap. Capping would also contradict AT-056, which expects the full name list on every call. It is a spec question, not a defect. Recorded as non-blocking (Medium) and in the decision log; suggested for follow-up.
2. suggestion.py:409, names persist on the finder after the run (nit): Rejected. `ProviderService.finder()` builds a new finder from the factory on each call (providers.py:266-269), so no instance outlives its run. The service also resets the names before every search, and ADR-023 accepts this state.
3. base.py:129, no de-duplication or truncation (nit): Rejected for de-duplication. `run.dish_names` is a `set[str]` of normalised names (suggestion.py:126, 423), so the service already passes unique names, and ADR-023 puts uniqueness on the service. Truncation of length is not specified. Whitespace is collapsed and blank names are skipped in the prompt. Part of the non-blocking item below.

## Issues

1. Non-blocking, Medium: no cap on the number or length of dish names in the prompt. A library of thousands of recipes gives a long prompt, which could be slow or rejected by a provider. Does not block: the plan and ADR-023 accept it, AT-056 requires the full list, and normal libraries are small enough. Candidate follow-up below.

## Test Coverage Review

- Prompt: unit tests for no names, blank names, placement, collapse and forbidden phrases.
- Mixin: default, replace, clear (`tests/unit/test_finder_mixin.py`).
- Adapters: respx/fake-API tests for Anthropic, OpenAI and Gemini that the request carries `- lasagne`, that `avoid_dishes` makes no request, and that there is no section by default.
- Service: names on every search of a multi-search run and the mid-run import case.
- Acceptance: AT-056 would fail without the change (the finder's `dish_names` would stay empty).
- No new test defines its own stand-in of an internal interface: the shared `FakeUrlFinder` is used, so the D-044 rule is not triggered.

## Follow-ups

Candidate task: decide a cap for the dish-name list in the search prompt (count and per-name length), for example a limit with a deterministic choice of which names to keep. This needs a PRD or ADR decision first, because AT-056 and ADR-023 currently require the full list.
