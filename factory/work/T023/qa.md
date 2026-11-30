# T023 QA: Mealie settings and library hardening

Run: RUN-2026-11-30-T023-QA. Base: `483204f`. Reviewed: `b0fbc49`.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test all PASS (762 passed, 41 skipped; contract tests skip without `MEALIE_TEST_URL`). No blocking issue. Several non-blocking issues are listed below.

## Acceptance Criteria Review

1. Bad URL (`http://[abc`, `http://host:notaport`): met. `_check` builds the client inside the `try` and maps `httpx.InvalidURL` and `httpx.RequestError` to `MealieUnreachableError(base_url).user_message`. `save()` returns early, so nothing is stored. Service and route tests were added.
2. 3xx not followed: met. `_check_status` raises `MealieRedirectError` for 300-399, and `_get_json`, `_post` and `delete_mealplan_entry` use it. The text matches the plan. `test_redirect_is_not_followed` (301 and 307) asserts one request and no `Location` in the message. Auth, unreachable, version and API-error texts are unchanged, and 403 still shows "(401)".
3. Key resolved once and one text per error: met. `_check` returns `_Checked(result, key)`, `save()` uses `checked.key`, and each exception builds its text once. `user_message` returns `str(self)`, and a test asserts that for each subclass.
4. One malformed list entry: met. `list_recipes` skips and counts it in `RecipePage.skipped`. The library service caches the other two, logs a warning and sets `problems`.
5. Detail-fetch failure: met. Only `MealieApiError` is caught in `_fetch_detail`, and auth and unreachable errors propagate. A failed item is not upserted, so its cached row stays, and `delete_missing` uses the full summary id set.
6. `problems` reset: met. `refresh()` sets `self.problems = ()` first.
7. Messages module and import direction: partly met. `src/mealie_manager/messages.py` exists, and the `ast`-based `test_import_direction.py` passes. The plan said `web/messages.py` is deleted, but it remains as a one-line docstring stub because the sandbox denied deletion. Nothing imports it. See Issue 3.
8. ASCII-only integers: met. `parse_ascii_int` accepts only `isascii()` and `isdigit()` after a strip. It is used by `_bounded_int`, `_parse_seed` and `pages._in_range`. The parametrised tests cover `+5`, `-5`, `5 5`, `٣`, `５` and `1_000`, and `7` and ` 7 ` are accepted.
9. `NO_RECIPE_SLOT` placement and `PlanService` client required: met. A signature test covers the `TypeError`.
10. Existing acceptance tests unchanged, validate passes: met. The diff touches no `tests/acceptance/` file and removes no skip marker.

CI: `.github/` is not in the diff stat.
Earlier contract: `test_mealie_client.py` removed four malformed-item rows from `test_list_recipes_malformed_body_is_api_error`. The plan names this change, and the rows are replaced by `test_list_recipes_skips_a_malformed_entry_and_counts_it`. This is a superseded test, not a weakened active one.

## Correctness Pass Findings

1. `library.py:108`, a malformed entry's cached row is deleted: confirmed as a real behaviour, but non-blocking Medium. A list entry the client drops has no id in `summaries`, so `delete_missing` purges any cached row for that recipe. This is an edge case outside normal use. No acceptance criterion covers it. The plan decision "a skipped recipe keeps its stale cached row" names only the detail-fetch failure. Recorded as a spec question in `factory/decisions.md`.
2. `library.py:74`, `problems` is never read by the UI: not a defect. The plan decision and Criterion 4 say `problems` plus a warning log only. Build noted that rendering is for a later task. Rejected as a defect and recorded as a spec question.
3. `library.py:92`, a 200 malformed body reads "returned an error (200)": confirmed, Low. `_fetch_detail` correctly catches `MealieApiError`, which includes a malformed 200 body, and only the problem text is slightly misleading. It appears in logs and `problems` only.
4. Empty `web/messages.py`: confirmed, Low. Build could not delete it. The orchestrator should run `git rm src/mealie_manager/web/messages.py`.
5. `settings.py:163`, the unreachable message echoes the raw URL with any userinfo: confirmed in principle, Low. The same text, `Could not reach Mealie at <url>`, existed before this task and is the PRD wording. The only reader is the authenticated admin, who typed the URL.
6. `mealie.py:40`, `user_message` is `str(self)` for all subclasses: confirmed as a design trade-off, Low. It is the planned decision (one definition per message). The current subclasses carry only safe text. A future subclass with sensitive args would leak, so a note belongs in the follow-up.

## Issues

1. Medium, non-blocking: a malformed list entry that was previously cached vanishes from the cache (finding 1). It is an edge case outside normal use. A fix could keep cached rows whose id is readable even when the entry is otherwise malformed.
2. Low, non-blocking: skipped-recipe notices are not shown to the user (finding 2). The plan did not require it. A later task should render `LibraryService.problems`.
3. Low, non-blocking: `src/mealie_manager/web/messages.py` was not deleted as planned (finding 4). It is a harmless unimported stub. It must be deleted outside the Build sandbox.
4. Low, non-blocking: the problem text for a malformed 200 detail body reads "returned an error (200)" (finding 3). Only logs and `problems` show it.
5. Low, non-blocking: the unreachable message echoes the submitted URL including any userinfo (finding 5). It is the same behaviour as before this task.
6. Low, non-blocking: `MealieError.user_message` returns `str(self)` for every subclass (finding 6). Subclasses must keep safe text in their args.

Follow-ups, one candidate task: "Library refresh polish". It would (a) keep cached rows for list entries with a readable id but a bad slug or name, (b) render `LibraryService.problems` on the plan page, (c) word the malformed-200 detail problem differently, and (d) strip userinfo from the echoed URL. The stub deletion is a one-line human action and does not need a task.

## Test Coverage Review

- Criterion 1: `test_settings_service.py` is parametrised over both bad URLs for `test()` and `save()`. It also covers the `DecodingError` mapping, and a route test checks `mealie-status`.
- Criterion 2: `test_redirect_is_not_followed` and `test_redirect_on_delete_is_redirect_error` would fail without `_check_status`. A settings-service test checks the shown text.
- Criterion 3: a spy test counts `_resolve_key` calls during `save()`, and `test_user_message_is_the_exception_text` covers every subclass.
- Criteria 4-6: `test_library_service.py` covers the malformed entry, the failed detail with and without a prior cached row, auth and unreachable propagation, and `problems` reset. `caplog` is used for the warning. `FakeMealie` gained `add_malformed_list_entry`, `fail_detail_on` and `allow_detail_on`.
- Criterion 7: `test_import_direction.py` walks `services/` and `domain/` and asserts files were found. I did not separately re-read its self-check for a synthetic violation beyond the passing run.
- Criterion 8: `test_forms.py` covers the rejected and accepted inputs and the seed. `test_plan_routes.py` adds a `GET /` fallback test.
- Criterion 9: `test_plan_service_signature.py`.
- Gap: there is no test that a malformed list entry's cached row survives (Issue 1), which matches the behaviour as built.
- Checks not run: contract tests need `MEALIE_TEST_URL`. No new Mealie endpoint was added, so no criterion depends on them.
