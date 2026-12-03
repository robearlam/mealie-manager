# T060 QA — Parse imported ingredients

Task: T060. Run: RUN-2026-12-03-T060-QA-2. Base: a8600b3. Reviewed: bf6c37e (commits 52413e2,
d9cc885, bf6c37e). This is a full re-review. No verdict is carried over from the first round.

## Verdict

Pass With Minor Issues

No blocking issue.

- **Contract tests could not be run here** (`MEALIE_TEST_URL` is unset). They are not counted as
  passed.
- **CI evidence resolves the first round's main risk (M1).** In the failed PR run
  (`factory/work/T060/ci-failure.log`, Mealie v2.8.0, `MEALIE_TEST_REQUIRED=1`), every assertion
  before line 91 of `test_save_parsed_ingredients_rewrites_only_the_named_lines` passed. So real
  v2.8 accepted the two-key PATCH and saved the quantity, unit, food, note, `referenceId`, `title`,
  `originalText`, settings, name and servings as designed. All other contract tests passed in that
  run (1 failed, 1831 passed).
- **The fix for the failure is unconfirmed against real Mealie.** The only failure was
  `detail.date_updated` (`...002966Z`) against the list's (`...002966+00:00`). bf6c37e maps a
  trailing `Z` to `+00:00` in both mappings. Applied to the exact values in the log, the two strings
  become equal, and the contract assertion is unchanged. CI on the PR has to confirm it.

## Acceptance Criteria Review

I ran `factory/validate all` in this review: PASS (3/3).

- lint and format: clean, 245 files.
- mypy: clean on 240 files.
- pytest: 1816 passed, 37 skipped, 12 deselected. This matches the build record.
- All contract tests skipped (`MEALIE_TEST_URL is not set`).
- The task names no mockup, so there was no screen comparison.
- The diff touches nothing under `.github/`. There is no schema, route, template or dependency
  change.

| Criterion (plan) | Result | Evidence |
|---|---|---|
| 1. AT-054 enabled and passes | Met | The diff of `test_f53_parse_ingredients.py` removes only the five skip markers and `import pytest`. `acceptance.toml` AT-054 has `enabled = true`. All five tests pass. |
| 2. Lines with text and no food go to the NLP parser in one call, in order | Met (fake); real parser call passed in CI | `parse_imported` builds targets in `enumerate` order (`food_name is None and text.strip()`), and `_updates` makes one `parse_ingredients` call. Unit tests check the path, body and 30 s timeout. Contract `test_parse_ingredients_returns_one_result_per_line_and_creates_nothing` passed in CI. |
| 3. Saved line values | Met; confirmed on v2.8 by CI | `_rewritten_entry` handles the food and no-food cases. In CI, the contract asserts on the first line's `(2.0, "sifted")`, unit and food ids, and the second line's `(0, None, None)` and note all passed. |
| 4. Foods and units: id kept, name match ignoring case, created once | Met | `_Names.resolve` lists lazily, once per kind, and keys on `strip().casefold()`. Covered by integration tests (existing id with no list call, case-insensitive match, one create for two lines) and AT-054 #2 and #4. The contract round trip passed in CI. |
| 5. One PATCH with only `recipeIngredient` and `settings`; entries and other settings kept | Met; confirmed on v2.8 by CI | The payload has exactly the two keys, and `settings` is `{**settings, "disableAmount": False}`. In CI, the contract asserts on `referenceId`, `title`, `originalText`, settings, name and servings passed. FakeMealie rejects any other PATCH key. |
| 6. No line to parse: no call | Met | `test_nothing_to_parse_makes_no_request` checks the request count. |
| 7. Any `MealieError`: recipe unchanged, no retry, no second import, class-only log | Met | One `try/except MealieError` covers the parser, the lists, the creates and the save. The parametrised failure test covers each step plus 401 and unreachable. It checks the request counts, the unchanged recipe, the log text and that no `exc_info` is logged. |
| 8. Suffix on every post-import message; auto-import note even when placed; silent success | Met | `_import_and_apply` adds `SUGGESTION_NOT_PARSED`. `_auto_import` adds a note when `recipe_id is None or result.unparsed`, and reloads separately. Covered by AT-054 #3 and #5 and the service tests. |
| 9. Cache holds the post-update detail, and its `date_updated` equals the list's | Met (fake); real Mealie awaits CI | Fixed in bf6c37e with `_date_updated` in `_summary` and `get_recipe`. The fake now spells the list `+00:00` and the detail `Z`, as real v2.8 does. So `test_the_parsed_recipe_is_cached_as_mealie_lists_it` (no detail GET on refresh) fails without the client fix. A new unit test covers `Z`, `+00:00`, naive, empty and null in both mappings. The contract assertion is unchanged, but it has not run against the fix. |
| 10. No SQLite write transaction during the new calls | Met | `parse_imported` takes only the client and runs before `library.add`, after the slug commit. The lock test checks `parse`, `foods`, `food` and `save`. |
| 11. Each new client method has a FakeMealie handler and a contract test; cleanup of foods and units | Met | All handlers exist. `test_mealie_parsing.py` covers all seven methods. `conftest.py` deletes foods and units after recipes. All passed in CI except the date assertion. |
| 12. Other active tests pass unchanged; `validate all` passes | Met | Reproduced above. bf6c37e changes one expected value in two active unit tests. `test_fake_mealie.py` now expects the list's `+00:00` and adds an assertion on the detail's `Z`, which makes it stricter. `test_mealie_client.py` follows the fake's list spelling. Neither is weakened. The testing standard requires the fake to be corrected in the same change. No acceptance test other than AT-054's skip lines is touched. |

Design and standards:

- The layering is followed. The new service depends only on the client and domain types, and raw
  JSON stays in `clients/mealie.py`.
- Timeouts match the design standard: parser, create and PATCH use 30 s with one attempt, and the
  GET lists use the default with a retry.
- Mealie writes stay inside the allowed `ingredient_parsing` path.
- `_date_updated` is a narrow fix at the client boundary.
  - It only rewrites a trailing `Z`, and leaves other spellings as they are.
  - `LibraryService.refresh` already caches the list's spelling, so existing rows still match.
    Classification compares the cache row's value, so it is unaffected.
  - A row that `library.add` cached earlier with `Z` is read once more on the next refresh. That
    happened before this fix too, so it is not a regression.

## Correctness Pass Findings

1. **`services/suggestion.py:224`: the not-parsed note is lost when a later step of the run
   errors.** Mechanism confirmed. `discover` returns only `error` (line 216) when `_process` stops
   on a `MealieError` or the search raises `LlmError`, so `run.notes` is dropped. **This contradicts
   a recorded decision.** The plan's Decisions section and `factory/decisions.md` (T060 plan) say:
   "Run notes are still dropped when a later outage or auth error stops the run — changing run
   status handling is out of scope." It treats the note the same way as the existing "imported but
   not placed" note. Spec question, recorded below as non-blocking. Not a reason to send the work
   back.
2. **`clients/mealie.py:312`: a no-food line's user-typed quantity and unit are overwritten.**
   Confirmed in mechanism. `_rewritten_entry` sets `quantity=0` and `unit=None` when no food was
   parsed. For a parsed food, it replaces quantity and unit with the parse of the text alone.
   - This is ADR-021's rule (plan criterion 3).
   - It only happens when a user edits the line in Mealie between a failed read-back and the
     finishing Approve. Lines created from a URL have quantity 0 and no unit.
   - Non-blocking Low (L1): an edge case outside normal use, behaving as specified.
3. **`services/suggestion.py:298`: overlapping approvals of one suggestion.** Confirmed as an edge
   case.
   - The second request's save fails the changed-line guard after the first has patched. It then
     reports "weren't parsed" and caches its pre-patch detail.
   - The cache corrects itself: the stale detail's `date_updated` differs from the list's, so the
     next refresh reads the recipe again.
   - Both requests may create the same food if both list before either creates.
   - Overlapping approvals were already unguarded before this task, and no data in Mealie is lost.
   - Non-blocking Low (L2): concurrent double submission is outside normal use.
4. **`services/ingredient_parsing.py:80`: a PATCH that Mealie applied but that timed out is
   reported as a parse failure.** Confirmed, and as specified. ADR-021 step 5 treats any
   `MealieError` up to and including the save as a failure. The cache corrects itself on the next
   refresh, as in 3. Non-blocking Low (L3): a misleading message in a rare case.
5. **`services/ingredient_parsing.py:46`, `_Names.resolve`: names are matched without plurals,
   abbreviations or aliases.** Confirmed, and as specified. ADR-021 step 3 and plan criterion 4 say
   "matched by name, case ignored". The parser normally returns an id for a food or unit it knows,
   so this path covers only names it did not recognise. Non-blocking Low (L4). Widening the match
   would be an ADR-021 change.

## Issues

Blocking: none.

Non-blocking:

- **M1 (Medium): bf6c37e is unconfirmed against real Mealie.** It does not block because:
  - the fix maps the exact values in the CI log to equal strings;
  - the fake now reproduces both real spellings, so the service test would catch a regression;
  - PR CI reruns the unchanged contract assertion with `MEALIE_TEST_REQUIRED=1` before merge.

  The contract tests were not run here and are not counted as passed. Plan criterion 9 depends on
  this check as it behaves against real Mealie. (The first round's PATCH risk is resolved by the CI
  log, as set out under Verdict.)
- **L1 (Low):** a no-food line's user-entered quantity and unit are overwritten on the finishing
  Approve (finding 2). This is specified behaviour in an edge case.
- **L2 (Low):** overlapping approvals give a misleading suffix, a stale cache entry until the next
  refresh, and possibly a duplicate food (finding 3). This is concurrency outside normal use.
- **L3 (Low):** a PATCH that was applied but timed out is reported as unparsed (finding 4). This is
  specified, and the cache corrects itself.
- **L4 (Low):** name matching ignores plurals, abbreviations and aliases (finding 5). This is
  specified, and the parser usually returns ids.
- **L5 (Low):** the lock test does not exercise `list_units` or `create_unit`. The path is the same
  `_Names` code, and `parse_imported` has no session, so the gap is coverage only.

Spec questions (recorded here only; the orchestrator said not to write `factory/decisions.md`):

- **Finding 1** contradicts the recorded T060 plan decision that run notes are dropped when a later
  outage or auth error stops the run. Resolution: the decision stands for this task. Keeping the
  notes alongside the error would be a change to run status handling, so it belongs in a separate
  task.
- **Findings 2, 4 and 5** follow ADR-021 as written. Resolution: they stand. Revisit them only
  through an ADR amendment.

Follow-ups: one candidate task, "Harden imported-ingredient parsing". It covers:

- keeping run notes (including "weren't parsed") when a later step errors (finding 1);
- leaving a no-food line's existing non-zero quantity and unit alone (L1);
- matching units by abbreviation and plural, and foods by plural and aliases (L4);
- adding units to the lock test (L5).

## Test Coverage Review

- **Client (unit):**
  - request path, body and timeout for every new method;
  - reply mapping for null and blank names, non-string notes, nine bad parser shapes, bad list and
    create replies, and the no-retry rule for POST and PATCH;
  - PATCH body rules, including refusals for a changed line, a line that gained a food, a non-dict
    entry, an index out of range, and missing `settings`;
  - new in bf6c37e: `date_updated` read the same way from the detail and the list for `Z`,
    `+00:00`, naive, empty and null values. Each case fails without `_date_updated`.
- **Fake:** `test_fake_mealie.py` now asserts the list's `+00:00` and the detail's `Z`, matching
  real v2.8.
- **Orchestration (integration, real client on FakeMealie):** existing ids, case-insensitive
  matching, single list and create calls, a no-food line creating no unit, no targets means no
  request, failure at each step including 401 and unreachable with the log checked, and the
  second-read fallback.
- **Service:**
  - the suffix on an unplaced message, with one import;
  - the finishing Approve parsing;
  - auto-import notes, both when parsing fails and when it succeeds;
  - the extended lock test;
  - cache `date_updated` parity with no re-read on refresh. With the fake's two spellings, this
    now guards the bf6c37e fix end to end.
- **Acceptance:** the five PRD examples of AT-054, through HTTP routes.
- **Contract:** written for all seven methods, with cleanup of foods and units. Not run here. In
  CI, everything passed except the date assertion, which bf6c37e addresses (M1).
- **Gap:** units are not covered in the lock test (L5).
