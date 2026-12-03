# T060 — Parse imported ingredients
Epic: E22
Milestone: M8
Depends on: None
Size: L
Priority: 100
Acceptance tests: AT-054

## Summary

Every recipe the app imports, approved or auto-imported, has its ingredients parsed by Mealie's NLP
parser and saved to Mealie (PRD 007 C4, ADR-021).

## Scope

In scope:
- `MealieClient` methods for the parser, listing and creating foods and units, and saving parsed
  ingredients, as in ADR-021.
- `services/ingredient_parsing.py`, called only from the one import path, including the finishing
  Approve of a pending read-back.
- Missing foods and units are created once; existing ones are matched by name, case ignored.
- The update sends only `recipeIngredient` and `settings`, with `disableAmount` false.
- The suffix "; its ingredients weren't parsed", including in the run notes for auto-imports.
- `FakeMealie`: the new routes and the helpers listed in the docstring of
  `tests/acceptance/test_f53_parse_ingredients.py`. The parser succeeds by default.
- Contract tests against Mealie v2.8.0; they delete what they create.

Out of scope: re-parsing earlier imports or the user's own recipes; classification at import time;
retrying a failed parse.

## Acceptance Criteria

- [ ] AT-054 is enabled and passes.
- [ ] A successful auto-import stays silent.
- [ ] A failure in the parser, a food or unit call or the recipe update leaves the recipe imported
      and unchanged, logs only the error class, and never repeats the import.
- [ ] A recipe with no ingredient line to parse makes no parser call and no update.
- [ ] The update keeps each line's reference id, title and original text, and the other settings.
- [ ] The cache holds the recipe as read after the update, so the next plan does not re-read it.
- [ ] No SQLite write transaction is open across the new Mealie calls.
- [ ] Every new client method has a `FakeMealie` handler and a contract test.
- [ ] AT-048 and the other active tests pass unchanged.
- [ ] `factory/validate all` passes.

## Notes

The paths and payloads in ADR-021 are not verified. The contract tests win over the ADR; correct the
fake to match.
