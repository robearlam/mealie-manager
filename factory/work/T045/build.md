# Build Record — T045: Plain-string ingredient lines

Task: T045
Run: RUN-2026-12-02-T045-BUILD
Date: 2026-12-02

## Summary

`MealieClient.test_scrape` now reads plain-string `recipeIngredient` entries, trimmed, through a
scrape-only `_scrape_line` wrapper (ADR-017). Blank strings are not usable lines. Object entries,
the drop rules and recipe detail are unchanged. `FakeMealie` returns plain strings from
test-scrape by default, with `scrape_object_entries` for objects. Added the recorded v2.8.0 reply
fixture. Commit a34c8c3.

## Files Changed

- `src/mealie_manager/clients/mealie.py`
- `tests/fakes/fake_mealie.py`
- `tests/fakes/recorded/mealie_v2_8_0_test_scrape.json` (new)
- `tests/unit/test_mealie_client_scrape.py`
- `tests/acceptance/test_f33_scrape_lines.py` (skip markers removed, plus the `import pytest` they
  alone used, which lint would reject)
- `factory/backlog/acceptance.toml` (AT-034 enabled)
- `factory/decisions.md`, `factory/work/T045/plan.md` (from planning, committed here)

No dependency, migration or CI change.

## Validation Evidence

`factory/validate all`: PASS (3/3), first round.

- lint (`ruff check`, `ruff format --check`): pass, 222 files formatted
- typecheck (`mypy`): pass, no issues in 217 source files
- test (`pytest`): 1637 passed, 18 skipped, 9 deselected, 3 warnings

The run includes AT-010 (`test_f06_web_suggestions.py`, unedited). Contract tests skipped because
`MEALIE_TEST_URL` is not set.

## Acceptance Tests Enabled

- AT-034: `tests/acceptance/test_f33_scrape_lines.py`
  - `test_f33_plain_string_lines_become_a_suggestion`
  - `test_f33_a_page_with_only_blank_lines_is_still_dropped`

## Assumptions and Follow-ups

- The recorded reply is hand-written from the intake's strings, not captured from a live Mealie.
  Re-record it on a Mealie version bump (ADR-017).
- The ingredient key for the first beef line is untidy (noted in the plan's Risks). The parser was
  not changed.

## Standards Additions

- `tests/fakes/recorded/mealie_v2_8_0_test_scrape.json`: recorded reply location and naming
  (the testing standard already names the directory).
- `FakeMealie.scrape_object_entries`: switch for object-shaped test-scrape entries.
