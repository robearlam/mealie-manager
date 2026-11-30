# T015 — Mealie scrape preview and import
Epic: E6
Milestone: M2
Depends on: T010
Size: S
Priority: 70
Acceptance tests: None

## Summary

The two Mealie calls web suggestions need: preview a URL without writing anything, and import it
as a recipe (PRD features 6, 7 and 9, ADR-005).

## Scope

In scope:
- `MealieClient.test_scrape(url)`: Mealie's `test-scrape-url` endpoint, 30 s timeout, returns a
  domain type with name, ingredient lines, servings and the URL; any Mealie failure, a page with
  no name or no ingredients, or a non-JSON answer raises a `MealieError` subclass. It never writes.
- `MealieClient.create_from_url(url)`: Mealie's `create-url` endpoint; returns the new recipe's
  slug or id, and then the caller can fetch it with `get_recipe`. A duplicate URL or a scrape
  failure raises a `MealieError`.
- `FakeMealie`: a handler for each endpoint. `test-scrape-url` reads `pages` and fails for an unknown
  URL the way Mealie does; `create-url` adds a recipe to `recipes` with `org_url` set to the URL
  (the fake already counts `test-scrape-url` as non-writing). `writes` records `create-url`.
- Unit/integration tests for both methods against the fake: success, unknown URL, empty
  ingredient list, Mealie 401 and 500, connection error.
- Contract tests in `tests/contract/` for both methods against the pinned Mealie and its fixture
  page server; they skip without `MEALIE_TEST_URL`. They clean up the created recipe.

Out of scope: deciding when to call them (T017, T018, T019).

## Acceptance Criteria

- [ ] `test_scrape` leaves `fake_mealie.writes` empty; `create_from_url` adds exactly one write.
- [ ] An imported recipe has `org_url` equal to the URL passed in (what AT-013 later relies on).
- [ ] Mealie error text is mapped through the existing `MealieError` messages; nothing new reaches
      the UI uncaught.
- [ ] `clients/mealie.py` remains the only place using Mealie's camelCase field names.
- [ ] `factory/validate all` passes.

## Notes

Contract tests cannot run in the factory. If the first real run shows Mealie behaves differently from
`FakeMealie`, fix the fake in the same change as the standards require (testing standard, contract
tests). T022 owns running the contract suite against the pinned image.
