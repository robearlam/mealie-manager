# Build Record — T060: Parse imported ingredients

Run: RUN-2026-12-03-T060-BUILD
Date: 2026-12-03

## Summary

Every import (Approve, the finishing Approve after a failed read-back, and auto-import) now has its
ingredient lines parsed by Mealie's NLP parser and saved back, as the plan describes (ADR-021).
Missing foods and units are created once. A parse failure leaves the recipe imported, adds
"; its ingredients weren't parsed", and for an auto-import goes into the run notes.

**Unverified against real Mealie.** `MEALIE_TEST_URL` is not set, so every contract test skipped,
including the new `tests/contract/test_mealie_parsing.py`. Not verified:

- the parser, foods and units paths, payloads and reply shapes;
- that Mealie v2.8 accepts a `PATCH` with only `recipeIngredient` and `settings`. It is recorded as
  answering a partial PATCH with 500. The ADR was followed; the plan's fallback was not applied,
  because no contract test has shown a 500. If it does fail, every import would report
  "weren't parsed";
- that parsed values persist without per-line `isFood`/`disableAmount` changes;
- that `date_updated` from the detail equals the list's after the PATCH.

Assumptions and follow-ups:

- The contract test asserts a food for `2 cups flour` and that the parser creates no food or unit.
- A failed parse can leave foods or units already created in Mealie (for example when the save
  fails). They are reused by name on later imports.
- `factory/decisions.md` had an uncommitted change before this pass; it was not touched or
  committed.
- No CI change and no new dependency.

## Files Changed

- `src/mealie_manager/domain/models.py` — `NamedRef`, `ParsedIngredient`, `IngredientUpdate`
- `src/mealie_manager/clients/mealie.py` — parser, food, unit and save methods, `_patch`
- `src/mealie_manager/services/ingredient_parsing.py` — new
- `src/mealie_manager/services/suggestion.py` — parse after read-back; `ReviewResult.unparsed`
- `src/mealie_manager/messages.py` — `SUGGESTION_NOT_PARSED`
- `tests/fakes/fake_mealie.py` — new routes, full lines for imported recipes, `fail_request`
- `tests/unit/test_mealie_client_parsing.py` — new
- `tests/integration/test_ingredient_parsing.py` — new
- `tests/integration/test_suggestion_service.py` — new cases; the lock test covers the new calls
- `tests/contract/test_mealie_parsing.py` — new
- `tests/contract/conftest.py` — foods and units cleanup
- `tests/acceptance/test_f53_parse_ingredients.py` — skip markers and `import pytest` removed
- `factory/backlog/acceptance.toml` — AT-054 enabled

## Validation Evidence

Final run of `factory/validate all`: PASS (3/3).

- lint (`ruff check`, `ruff format --check`): pass, 245 files formatted
- typecheck (`mypy`): pass, 240 source files
- test (`pytest`): 1811 passed, 37 skipped, 12 deselected, 11 warnings

Earlier in this pass: `factory/validate test` passed after the source and fake changes (1755 passed,
39 skipped). The first `factory/validate all` failed typecheck on one missing annotation in the new
contract test; fixed, and the second run passed (one validate-fix round).

## Acceptance Tests Enabled

- AT-054 (`tests/acceptance/test_f53_parse_ingredients.py`, five tests): enabled and passing.
  AT-048 is unedited and passes.

## Standards Additions

- File location: `services/ingredient_parsing.py` (already named in AGENTS.md).
- `FakeMealie.fail_request(method, path, status)` for scripting any failing call.
