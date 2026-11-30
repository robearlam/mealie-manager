# T023 Build: Mealie settings and library hardening

Run: RUN-2026-11-30-T023-BUILD. Commit: `b0fbc49`.

## Summary

All seven slices of the plan are implemented.

- Messages moved to `src/mealie_manager/messages.py`. `NO_RECIPE_SLOT` sits under the plan form group, and the unused `SAVE_STALE_LEFT` re-export is gone. A new `tests/unit/test_import_direction.py` parses `services/` and `domain/` with `ast` and fails on any `mealie_manager.web` import.
- `parse_ascii_int` in `web/forms.py` is shared by the plan form, the planning form, the seed parser and `GET /` (`pages._in_range`). It accepts only ASCII digits with surrounding whitespace.
- `PlanService.client` has no default.
- Client: one text per exception (`user_message` returns `str(self)`), new `MealieRedirectError` for any 3xx (never followed), shared `_check_status`. `list_recipes` skips malformed entries and reports the count in `RecipePage.skipped`.
- Settings service: the client is built inside the `try`, `httpx.InvalidURL` and `httpx.RequestError` map to the unreachable message, `_check` returns the result with the resolved key, and `save()` resolves the key once.
- Library: `LibraryService.problems` plus warning logs. A non-auth `MealieApiError` on one detail fetch skips that recipe and keeps its cached row. Auth and unreachable errors still fail the refresh.
- `MealieAuthError` keeps showing `(401)` for a 403 reply, since existing tests pin that. Its single text is now fixed at 401 and `status` keeps the real code.
- Plan format: `factory-verify headings build.md` passed. I did not need to change the plan.

Deviation: I could not delete `src/mealie_manager/web/messages.py`. The sandbox denied `git rm` and `rm`, and the editor tools cannot delete a file. It is now a one-line docstring stub that nothing imports. Please delete it (`git rm src/mealie_manager/web/messages.py`).

## Files Changed

- New: `src/mealie_manager/messages.py`, `tests/unit/test_import_direction.py`, `tests/unit/test_plan_service_signature.py`
- Emptied (delete pending): `src/mealie_manager/web/messages.py`
- Source: `clients/mealie.py`, `domain/models.py`, `services/library.py`, `services/settings.py`, `services/planning.py`, `web/forms.py`, `web/routes/pages.py`, `web/routes/settings.py`, `web/routes/auth.py`
- Test support: `tests/fakes/fake_mealie.py` (`add_malformed_list_entry`, `fail_detail_on`, `allow_detail_on`)
- Tests: `tests/unit/test_mealie_client.py`, `tests/unit/test_forms.py`, `tests/integration/test_library_service.py`, `tests/integration/test_settings_service.py`, `tests/integration/test_settings_routes.py`, `tests/integration/test_plan_routes.py`, `tests/integration/test_site_rules_routes.py` (import line only)
- `tests/integration/test_settings_routes.py` did not import the messages module, so only the site-rules test needed an import change.
- No CI, migration or dependency changes.

## Validation Evidence

- `factory/validate all`: PASS (3/3). The first run failed typecheck on a narrowing error in a new test. I fixed it and reran.
  - lint: PASS (ruff check and format, 133 files).
  - typecheck: PASS (mypy strict, 128 source files).
  - test: PASS, 762 passed, 41 skipped (contract tests need `MEALIE_TEST_URL`, and pending acceptance tests stay skipped).
- `factory-verify headings build.md`: the four required headings match this record.

## Acceptance Tests Enabled

None. The task's `Acceptance tests:` line is None, and no `@pytest.mark.skip` marker was removed or changed in `factory/backlog/acceptance.toml`.

## Assumptions and follow-ups

- Delete the stub `src/mealie_manager/web/messages.py`, as above.
- The redirect message appears only in `mealie-status`. The library problem strings contain no URL or key.
- `LibraryService.problems` is not shown in any page yet. T017 or a later task can render it.
- No `FakeMealie` handler for 3xx was added. The redirect tests use scripted transports, and there is no new endpoint, so no contract test was added.
