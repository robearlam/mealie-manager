# ADR-017: Plain-string ingredient lines and a recorded scrape reply

Date: 2026-12-02

## Status

Accepted (RUN-2026-12-02-PROJECT-ARCHREV)

Amends ADR-005 (ingredients, fake) and ADR-003 (how the scrape happy path is proven).

Amended by ADR-019 (RUN-2026-12-03-PROJECT-ARCHREV): preview servings fall back to `recipeYield`.

## Context

Mealie v2.8.0's `test-scrape-url` returns schema.org shape, with `recipeIngredient` as plain strings.
The app read only objects, and `FakeMealie` returned objects, so every test passed while every real
page was dropped. Real Mealie refuses to scrape local addresses, so CI cannot check the happy path
against a fixture page, and CI must not depend on a live public website.

## Decision

- `clients/mealie.py` reads a `recipeIngredient` entry that is a string as
  `IngredientLine(None, text)`, trimmed; a blank string is not usable. Objects are read as today, and
  the no-name and no-ingredient drop rules are unchanged.
- The reply is kept as a fixture, `tests/fakes/recorded/mealie_v2_8_0_test_scrape.json` ("Beef
  Stew", with the three ingredient strings given at the intake checkpoint). A unit test feeds it
  through `MealieClient.test_scrape`.
- `FakeMealie`'s test-scrape returns plain strings by default; a switch returns object entries.
  Recipe detail (`GET /api/recipes/{slug}`) keeps objects.
- CI needs no change: `.github/workflows/ci.yml` already runs `tests/contract` against a
  `mealie:v2.8.0` service with `MEALIE_TEST_REQUIRED=1`, and the contract conftest creates the API
  token.
- Live smoke test: one new test that runs Make plan with a real provider key against the Mealie at
  `MEALIE_SMOKE_URL` with `MEALIE_SMOKE_API_KEY`, on a temporary database, and asserts at least one
  web suggestion. It skips when those are unset. With an empty allow list it writes nothing to
  Mealie.

## Consequences

- The recorded reply is only as true as its source. A Mealie version bump must re-record it.
- The scrape happy path is still not checked live by CI; the smoke test covers it by hand.

## Alternatives Considered

- **A public recipe page in CI:** flaky and depends on a third party.
- **Making the fixture server look public to the container:** network tricks that fight Mealie's
  protection.
