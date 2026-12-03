# Build Record — T060: Parse imported ingredients

Run: RUN-2026-12-03-T060-BUILD-2
Date: 2026-12-03

## Summary

Fix pass for one CI failure against real Mealie v2.8.0
(`tests/contract/test_mealie_parsing.py:91`). A recipe's detail spelled `dateUpdated` with `Z` and
the recipe list spelled the same instant with `+00:00`.

This affected behaviour, not only the test. `LibraryService.add` cached the detail's spelling and
`LibraryService.refresh` compares it, as text, with the list's. An imported recipe was therefore
read again on the next refresh, and a classification made in between was redone.

Fix: `clients/mealie.py` reads `dateUpdated` in one spelling for both the detail and the list: a
trailing `Z` becomes `+00:00`. The list's spelling was chosen because `refresh` has always cached
it, so those rows still match. A row cached from a detail with `Z` is read once more, then settles.

`FakeMealie` now matches real Mealie: the list sends `+00:00` and the detail sends `Z`.

The failing contract assertion is unchanged.

**Not run against real Mealie.** `MEALIE_TEST_URL` is not set, so every contract test skipped
locally, including `tests/contract/test_mealie_parsing.py`. CI has to confirm the fix. The CI run
that failed had 1831 other tests passing.

## Files Changed

- `src/mealie_manager/clients/mealie.py` — `_date_updated`, used by the list and detail mappings
- `tests/fakes/fake_mealie.py` — the two spellings; stored value uses the list's
- `tests/unit/test_mealie_client_parsing.py` — new cases: both replies read the same value
- `tests/unit/test_fake_mealie.py` — expects the list's spelling, and asserts the detail's
- `tests/unit/test_mealie_client.py` — expected value follows the fake's list spelling

## Validation Evidence

`factory/validate all`: PASS (3/3), first run, no validate-fix rounds.

- lint (`ruff check`, `ruff format --check`): pass, 245 files formatted
- typecheck (`mypy`): pass, 240 source files
- test (`pytest`): 1816 passed, 37 skipped, 12 deselected, 11 warnings

## Acceptance Tests Enabled

- None new in this pass. AT-054 (enabled in the first pass) stays enabled and passes.

## Assumptions and Follow-ups

- The normalisation assumes the two replies differ only in the UTC suffix, as the CI log shows.
- `factory/work/T060/ci-failure.log` was not committed.
- No CI change and no new dependency.

## Standards Additions

- None in this pass.
