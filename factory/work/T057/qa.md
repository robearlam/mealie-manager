# T057 QA — Resumable imports

Task: T057
Run: RUN-2026-12-03-T057-QA
Date: 2026-12-03
Base: fd90efc21672c6f37aa161a73977a96ecbfe5fc0
Head: 00f61a8

## Verdict

**Pass With Minor Issues**

All 12 plan criteria and all 6 task criteria are met. QA ran `factory/validate all` and it passes
(3/3: lint, typecheck, and 1678 passed, 43 skipped for contract tests, 12 deselected for smoke). That
matches the build record. There are no blocking issues. The three correctness-pass findings are
pre-existing races or edge cases, or they follow ADR-018. They are recorded below as Low issues
or a spec question.

`factory/validate screens` could not run: it is `not configured in factory.toml [validate]`. Instead, QA
compared the mockup against the screenshots that the new browser test wrote during QA's own test run
(`test-results/suggestion-readback-{1280,390}.png`). See criterion 11.

## Acceptance Criteria Review

| # (plan) | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | AT-048 enabled and passes, acceptance.toml set, only markers removed | Met | The diff of `tests/acceptance/test_f47_import_readback.py` removes only three `@pytest.mark.skip` lines and the now-unused `import pytest`. No assertion changes. `acceptance.toml` AT-048 has `enabled = true`. All three tests pass in QA's run. |
| 2 | Revision `0010` (down `0009`), two nullable string columns, ORM matches | Met | `versions/0010_suggestion_import_slug.py` uses `batch_alter_table` add and drop. `Suggestion.imported_slug` and `readback_error` are `Mapped[str \| None]`. `test_no_autogenerate_diff` stays green. |
| 3 | One two-step path: import failure as today; slug committed first; read-back error stored; a stored slug only reads back; success sets status, recipe id and clears error | Met | `_import_and_apply` → `_ensure_imported` (`services/suggestion.py:301-313`: returns the stored slug, or `create_from_url` then `record_import` + commit) → `_read_back` (`:315-323`: `record_readback_error` + commit, `READBACK_FAILED`) → `finish_import` (sets status and recipe id, clears the error) → `_apply`. Approve and `_auto_import` both call it. The import-failure tests (`_assert_still_pending` now also checks slug and error are None) and the new service tests pass. |
| 4 | Message once, in the card, `role="status"`, `suggestion-readback`, not in `suggestion-status`, no "Could not import", both buttons, gone after success | Met | Template line in `plan_grid.html` sits between `card-figures` and `card-actions`. The text comes from `planning._readback_text` (pending row with an error). The routes pass `status_text` (None for `READBACK_FAILED`). Tested by `test_read_back_failure_shows_on_the_card_only` (full page and HX) and AT-048. |
| 5 | Repeated failure stores the latest error, no second import | Met | `test_repeated_failed_read_back_never_imports_again` (500 then 401, one create, the latest error kept, then it finishes). |
| 6 | Deny with a stored slug: exact message, nothing changes | Met | `deny` checks `imported_slug` after the status checks (`:359-360`) and returns before any write. Tested by `test_deny_after_a_failed_read_back_is_refused` (no denied URL, status pending, error kept, no Mealie request) and by AT-048 test 2. |
| 7 | Auto-import read-back failure kept pending, counts, claims its slot, no note, not auto_imported, no reload | Met | `_auto_import` (`:489-493`) does `stored += 1`, logs a warning, calls `run.extend(...)` and returns before `notes` and `reload`. The status stays `pending` because `finish_import` never runs. Tested by `test_allow_listed_read_back_failure_is_kept_pending_and_claims_its_slot` and AT-048 test 3. |
| 8 | Find more keeps it unchanged, no create, its slot not targeted | Met | `_start` puts every stored URL in `seen` and claims every pending target. Tested by `test_find_more_keeps_an_unread_import_claimed` and `test_find_more_keeps_the_read_back_message`. |
| 9 | Regenerate deletes it, no create, one copy in Mealie | Met | `PlanService.regenerate` → `delete_for_plan` (unchanged). Tested by `test_regenerate_drops_an_unread_import`. See correctness finding 2 for a later discovery of the same URL. |
| 10 | Migration test covers `0010` | Met | `test_0010_keeps_suggestions_and_adds_empty_columns`. `EXPECTED` and the version asserts are updated. |
| 11 | Card layout at 1280 and 390 px, message between figures and actions, no overflow, 44 px buttons, other cards as the mockup | Met | `test_read_back_card_fits_and_finishes` asserts no overflow, that the message is inside the card and above the buttons, and that the buttons are at least 44 px on the phone. QA read both screenshots beside `factory/design/screens/web-suggestions.png`. The card keeps site, title, url, placement, chips, figures, then the actions. The message is a neutral sunk `role="status"` block in token colours (not saffron and not danger), and the long URL wraps inside the card. The other card matches the mockup's card. In the 390 px full-page shot, the sticky Regenerate/Save bar shows over the first card. That is the existing sticky-bar capture artefact, not this task. |
| 12 | `factory/validate all` passes | Met | QA run: PASS 3/3. |

Task criteria: AT-048 (met), "a failed import behaves as today" (met, row 3), integration tests for the
repeated failure, a changed slot, Regenerate and Find more (met: `test_second_approve_after_a_changed_slot_reports_it`
and rows 5, 8, 9), migration (met), screen matches the mockup (met, row 11, through the browser screenshots
because the `screens` check is not configured), and validate all (met).

Checks QA could not run: `factory/validate screens` (not configured). Criterion 11 and the task's
mockup criterion rest on the browser test's screenshots instead. Contract tests skip without
`MEALIE_TEST_URL`. No new client method was added, so no criterion depends on them.

No `.github/` change. No earlier acceptance test was weakened. Only the T057 file changed, and only its markers.

## Correctness Pass Findings

1. **`services/suggestion.py:303`: overlapping Approves can import twice.** Confirmed, pre-existing,
   non-blocking (Low). The slug is written only after `create_from_url` returns. Two concurrent
   requests for one suggestion, from two tabs, can both see `imported_slug is None`. A Deny in that
   window is then overwritten by `finish_import`. The base had the same race with
   `set_status(approved)`, and T018 QA accepted the double-approve race. Within one tab,
   `hx-disabled-elt` disables the buttons. An auto-import cannot overlap an Approve in normal use,
   because the row is not shown until the run that imports it has finished. This task narrows the
   window: once the slug is committed, a second Approve no longer imports. It is not a regression.
2. **`services/planning.py:263`: an unread import can be imported again after Regenerate.**
   Spec question, non-blocking. The analysis holds. Regenerate deletes the row and slug. If Mealie
   still cannot return the recipe, `LibraryService.refresh` skips it, so its URL is in neither `seen`
   nor `library_urls`, and a later search that returns the same URL could import it again. This
   needs a detail read that keeps failing, which is outside normal use, because a transient failure is
   cured by the refresh that Regenerate performs. ADR-018 chose "Regenerate deletes suggestions as
   today, slug included. The recipe is then an ordinary library recipe". AGENTS.md's "never call
   `create_from_url` for that suggestion again" holds, because the suggestion no longer exists. The
   gap is the ADR's assumption that the library refresh will see the recipe. The resolution line for
   `factory/decisions.md` is passed to the orchestrator. QA could not append it safely without an
   edit tool (see issue 5).
3. **`services/suggestion.py:319`: a slug with no `readback_error` shows no message.** Confirmed,
   non-blocking (Low). The trigger is a process crash between the slug commit and the read, or a
   non-`MealieError` from `get_recipe`, such as `httpx.DecodingError`, which is not a
   `TransportError` and is not wrapped. The card then looks untouched, while Deny answers "Already
   imported, so it can't be denied". The state is still safe: Approve only reads back, and no second
   import happens. It is outside normal use, and ADR-018 ties the card message to `readback_error`.
4. **`suggestion-readback` in the design standard.** Rejected as an issue. It is listed under
   "Review fixes (increment 6, ADR-018)" in the design standard's `data-testid` vocabulary.

## Issues

| # | Severity | Blocking | Issue | Why it doesn't block |
|---|---|---|---|---|
| 1 | Low | No | Concurrent Approves (or Approve plus Deny) on one suggestion before the slug is stored can import twice, or flip a denial to approved (finding 1). | Pre-existing race accepted in T018 QA. It needs two tabs acting within the import call. This task narrows it. |
| 2 | Low | No | Spec question: after Regenerate, an imported recipe that Mealie keeps failing to return is not in the library cache, so a later search can import its URL again (finding 2). | Follows ADR-018's Regenerate decision. It needs a detail read that keeps failing. |
| 3 | Low | No | A stored slug without a `readback_error` (crash, or an unwrapped non-`MealieError`) shows no card message, but Deny refuses (finding 3). | Edge case outside normal use. No duplicate import is possible, and Approve finishes it. |
| 4 | Low | No | `factory/validate screens` is not configured in `factory.toml`, so the D-041 mockup comparison cannot run mechanically. | Factory configuration, not this task. The browser test's screenshots covered it. |
| 5 | Low | No | QA's spec-question resolution (finding 2) is not yet in `factory/decisions.md`. QA has no edit or append tool, and rewriting the 799-line file risked corrupting it. | A record-keeping gap, not a code defect. The orchestrator holds the exact line to append. |

### Follow-ups

Candidate follow-up task, "Harden resumable imports":
- Serialise Approve and Deny per suggestion, for example with a conditional
  `UPDATE ... WHERE imported_slug IS NULL AND status = 'pending'` claim before `create_from_url`, so
  overlapping requests import once and a Deny is not overwritten (issue 1).
- Show the card message whenever a pending row has a slug: a generic text when `readback_error` is
  NULL. Also wrap non-transport httpx errors in `MealieClient` (issue 3).
- Decide (ADR-018 amendment) whether Regenerate should keep the imported URLs of deleted unread imports
  in a "seen" or "known" set, so they are never imported again (issue 2).
- Configure `screens` in `factory.toml` (issue 4).

## Test Coverage Review

- Every criterion has a test that would fail without the change:
  - The migration columns and `0010` are covered by `test_migrations.py`.
  - `READBACK_FAILED`, the stored slug and no second import are covered by the service tests and
    AT-048 test 1. On the base they would get `failed` and a second create.
  - Deny refusal is covered by AT-048 test 2 and the service test. On the base, Deny succeeds.
  - Auto-import kept pending is covered by AT-048 test 3 and the service test. On the base, the
    row is deleted.
  - The card-only message is covered by the route test. On the base it shows in
    `suggestion-status` as "Could not import".
- The three existing tests that used `fail_detail_on` to mean "import failed" now use
  `fail_import_on`, and their assertions are unchanged. This is correct, because a read-back failure
  now keeps and counts the row. `test_failed_detail_read_after_import_leaves_the_suggestion_pending`
  was replaced with the opposite assertion, as ADR-018 requires.
- The new `FakeMealie.fail_import_on` is a test helper. It adds no client method, so no contract test
  is needed.
- Gap (non-blocking): `test_regenerate_drops_an_unread_import` uses `finder.urls = []`, so it does
  not exercise the same URL coming back after Regenerate (see issue 2). The current behaviour there
  is the ADR's, not a defect of this task.
- No test covers a stored slug with a NULL `readback_error` (issue 3).
