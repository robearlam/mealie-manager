# T016 Build: Suggestion storage and placement

Run: RUN-2026-11-30-T016-BUILD

## Summary

Implemented all three slices of the plan.

- Domain: `SuggestionStatus` and `Placement` StrEnums in `domain/models.py`. New pure `domain/suggestions.py` with `PlacementChoice` and `place`. An empty slot is filled first (slot order, variety-allowed via `variety.swap_allowed`). Otherwise the allowed recipe slot with the strictly lowest non-staple distinct count is swapped, with ties going to the earlier slot. Otherwise the result is none. Leftover slots are never a target.
- Persistence: ORM `Suggestion` and `DeniedUrl`, and Alembic revision `0004_suggestions.py` (hand-written to match the ORM; the drift check passes). `target_slot_id` is ON DELETE SET NULL and `plan_id` is ON DELETE CASCADE. `denied_at` uses `DateTime(timezone=True)` because `UtcDateTime` does not exist in the repo.
- Repositories: `SuggestionRepository` (add, for_plan, get, set_status, delete_for_plan) and `DeniedUrlRepository` (add, is_denied, clear).

Headings check: `factory-verify headings build.md` returned Summary, Files Changed, Validation Evidence and Acceptance Tests Enabled, which this record uses. The plan was not modified.

## Files Changed

- `src/mealie_manager/domain/models.py` (enums)
- `src/mealie_manager/domain/suggestions.py` (new)
- `src/mealie_manager/db/models.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/db/migrations/versions/0004_suggestions.py` (new)
- `tests/unit/test_suggestions.py` (new)
- `tests/integration/test_suggestion_repository.py` (new)
- `tests/integration/test_migrations.py` (expected tables, head `0004`, M1-data upgrade test)

## Validation Evidence

- `uv run ruff format .`: reformatted one file, then clean.
- `factory/validate all`, first run: lint failed (E501), typecheck failed (kwargs typing in a test helper), test failed (2 wrong expectations in my new unit tests). Fixed in the tests only.
- `factory/validate all`, second run: PASS (3/3). Lint passed, mypy strict found no issues in 117 source files, and pytest gave 624 passed, 37 skipped (pending acceptance tests and contract tests without `MEALIE_TEST_URL`).

## Acceptance Tests Enabled

None. The task's `Acceptance tests:` line is None. F06 to F09 stay pending until T017 and T018, and their skip markers are untouched.

## Assumptions and Follow-ups

- The unit tests do not use a separate named test for each of the 20 truth-table rows. Several rows are combined into one test (for example the staple rows and the `no_repeat_days=0` rows), though each row's situation is asserted.
- `denied_at` reads back naive from SQLite. Nothing reads it yet, so a later task that does must treat it as UTC.
- `place` takes `cooks` from the caller. T017 decides what to pass.
