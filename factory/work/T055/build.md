# Build Record — T055: Local start date and key characters

Task: T055
Run: RUN-2026-12-03-T055-BUILD

## Summary

Implemented the plan's five slices. Commit `ccc97d0`.

- `SystemClock.today()` is the local date of `now()`; `now()` stays UTC.
- The Dockerfile installs `tzdata`; `docker-compose.yml` sets `TZ: ${TZ:-UTC}` with a comment.
- A non-ASCII Mealie or provider key, typed or stored, is refused with `KEY_BAD_CHARACTERS`
  before any client or adapter is built. For a stored one, `connection()`, `finder()` and
  `classifier()` return None. New exception `KeyCharactersError`.

The planner had no shell. Its claims about the code were checked against the source and held.

Assumptions and follow-ups:

- `docker build` was not run here; CI's docker job is what proves the new `apt-get` line.
- ASCII control characters are still accepted, as the plan's Risks section says.
- No CI workflow change, no new dependency, no screen change.

## Files Changed

- `src/mealie_manager/clock.py`
- `src/mealie_manager/messages.py`
- `src/mealie_manager/services/settings.py`
- `src/mealie_manager/services/providers.py`
- `Dockerfile`
- `docker-compose.yml`
- `factory/backlog/acceptance.toml`
- `tests/acceptance/test_f45_local_start_date.py` (skip marker removed)
- `tests/acceptance/test_f46_non_ascii_keys.py` (skip markers removed)
- `tests/unit/test_clock.py`
- `tests/unit/test_packaging.py`
- `tests/integration/test_settings_routes.py`
- `tests/integration/test_provider_service.py`
- `tests/integration/test_provider_routes.py`

`factory/decisions.md` (planner's entries) and `factory/work/T055/` were left uncommitted.

## Validation Evidence

`factory/validate all`, three runs:

1. FAIL (0/3): a syntax error in `test_f46_non_ascii_keys.py` made by my marker removal.
2. FAIL (2/3): lint format only, spacing in the same file from the same edit. typecheck passed;
   test 1708 passed, 34 skipped, 12 deselected.
3. PASS (3/3):
   - lint: ruff check passed; 236 files already formatted.
   - typecheck: no issues in 231 source files.
   - test: 1708 passed, 34 skipped, 12 deselected, 11 warnings.

After the fix, the diff of both acceptance files is only the removed `@pytest.mark.skip` lines.

## Acceptance Tests Enabled

- AT-046 `tests/acceptance/test_f45_local_start_date.py` (`enabled = true`)
- AT-047 `tests/acceptance/test_f46_non_ascii_keys.py` (`enabled = true`)
