# T019 Build: Allow-listed auto-import

Run: RUN-2026-12-01-T019-BUILD. Base commit 0cb76db.

## Summary

- Extracted the import path from `approve` into `SuggestionService._import_and_apply(row, status)`. It calls `create_from_url` and `get_recipe`, caches the recipe, sets the status, commits and then calls `_apply`. Approve and auto-import both use it.
- `_apply` now returns a frozen `_Applied(placed, message)`, so callers can tell whether the recipe went into its slot.
- Discovery (`_consider`) stores the row `pending`. When the host's rule is ALLOW, it runs `_import_and_apply(row, "auto_imported")`.
  - On `MealieError` it deletes the row, logs a warning with the URL and reason (no secrets) and moves on to the next URL.
  - On success it counts the row in `run.stored`. It calls `run.extend` only if the recipe was placed.
  - The message for an unplaced auto-import goes into `DiscoveryResult.status`, but only when no other status is set.
- Added `SuggestionRepository.delete`.
- `approve` and `deny` treat `auto_imported` like `approved`: approve returns "Already imported" and deny returns the deny-after-import text. This was not in the plan. It stops a stale request from importing again or denying an imported recipe.
- `plan_grid.html` now shows "Auto-imported (site is on your allow list)" for `auto_imported`. It keeps `data-testid="suggestion-state"` and has no Approve or Deny forms.
- README: added an "Allow-listed sites" section saying these recipes are imported before the plan is saved and are not rolled back.
- No migration, dependency, route or CI change.

## Files Changed

- `src/mealie_manager/services/suggestion.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`
- `README.md`
- `tests/acceptance/test_f08_site_lists.py` (5 skip markers removed, unused `pytest` import removed)
- `tests/acceptance/test_f09_never_invent_web.py` (1 skip marker removed, unused `pytest` import removed)
- `tests/integration/test_suggestion_service.py`
- `tests/integration/test_suggestion_routes.py`
- `tests/integration/test_suggestion_repository.py`
- `factory/backlog/acceptance.toml` (AT-012 `enabled = true`)

## Validation Evidence

- `factory-verify headings build.md` lists the required headings: Summary, Files Changed, Validation Evidence, Acceptance Tests Enabled. This record uses them.
- `factory/validate all`: PASS (3/3).
  - lint: PASS (ruff check and format check, 159 files).
  - typecheck: PASS (mypy strict, 154 source files).
  - test: PASS, 1033 passed, 17 skipped, 3 deselected. The skips are the contract tests (`MEALIE_TEST_URL` not set).
- An earlier run failed lint on PT018 (a combined assert in a new test). I split the assert and reran; the result above is from that rerun.
- New and changed tests:
  - Service tests: unlisted URL stays pending; allow-listed subdomain is imported and placed; auto-import refused by the variety rule stays imported and unplaced; import failure drops the URL, logs a warning and continues; a denied domain is never fetched or imported even when a parent domain is allowed; approve and auto-import give the same placement text; approve and deny on an auto-imported row change nothing.
  - Repository test: `delete`.
  - Route test: the plan page shows `data-status="auto_imported"`, the "Auto-imported" label and no forms.
- The T018 test `test_allow_listed_domain_is_pending_and_nothing_is_written` asserted behaviour this task replaces. I replaced it with `test_unlisted_domain_is_pending_and_nothing_is_written`.

## Acceptance Tests Enabled

- AT-012: all five tests in `tests/acceptance/test_f08_site_lists.py`, skip markers deleted, assertions unchanged. `enabled = true` set in `factory/backlog/acceptance.toml`; the planner had left it `false`.
- AT-013: `test_f09_imported_recipe_has_its_fetched_source_url`, skip marker deleted. AT-013 was already `enabled = true`.
- `factory/decisions.md` already holds the planner's T019 decisions. They match what was built.

## Assumptions and follow-ups

- Plan check: the planner's heading verification could not run, but the plan's headings need no fixes.
- Plan deviation: `deny` and `approve` also guard `auto_imported` rows (see Summary).
- The parametrised shared-path test compares approve and auto-import on the placed case. The repeat, slot-changed and failed cases are covered by the existing approve tests and the new auto-import tests, not by one parametrised set.
- Run state for an extended slot still uses a fake id (`web:N`). This is as planned.
- The first `factory/validate all` after the fix took longer than the 600 s foreground limit, so it ran in the background. It finished with exit 0. Earlier runs took about 37 s.
