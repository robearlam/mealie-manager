# Build Record — T043: One-time tag re-read

Task: T043
Run: RUN-2026-12-02-T043-BUILD
Date: 2026-12-02

## Summary

Added `app_settings.tags_reread_done` (migration 0008). `LibraryService.refresh(full_detail=...)` reads
every recipe's detail when asked and reports `detail_failed`. `PlanService._refresh_library()` (used by
`create` and `regenerate`) does a full read until one clean pass, then sets the flag; a failed per-recipe
read leaves it false so the next plan retries, and the plan is still produced. Auth and unreachable
errors still fail the plan and leave the flag false. The slice order of the plan was followed. The plan's
section headings needed no change (factory-verify headings passes for this template).

## Files Changed

- `src/mealie_manager/db/migrations/versions/0008_tags_reread_flag.py` (new)
- `src/mealie_manager/db/models.py`, `src/mealie_manager/db/repositories.py`
  (`SettingsRepository.mark_tags_reread_done`)
- `src/mealie_manager/services/library.py` (`full_detail`, `detail_failed`, `_changed` helper)
- `src/mealie_manager/services/planning.py` (`_refresh_library`)
- `tests/conftest.py` (`reset_tags_reread` fixture)
- `tests/acceptance/test_f32_tags_reread.py` (skip markers removed; the now-unused `pytest` import
  removed so lint passes)
- `tests/integration/test_migrations.py`, `tests/integration/test_library_service.py`,
  `tests/integration/test_tags_reread.py` (new)
- `factory/backlog/acceptance.toml` (AT-033 enabled)

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (203 source files); test pass,
  1478 passed, 28 skipped, 9 deselected.
- An earlier run failed on two of my own new tests (tag case, and a default-refresh failure test with
  no changed recipe); fixed in the tests, one validate-fix round.

## Acceptance Tests Enabled

AT-033 (`tests/acceptance/test_f32_tags_reread.py`, 3 tests): skip markers removed, `enabled = true` in
`factory/backlog/acceptance.toml`; all pass.

## Assumptions and Follow-ups

- Mealie tags are stored lowercased in the cache; tests assert lowercase.
- No existing test needed a changed detail-GET count.
- Standards Additions: fixture `reset_tags_reread` in `tests/conftest.py`; setting column
  `app_settings.tags_reread_done`.
- No CI changes.
