# T019 QA Review: Allow-listed auto-import

Run: RUN-2026-12-01-T019-QA. Base commit 0cb76db. Branch `task/T019-allow-listed-auto-import`.

## Verdict

Pass With Minor Issues

`factory/validate all` was reproduced in this run and passed: lint (159 files), typecheck (154 source files), test (1033 passed, 17 skipped, 3 deselected; the skips are the contract tests with no `MEALIE_TEST_URL`). The script reported 36.8 s of test time. In this session the command took much longer to return than that figure; I did not diagnose why, and it did finish with exit 0. No blocking issue was found. The issues below are non-blocking.

## Acceptance Criteria Review

1. **Allow-listed URL imported before save, no `pending` row.** Met. `_consider` calls `_import_and_apply(row, "auto_imported")` when `rule_for(host)` is ALLOW. Evidence: `test_f08_allowed_domain_is_imported_without_review` (acceptance, enabled) and `test_allow_listed_subdomain_is_imported_and_placed` (the row has `mealie_recipe_id` and the recipe is in `fake_mealie.recipes`).
2. **`data-status="auto_imported"`, "Auto-imported" label, no Approve or Deny forms.** Met. `plan_grid.html` has the three-way label with `data-testid="suggestion-state"`. Evidence: `test_auto_imported_suggestion_shows_a_label_and_no_forms`. The test body is only a call to the `_propose_auto` helper, which holds the asserts, so it is oddly structured but works.
3. **Placed when allowed; otherwise stays imported, `auto_imported`, slot untouched, approve's text shown.** Met. `_apply` is shared with approve. Evidence: the placed test and `test_allow_listed_import_refused_by_variety_stays_imported_unplaced` (status `auto_imported`, slot `empty`, `result.status` contains "no-repeat rule"). The slot-changed and no-target cases on the auto path have no test of their own; they run through the same `_apply` code that the approve tests cover.
4. **`MealieError` on import drops the URL, logs, continues.** Met. The row is deleted, `logger.warning` carries the URL and the user-facing text (no secrets), and later URLs are processed. Evidence: `test_allow_listed_import_failure_drops_the_url_and_continues` asserts only the second row remains, the URL is in the log, no key in the log, and `status is None`. The test fails the detail fetch with `fail_detail_on`. A failure of `create_from_url` itself and an untouched slot are not asserted (Low, see Issues).
5. **Unlisted stays `pending`; denied never fetched or imported.** Met. Evidence: `test_unlisted_domain_is_pending_and_nothing_is_written` and `test_denied_domain_is_never_imported_even_if_a_parent_is_allowed` (no scrape and no create request). The deny check precedes the fetch in existing code.
6. **One shared import-and-apply path with one set of tests.** Mostly met. Approve and auto-import both go through `_import_and_apply`. The parametrised test `test_approve_and_auto_import_share_the_placement_texts` is weak: for `auto=True` the expected message is built by the test and compared with itself, so only the final slot assertion tests anything. Non-blocking.
7. **AT-012 (five tests) and the F09 test pass with only the markers deleted.** Met. The diff of `tests/acceptance/` shows only marker lines and the then-unused `import pytest` removed, with the assertions unchanged. `acceptance.toml` AT-012 is `enabled = true`. No earlier acceptance assertion was weakened.
8. **README note.** Met. The "Allow-listed sites" section says the recipes are imported before the plan is saved and are not rolled back.
9. **`factory/validate all` passes.** Met, reproduced by QA (see Verdict).

No `.github/` change in this task. No migration, route or dependency change.

## Correctness Pass Findings

1. **Failed allow-listed import dropped without telling the user (`suggestion.py:316`).** Behaviour confirmed: the row is deleted, a warning is logged and `run.notes` gets nothing. This is the behaviour the plan requires (criterion 4, decision D1 in `factory/decisions.md`: drop, log and continue). Spec question, non-blocking. I recorded the resolution in `factory/decisions.md`. A user-visible note would be a new decision.
2. **Auth failure or outage swallowed during auto-import (`suggestion.py:316`).** The plan states this on purpose (Approach step 3 and D2: any `MealieError` drops only that URL). The scenario is also mostly unreachable. `_consider` calls `test_scrape` on the URL first, and an expired token fails there with the run-stopping path before any import. Only a credential change between the scrape and the import of one URL reaches the drop path, and the next URL's scrape then stops the run. Spec question and Low, non-blocking.
3. **`self._process(run, urls) or ". ".join(run.notes) or None` discards notes when `_process` returns an abort message (`suggestion.py:150`).** Confirmed by reading the code. It matches the plan (D4: notes join into the status only when the existing status is None). The loss is limited to a run that also aborted. Low, non-blocking; one line in the follow-up.
4. **Approving an `auto_imported` row says "Already imported" (`suggestion.py:162`).** Rejected as a defect. `SUGGESTION_ALREADY_APPROVED` is the text "Already imported", which is accurate for an auto-imported row, and deny uses "Already imported, so it can't be denied". The guard is a small unplanned addition that stops a repeat import or a deny after import, and a test covers it.
5. **Notes joined with ". " can produce ".." (`suggestion.py:332`).** Not reproducible with current messages. `SUGGESTION_IMPORTED_REPEAT` and `SUGGESTION_IMPORTED_UNPLACED` have no trailing period. Only `SUGGESTION_IMPORTED_NOT_PLACED` ends in `{error}`, which could carry one. Low, non-blocking; if it matters, join with a separator that tolerates a trailing period.
6. **Silent return when `get()` returns None after `add` (`suggestion.py:312`).** Unreachable in the same session: `add` returns the id and `get` reads the same session. Rejected as a defect. The branch could be removed in the follow-up.
7. **Per-auto-import commit mid-discovery (`suggestion.py:317`).** Confirmed, and by design. `_import_and_apply` commits after `set_status`, as approve does, so an import record is not lost if the later swap fails (plan Risks). A later unexpected non-`MealieError` exception keeps earlier committed rows. T018 approve and T017's stored rows already accept the same. Non-blocking.

## Issues

No blocking issues.

Non-blocking:

- **Low.** The shared-path test is tautological for the auto branch (`test_approve_and_auto_import_share_the_placement_texts`). The build record admits the repeat, slot-changed and failed cases are not run as one parametrised set, as the plan's Test Plan said. It does not block because the shared code is exercised by the approve and auto tests individually.
- **Low.** The import failure test does not assert the slot is untouched, and covers only the `get_recipe` failure, not `create_from_url`. Both go through the same `try`, so it does not block.
- **Low.** `_import_and_apply` returns `tuple[ReviewResult, bool]`, where the plan's Service API described a `ReviewResult`. `_apply` does return `_Applied` as planned. The build record does not mention the tuple. A small deviation from the plan's design with no effect on any criterion.
- **Low.** The user is not told about a dropped auto-import (finding 1), and a note for an unplaced auto-import is lost when discovery also returns an abort message (finding 3).
- **Low.** `test_auto_imported_suggestion_shows_a_label_and_no_forms` has its asserts in a helper defined below it, which reads like a missing body.

### Follow-ups

Candidate follow-up task (one): "Tidy auto-import reporting". Add a `run.notes` entry when an allow-listed import is dropped (a product decision first, since the plan says drop and log); keep `run.notes` when `_process` returns an abort message; remove the unreachable `get() is None` branch; make the shared-path test compare a real approve result with a real auto-import result for the placed, repeat, slot-changed and failed cases; assert the slot stays untouched on a failed import and cover a `create_from_url` failure.

## Test Coverage Review

- Criteria 1 and 5 (allow, unlisted, deny): acceptance tests (AT-012, five tests) plus service tests. They would fail without the change, since the old behaviour left allow-listed URLs `pending` (the replaced T018 test asserted exactly that).
- Criterion 2: route test through HTTP for the label and the missing forms.
- Criterion 3: service tests for placed and variety-refused. Slot-changed and `none` placement on the auto path are covered only through shared `_apply` code and approve's tests.
- Criterion 4: service test for the drop, with log capture and the continue-with-next-URL check. Gaps are noted above.
- Criterion 6: weak, see Issues.
- Criterion 7: AT-012 and the F09 test are enabled with assertions unchanged; `acceptance.toml` updated.
- Repository `delete` has its own test. The T018 approve and deny tests are the regression guard for the refactor and still pass.
- Contract tests are skipped without `MEALIE_TEST_URL`. T019 adds no new `MealieClient` method, so no new contract test is required.
