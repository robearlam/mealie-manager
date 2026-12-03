# Build Record — T057: Resumable imports

Task: T057
Run: RUN-2026-12-03-T057-BUILD
Date: 2026-12-03
Base commit: fd90efc
Commit: 00f61a8

## Summary

Implemented the plan's four slices in order.

1. **Schema**: Alembic revision `0010` (down revision `0009`, id exactly `"0010"` for T058) adds
   nullable `suggestions.imported_slug` and `suggestions.readback_error`; the ORM model matches
   (autogenerate diff stays empty).
2. **Service and repository**: `SuggestionRepository.record_import`, `record_readback_error` and
   `finish_import` (ORM-enabled `update()`, like `set_status`). `ReviewOutcome.READBACK_FAILED` and
   `ReviewResult.status_text` (None for a read-back failure). `_import_and_apply` is now
   `_ensure_imported` (stored slug, or `create_from_url` then store the slug and commit) ->
   `_read_back` (`get_recipe`; a `MealieError` stores its `user_message` and commits, row stays
   pending) -> `finish_import` + `_apply` as before. `deny` refuses a pending row with a stored slug
   ("Already imported, so it can't be denied"). `_auto_import` keeps a read-back failure: counts it
   in `stored`, `run.extend(...)` claims its slot, no note, no reload, warning log with URL and text.
   New message `SUGGESTION_READBACK_FAILED`. `FakeMealie.fail_import_on(url, status)`.
3. **View, route, template, CSS**: `SuggestionView.readback_text` (built from the message when the
   row is pending and has a `readback_error`); approve/deny routes pass `result.status_text`; card
   paragraph `card-readback` with `role="status"` and `data-testid="suggestion-readback"` between the
   figures line and the actions; `.card-readback { margin: 0; overflow-wrap: anywhere; }` (keeps the
   neutral token-based `[role="status"]` look).
4. **Browser**: `test_read_back_card_fits_and_finishes` at 1280 and 390 px with a long
   unreachable-URL error: no horizontal overflow, message within the card, buttons below it and at
   least 44 px high on the phone, then Approve finishes it with one import. Screenshots
   `test-results/suggestion-readback-{1280,390}.png` were read beside
   `factory/design/screens/web-suggestions.png`: the read-back card keeps the card layout, the long
   URL wraps inside the card, and the other card is unchanged.

Find more and Regenerate needed no code change; tests pin both.

Existing tests whose meaning changed (they used `fail_detail_on` to mean "the import failed") now use
`fail_import_on`, with unchanged assertions: `test_allow_listed_import_failure_drops_the_url_and_continues`,
`test_later_searches_exclude_every_url_seen_and_never_scrape_one_twice`,
`test_no_write_transaction_is_open_during_network_calls`. `_assert_still_pending` now also asserts
`imported_slug` and `readback_error` are None. `test_failed_detail_read_after_import_leaves_the_suggestion_pending`
was replaced by `test_failed_read_back_stores_the_slug_and_keeps_the_suggestion_pending` as planned.

New tests: migrations `test_0010_keeps_suggestions_and_adds_empty_columns`; service
`test_failed_read_back_stores_the_slug_and_keeps_the_suggestion_pending`,
`test_repeated_failed_read_back_never_imports_again`,
`test_second_approve_after_a_changed_slot_reports_it`,
`test_deny_after_a_failed_read_back_is_refused`,
`test_allow_listed_read_back_failure_is_kept_pending_and_claims_its_slot`,
`test_find_more_keeps_an_unread_import_claimed`; routes
`test_read_back_failure_shows_on_the_card_only` (full page and HX partial),
`test_find_more_keeps_the_read_back_message`, `test_regenerate_drops_an_unread_import`; browser
`test_read_back_card_fits_and_finishes`.

## Files Changed

- `src/mealie_manager/db/migrations/versions/0010_suggestion_import_slug.py` (new)
- `src/mealie_manager/db/models.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/messages.py`
- `src/mealie_manager/services/suggestion.py`
- `src/mealie_manager/services/planning.py`
- `src/mealie_manager/web/routes/pages.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`
- `src/mealie_manager/web/static/app.css`
- `tests/fakes/fake_mealie.py`
- `tests/integration/test_migrations.py`
- `tests/integration/test_suggestion_service.py`
- `tests/integration/test_suggestion_routes.py`
- `tests/browser/test_suggestions.py`
- `tests/acceptance/test_f47_import_readback.py` (skip markers and the then-unused `import pytest` removed only)
- `factory/backlog/acceptance.toml` (AT-048 `enabled = true`)

No CI workflow change. No new dependency.

## Validation Evidence

- `factory/validate all` (round 1): lint FAIL (ruff PT018 on a combined assert in the new browser
  test), typecheck PASS, test PASS (1678 passed, 43 skipped, 12 deselected).
- Fix: split the assert into two.
- `factory/validate all` (round 2): **PASS (3/3)** — lint PASS (235 files formatted), typecheck PASS
  (mypy strict, 230 source files), test PASS: 1678 passed, 43 skipped (contract tests, no
  `MEALIE_TEST_URL`), 12 deselected (smoke).

## Acceptance Tests Enabled

- **AT-048** — `tests/acceptance/test_f47_import_readback.py`: 
  `test_f47_failed_read_back_keeps_the_suggestion_and_approve_finishes_it`,
  `test_f47_an_imported_suggestion_cannot_be_denied`,
  `test_f47_allow_listed_import_is_kept_for_review`. All three pass; `enabled = true` in
  `factory/backlog/acceptance.toml`.

## Assumptions and Follow-ups

- The card message shows whenever a row is `pending` and has a `readback_error` (as the plan says);
  only `_read_back` ever sets that column, and only after the slug is stored.
- The plan-page library refresh and the run's `library_urls` are unchanged: a recipe whose read-back
  never succeeds stays a pending suggestion until Regenerate (ADR-018 consequence, out of scope).
- `factory/decisions.md` had an uncommitted change before this pass; it was left untouched and not
  committed.

## Standards Additions

- None new: `suggestion-readback` is already listed in the design standard (increment 6).
- CSS class `.card-readback` added in `app.css` (token variables only).
