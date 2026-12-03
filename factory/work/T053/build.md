# T053 — Preview servings and ingredient names: build

Run: RUN-2026-12-03-T053-BUILD

## Summary

All plan slices implemented as written.

- A test-scrape preview takes servings from a usable `recipeServings`, else from the first whole
  number in `recipeYield`.
- Free-text ingredient lines lose bracket pairs (innermost first) and one `/ <quantity>` measure
  after the leading quantity and unit.
- `FakeMealie`'s test-scrape sends `recipeYield` and never `recipeServings`.

The planner's regex behaviour and test cases, which it could not run, all passed unchanged.
As carried forward, the recorded-reply assertion now expects servings 6.

## Files Changed

- `src/mealie_manager/clients/mealie.py`
- `src/mealie_manager/domain/ingredients.py`
- `tests/fakes/fake_mealie.py`
- `tests/unit/test_mealie_client_scrape.py`
- `tests/unit/test_ingredients.py`
- `tests/unit/test_fake_mealie.py`
- `tests/acceptance/test_f40_preview_servings.py` (skip markers removed only)
- `tests/acceptance/test_f44_clean_ingredient_names.py` (skip markers removed only)
- `factory/backlog/acceptance.toml`

No dependency, CI, schema or UI change. `test_f33_scrape_lines.py` is unedited and passes.

## Validation Evidence

`factory/validate all` (one round): RESULT PASS (3/3).

- lint: PASS, 236 files already formatted
- typecheck: PASS, no issues in 231 source files
- test: PASS, 1746 passed, 26 skipped, 12 deselected, 11 warnings

The contract tests skip because `MEALIE_TEST_URL` is not set. The plan needs no new contract test.

## Acceptance Tests Enabled

- AT-041 `tests/acceptance/test_f40_preview_servings.py`
- AT-045 `tests/acceptance/test_f44_clean_ingredient_names.py`

## Assumptions and Follow-ups

- Follow-ups are the risks the plan already lists: cached library names stay until a recipe is
  edited in Mealie, and units outside the existing list are not handled.
- `factory/decisions.md` had an uncommitted change before this pass; it was left out of the commit.

## Standards Additions

None.
