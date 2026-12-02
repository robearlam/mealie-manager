# T047 — Web suggestion target
Epic: E16
Milestone: M6
Depends on: None
Size: M
Priority: 80
Acceptance tests: AT-035

## Summary

The app works towards the chosen number of web suggestions with up to 3 searches and says when it
falls short (PRD 005 C2, ADR-016).

Design: factory/design/screens/web-suggestions.png

## Scope

In scope:
- `find_recipe_urls(..., exclude_urls=())` in the protocol, `build_prompt`, the three adapters and
  `FakeUrlFinder`.
- `SuggestionService.discover(plan_id, max_requests=1)` as in ADR-016: target is the setting plus
  empty slots, follow-ups ask for the shortfall and exclude every URL seen, working state carries
  across requests, errors end the loop with their own message.
- `SuggestionService` commits after each stored suggestion, so no write transaction is open across
  a network call (ADR-015).
- Create and Regenerate pass 3; Find more keeps 1 request and no shortfall message. "Found <n> of
  <target> web recipes" follows any auto-import note.
- Web-search failures logged (provider, model, step `web_search`, error class only).
- `FakeUrlFinder.replies` and `FinderCall.excluded_urls` (contract in
  `tests/acceptance/test_f34_suggestion_target.py`).
- Update below-acceptance tests that count finder calls or expect no status.

Out of scope: the overlay and storing the message with the plan (T050).

## Acceptance Criteria

- [ ] AT-035 is enabled and passes; AT-010, AT-012 and AT-013 still pass unchanged.
- [ ] Integration tests cover: Find more makes one request with no shortfall message; a search
      error on a follow-up keeps accepted suggestions and shows only the error; auto-imports count
      towards the number found.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes
