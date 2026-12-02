# T045 — Plain-string ingredient lines
Epic: E16
Milestone: M6
Depends on: None
Size: S
Priority: 100
Acceptance tests: AT-034

## Summary

Web pages that real Mealie previews with plain-string ingredient lines become suggestions
(PRD 005 C1, ADR-017).

## Scope

In scope:
- `clients/mealie.py` reads a string `recipeIngredient` entry as `IngredientLine(None, text)`,
  trimmed; a blank string is not usable. Object entries are read as today.
- The recorded reply `tests/fakes/recorded/mealie_v2_8_0_test_scrape.json` ("Beef Stew", with the
  three strings in the intake's Risks) and a unit test that feeds it through
  `MealieClient.test_scrape`.
- `FakeMealie` test-scrape returns plain strings by default, with a switch for object entries.
  Recipe detail keeps objects.

Out of scope: any `.github/` change, and how recipe detail is read.

## Acceptance Criteria

- [ ] AT-034 is enabled and passes; AT-010 still passes unchanged.
- [ ] The recorded reply parses to three ingredient lines.
- [ ] Object entries are still read (a test uses the fake's switch).
- [ ] `factory/validate all` passes.

## Notes
