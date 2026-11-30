# T018 Build: Approve and deny suggestions

Run: RUN-2026-11-30-T018-BUILD-REV2. Base: f93e6cf.

## Summary

REV2 re-run: commit dc328e4 (RUN-2026-11-30-T018-BUILD) already held the implementation but no build record. I inspected that commit against `plan.md` and found it complete, with no code changes needed.

Delivered by dc328e4:

- `placement_fits` in the domain, `DeniedUrlRepository.count`, and `LibraryService.add`.
- `SuggestionService.approve` and `deny`, with an injected `Clock`. Discovery pre-claims slots that already have a pending suggestion.
- Routes `POST /suggestions/{id}/approve`, `POST /suggestions/{id}/deny` and `POST /plans/{plan_id}/suggestions/find`.
- Approve, deny and Find more forms in `plan_grid.html`, and a `suggestion-status` line.
- Denied URLs settings: `DeniedUrlsService`, `POST /settings/denied-urls/clear`, and the `denied_urls.html` partial.
- New messages in `messages.py`.
- The existing "no buttons" test was updated as the plan required.

Per D1, `test_f09_imported_recipe_has_its_fetched_source_url` keeps its skip marker (it needs T019). AT-013 is flagged enabled anyway (see below).

No schema change, no new dependency, no CI change.

## Files Changed

All in dc328e4 (this pass changes only this record):

- `src/mealie_manager/domain/suggestions.py`, `messages.py`
- `src/mealie_manager/services/suggestion.py`, `library.py`, `denied_urls.py` (new), `planning.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/web/deps.py`, `web/routes/pages.py`, `web/routes/settings.py`
- `src/mealie_manager/web/templates/pages/settings.html`, `partials/plan_grid.html`, `partials/denied_urls.html` (new)
- Tests: `tests/unit/test_suggestions.py`, `tests/integration/test_suggestion_service.py`, `test_suggestion_routes.py` (new), `test_denied_urls_routes.py` (new), `test_library_service.py`, `test_plan_discovery_routes.py`; `tests/acceptance/test_f07_import_approval.py` and `test_f09_never_invent_web.py` (marker deletions only)
- `factory/backlog/acceptance.toml`, `factory/decisions.md`

## Validation Evidence

Run in this pass, from the project root:

- `factory/validate all`: PASS (3/3).
  - lint: PASS, ruff check clean, 159 files formatted.
  - typecheck: PASS, mypy strict, no issues in 154 source files.
  - test: PASS, 1018 passed, 23 skipped, 3 deselected. The contract tests skip because `MEALIE_TEST_URL` is not set.
- `uv run --locked pytest tests/acceptance/test_f07_import_approval.py tests/acceptance/test_f09_never_invent_web.py`: 6 passed, 1 skipped. The skip is the T019-bound F09 test.

## Acceptance Tests Enabled

- AT-011 (`tests/acceptance/test_f07_import_approval.py`): all four tests have their skip markers removed, they pass, and `enabled = true` in `factory/backlog/acceptance.toml`.
- AT-013 (partial, per D1): `test_f09_reply_text_without_a_url_adds_nothing` and `test_f09_failed_preview_drops_the_url` have their markers removed and pass. The third test stays skipped until T019.

Per the orchestrator's decision (recorded in `factory/decisions.md`), AT-013 is now flagged `enabled = true` in `acceptance.toml`, while `test_f09_imported_recipe_has_its_fetched_source_url` stays pending (skip marker untouched) until T019 removes its marker.

Assumptions and follow-ups: T019 must delete the remaining F09 marker and enable AT-013.
