# T047 QA Review — Web suggestion target

Run: RUN-2026-12-02-T047-QA
Base: `46674ae7b0544ee5defebbce5751a2ff4a01f11f`, head: `dd1ec77`

## Verdict

Pass With Minor Issues

No blocking issues. `factory/validate all` passed when re-run in this round (3/3; 1550 passed,
31 skipped, 9 deselected; contract tests skip without `MEALIE_TEST_URL`). The code matches the
plan, ADR-016 and the ADR-015 transaction rule. Two correctness-pass findings are confirmed as
concurrency defects. They need two requests on the same plan at once, so they are non-blocking. The
screenshot comparison could not be run: `factory/validate screens` is not configured. The visual
part of the mockup criterion is therefore not counted as passed.

## Acceptance Criteria Review

Task criteria:

| Criterion | Result | Evidence |
|---|---|---|
| AT-035 is enabled and passes; AT-010, AT-012, AT-013 still pass unchanged | Met | The diff of `tests/acceptance/test_f34_suggestion_target.py` removes only the four skip markers and the unused `import pytest`. `acceptance.toml` AT-035 has `enabled = true`. No other acceptance file is in `git diff base..HEAD`. The full suite passes. |
| Integration tests cover Find more (one request, no shortfall), a follow-up search error (rows kept, error only), and auto-imports counting | Met | `test_find_more_searches_once_and_reports_no_shortfall` (routes), `test_a_failing_follow_up_keeps_rows_and_shows_only_the_error` and `test_auto_imports_count_towards_the_number_found` (service). |
| Screen matches its mockup at desktop and phone width | Visual check not run; static evidence only | `factory/validate screens` exits with "not configured in factory.toml". See the notes below. |
| `factory/validate all` passes | Met | Re-run: lint, typecheck and test all PASS. |

Plan criteria:

| # | Result | Evidence |
|---|---|---|
| 1 Target = setting + empties; 0 makes no request or status | Met | `suggestion.py:154-157`. `target` is computed before `_search` mutates `run.states`. AT-035 `zero_makes_no_request` and `empty_slots_add_to_the_target` cover it. |
| 2 At most 3 calls; follow-ups ask for `target - stored`; stop at target | Met | `_search` (173-183). `test_follow_ups_ask_for_the_shortfall_and_stop_at_the_target` gives counts `[3, 2]`. AT-035 `three_searches_at_most` covers the cap. |
| 3 `exclude_urls` holds every URL seen, including dropped ones; no re-scrape | Met | `_consider` adds the URL to `run.seen` before `_acceptable` (319-324), and `_ask` passes `sorted(run.seen)`. `test_later_searches_exclude_every_url_seen_and_never_scrape_one_twice` covers a stored, denied-site, failed-scrape and failed-import URL. A trailing-slash repeat is scraped only once. |
| 4 Empty reply counts | Met | The same test asserts 3 calls. AT-035 uses `[]` as the third reply. |
| 5 Every survivor stored past the target | Met | `test_every_survivor_is_stored_even_past_the_target` (target 1, 3 stored, 1 call). |
| 6 Auto-imports count | Met | `run.stored += 1` runs after a successful auto-import (370). Covered by the test above. |
| 7 Shortfall text, after notes, joined `. ` | Met | `discover` 168-171. `test_auto_import_notes_come_before_the_shortfall`. Wording matches PRD: `DISCOVERY_SHORTFALL = "Found {found} of {target} web recipes"`. |
| 8 `LlmError` or run-stopping Mealie error ends the loop with only its message | Met | 163-167. `test_a_failing_follow_up_...` (2 calls, row kept, note suppressed). `test_a_mealie_error_ends_the_searches_with_only_its_message` (1 call). |
| 9 Find more: one call, no shortfall, "No new recipes found" kept | Met | `find_suggestions` is unchanged and calls `discover(plan_id)` with the default of 1. There is a new route test, and the existing "nothing new" test passes. |
| 10 One warning: provider, model, `step=web_search`, class name; no key, message, traceback | Met | `_log_search_failure` passes no `exc` or `exc_info`. The test checks `anthropic`, `m1`, `web_search` and `LlmUnavailableError`. It also checks there is no `sk-test`, no message text, and `exc_info is None`. `active_model()` reads `chosen_model` only. |
| 11 No write transaction open across finder, classifier, test-scrape, create-from-URL | Met | A commit follows `add` (356) and the failed-import `delete` (365). `_import_and_apply` already committed before `_apply`. `test_no_write_transaction_is_open_during_network_calls` takes `BEGIN IMMEDIATE` with `timeout=0` from a second connection at every network step, including an import that fails followed by another. |
| 12 Status renders in `discovery-status` at desktop and phone | Partly verified (static) | See below. |

Mockup criterion, what was checked without screenshots:

- `factory/design/screens/web-suggestions.png` was read. It shows a single notice line above the
  suggestion cards.
- `partials/plan_grid.html:79` renders `<p role="status" data-testid="discovery-status">` directly
  above `#suggestions`, and it also renders when there are no cards. That position matches the
  mockup. The `[role="status"]` rule in `app.css:271` uses token padding, radius and colours. As a
  block element, it wraps the longer text at phone width without any extra rule.
- No template or CSS changed in this task. The only visible change is new text in an existing
  element.
- Not checked: the rendered page at about 1280px and 390px. QA has no permitted way to render it.
  This matches the earlier T034 and T048 findings. Other differences from the mockup (it is a
  separate page with a green allow-list notice) predate this task and are recorded as such in the
  plan's decisions.

Design and standards: the change matches the plan's file table. `discover` stays short through
`_search` and `_log_search_failure`. No route, schema, migration, dependency or `.github/` change.
Imports still point downward. The finder protocol default keeps existing callers and fakes
compatible. With no excluded URLs, the prompt is byte-for-byte unchanged
(`test_no_seen_section_without_urls`).

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | `suggestion.py:356`: per-suggestion commits let another request write between steps while `_Run` holds `slot_ids` and `seen` from the start. | **Confirmed defect, Medium, non-blocking.** `PlanService.regenerate` (`planning.py:230-231`) deletes the plan's suggestions and replaces its slots. `PRAGMA foreign_keys=ON` (`db/session.py:24`) means a later insert with a stale `target_slot_id` raises `IntegrityError` (a 500). If SQLite reuses the rowid, the insert instead points at the wrong slot. `suggestions` has no unique constraint, so two concurrent discoveries can store the same URL twice. It needs two simultaneous requests on one plan, which is outside normal use. Before this task the same race failed differently: the open write lock gave "database is locked" after the busy timeout. The commit itself is required by ADR-015. Issue 1. |
| 2 | `suggestion.py:356`: an allow-listed row is committed as `pending` before `_import_and_apply` calls Mealie. | **Confirmed defect, Medium, non-blocking.** The pending row is visible to other connections during `create_from_url` (up to 30 s). From a second tab, Approve imports it twice. Deny records the URL as denied, then `set_status(..., "auto_imported")` overwrites it and the recipe is imported anyway. It needs a second tab during a running request. The plan's commit point follows ADR-015 but did not consider this window. Issue 2. |
| 3 | `suggestion.py:404-409` (reported as 337): a 30 s scrape read timeout becomes `MealieUnreachableError`, which `_scrape` does not catch, so the search ends with an "unreachable" message. | **Confirmed, pre-existing, Low, non-blocking.** `httpx.ReadTimeout` is a `TransportError`, and `_post` maps it at `mealie.py:417-418`. This task did not change `_scrape` or `_post`. The loop stops exactly as the single search did before, and ADR-016 says a run-stopping Mealie error ends the loop. The message is misleading for one slow page. Issue 3. |
| 4 | `suggestion.py:214-218, 363-364` (reported as 369): `create_from_url` succeeds, `get_recipe` fails, so the row is deleted although the recipe exists in Mealie. | **Confirmed, pre-existing, Low, non-blocking.** This is unchanged by this task. The URL now stays in `run.seen` for the rest of this discovery, so it is not retried within the run. A later Find more can still import it again. Issue 4. |
| 5 | `clients/llm/base.py:104`: a plan with no cooked recipes sends a prompt with an empty ingredient list, now up to three times. | **Confirmed, pre-existing, Low, non-blocking.** `discover` has no guard on empty `run.plan_keys`. An all-empty plan still has a positive target (one per empty slot), so this is a real use, not a malformed call. The cost of up to 3 searches is ADR-016's accepted consequence. Issue 5. |

No finding contradicts an acceptance criterion or a recorded decision, so there is no spec question
and nothing was added to `factory/decisions.md`.

## Issues

Blocking: none.

Non-blocking:

1. **Medium**: concurrent Regenerate, or a second discovery on the same plan, can race a running
   discovery now that each suggestion is committed (`services/suggestion.py:344-356`). The result
   is an FK `IntegrityError` or a wrong slot target, or a duplicate URL row. It doesn't block
   because it needs two simultaneous requests on one plan. It also failed before this task, with
   "database is locked". Possible fix: re-check that the target slot exists before insert, or
   serialise discovery per plan. T050's run model is the natural place for the second option.
2. **Medium**: an allow-listed suggestion is visible as `pending` with Approve and Deny while its
   auto-import is running (`services/suggestion.py:356-362`). A concurrent Approve imports twice,
   and a concurrent Deny is overwritten by `auto_imported`. It doesn't block because it needs a
   second tab during the request. Possible fix: import before inserting the row, or insert it with a
   non-reviewable status, and have `set_status` in `_import_and_apply` only update a row that is
   still `pending`.
3. **Low, pre-existing**: a scrape read timeout on one page ends the whole search with the Mealie
   unreachable message (`services/suggestion.py:404-409`). It doesn't block because the behaviour is
   unchanged by this task and ADR-016 says run-stopping errors end the loop.
4. **Low, pre-existing**: if `get_recipe` fails after `create_from_url` succeeded, the row is
   deleted although the recipe exists in Mealie (`services/suggestion.py:214-218, 363-364`). It
   doesn't block because it is unchanged by this task and is a Mealie edge failure.
5. **Low, pre-existing**: a plan with no cooked recipes sends an empty ingredient list, now up to
   three times (`clients/llm/base.py:104`, `services/suggestion.py:154-162`). It doesn't block
   because the search still returns usable pages for empty slots, and repeat searches are ADR-016's
   accepted cost.

Not run, and the criteria that depend on it:

- `factory/validate screens` is not configured. Task criterion 3 and plan criterion 12 (visual
  match at desktop and phone width) are not counted as passed. Only static evidence is above.
- Live smoke tests were not run. Whether real models honour the excluded-page list is unproven.
  The app filters repeats itself, so plan criterion 3 holds regardless.

Notes for Ship (not code issues): `factory/decisions.md` (the T047 plan entries) and
`factory/work/T047/` are not in Build's commit `dd1ec77`. Commit them with the task records.

## Test Coverage Review

| Criterion | Test that would fail without the change |
|---|---|
| AT-035 (target, follow-ups, cap, zero, empties) | The four tests in `test_f34_suggestion_target.py`. They need `replies`, `excluded_urls` and the loop, none of which existed at base. |
| 2, 4, 5 counts and stopping | `test_follow_ups_ask_for_the_shortfall_and_stop_at_the_target`, `test_every_survivor_is_stored_even_past_the_target` |
| 3 excluded URLs and no re-scrape | `test_later_searches_exclude_every_url_seen_and_never_scrape_one_twice`, `test_a_single_search_sends_the_stored_urls_and_reports_no_shortfall` |
| 6, 7 auto-imports and note order | `test_auto_imports_count_towards_the_number_found`, `test_auto_import_notes_come_before_the_shortfall` |
| 8 errors end the loop | `test_a_failing_follow_up_keeps_rows_and_shows_only_the_error`, `test_a_mealie_error_ends_the_searches_with_only_its_message` |
| 9 Find more | `test_find_more_searches_once_and_reports_no_shortfall` and the existing `test_find_more_with_nothing_new_says_so` |
| 10 logging | Covered in the failing-follow-up test with `caplog` |
| 11 transactions | `test_no_write_transaction_is_open_during_network_calls`. Without the commit at line 356, `BEGIN IMMEDIATE` at the next scrape or create fails. |
| Finder contract | `test_llm_prompt.py` (listing, collapse, no section when empty), one request-body test per adapter, `test_fake_llm.py` |
| Regenerate | `test_regenerate_clears_and_reruns_discovery`: its expectation changed from 2 calls to 6 and it now asserts the shortfall, as the plan specified. No assertion was weakened. |
| Mockup match | No automated test, and the visual check was not run. |

No test covers the concurrency windows in issues 1 and 2. A follow-up should add them, holding a
fake with a `threading.Event` as the testing standard describes.

## Follow-ups

Candidate follow-up task: **Discovery is safe under concurrent requests** (issues 1 and 2, with
3-5 as optional riders).

- Do not expose an allow-listed suggestion as reviewable while it is being imported. Make
  `_import_and_apply`'s status write conditional on the row still being `pending`.
- Make a discovery that finds its plan regenerated mid-run stop cleanly instead of raising
  `IntegrityError`. Alternatively, serialise discovery per plan, which fits T050's run model.
- Optional: treat a single-page scrape timeout as a dropped URL rather than a run-stopping outage.
  Keep the Mealie record when only `get_recipe` fails. Skip or adapt the search when the plan has no
  ingredients.
- Tests: `threading.Event`-held fakes for Approve or Deny during auto-import, and for Regenerate
  during discovery.
