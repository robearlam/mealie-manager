# T060 QA — Parse imported ingredients

Task: T060. Run: RUN-2026-12-03-T060-QA. Base: a8600b3. Reviewed: 52413e2.

## Verdict

Pass With Minor Issues

No blocking issue. One check could not be run here: the contract tests against real Mealie v2.8.0
(`MEALIE_TEST_URL` is unset). Whether v2.8 accepts the update `PATCH` is still unverified. It is
not counted as passed. The PR's CI `validate` job runs the contract tests with
`MEALIE_TEST_REQUIRED=1` against `mealie:v2.8.0`, including
`test_save_parsed_ingredients_rewrites_only_the_named_lines`. A 500 there fails CI before merge.

## Acceptance Criteria Review

I ran `factory/validate all` in this review: PASS (3/3). lint and format clean, mypy clean on 240
files, and pytest 1811 passed, 37 skipped, 12 deselected. That matches the build record. All
contract tests skipped (`MEALIE_TEST_URL is not set`). The task names no mockup, so there was no
screen comparison.

| Criterion (task / plan) | Result | Evidence |
|---|---|---|
| AT-054 enabled and passes (task 1, plan 1) | Met | The diff of `test_f53_parse_ingredients.py` removes only the five `@pytest.mark.skip` lines and `import pytest`, and no assertion changes. `acceptance.toml` AT-054 has `enabled = true`. All five tests pass in the suite. |
| Lines with text and no food go to the parser in one NLP call, in order (plan 2) | Met (fake) | `parse_imported` builds targets in `enumerate` order with `food_name is None and text.strip()`. It makes one `parse_ingredients` call. The unit test asserts the path, `{"parser": "nlp", "ingredients": [...]}` and a 30 s timeout. Also called on the finishing Approve (`test_finishing_approve_after_a_failed_read_back_parses`) and on auto-import (AT-054 #4). |
| Saved line values (plan 3) | Met (fake) | `_rewritten_entry` handles both the food and no-food cases. Covered by `test_save_patches_only_lines_and_settings_and_keeps_everything_else`, `test_a_line_with_no_food_creates_no_unit` and AT-054 #1. |
| Foods and units: id kept, matched by name ignoring case, created once (task 3, plan 4) | Met | `_Names.resolve` lists lazily once per kind and keys on `strip().casefold()`. Tests: `test_a_ref_with_an_id_is_used_with_no_list_call`, `test_existing_names_match_whatever_their_case`, `test_one_create_for_two_lines_naming_one_food_and_unit`, AT-054 #2 and #4. |
| One PATCH with only `recipeIngredient` and `settings`; keeps reference id, title and original text, and the other settings (task 5, plan 5) | Met (fake); real Mealie unverified | The `save_parsed_ingredients` payload has exactly those two keys, and `settings` is `{**settings, "disableAmount": False}`. The unit test checks the kept keys, the `originalText` fill, and that blank and food lines are unchanged. FakeMealie rejects any other PATCH key. Real v2.8 acceptance depends on the contract test (see Issues M1). |
| No line to parse: no call or update (task 4, plan 6) | Met | `test_nothing_to_parse_makes_no_request` checks the request count. |
| Any MealieError: recipe unchanged, not retried, no second import, log has the class only (task 3, plan 7) | Met | A single `try/except MealieError` covers parser, lists, creates and save. The parametrised failure test covers 7 steps plus 401 and unreachable. It asserts one request per failing call, `entries is None` and `date_updated` unchanged, the exact log message and no `exc_info`. `test_a_transport_failure_never_logs_the_url` and `test_failed_parse_suffixes_an_unplaced_message_and_imports_once` (one `create/url`) also cover this. |
| Suffix on every post-import message; auto-import note even when placed; a successful auto-import is silent (task 2, plan 8) | Met | `_import_and_apply` adds `SUGGESTION_NOT_PARSED` to `applied.message`. `_auto_import` adds a note when `recipe_id is None or result.unparsed`, and still reloads a placed slot. Covered by AT-054 #3 and #5, the unplaced and auto-import tests, and `test_successful_placed_auto_import_gives_no_note`. |
| The cache holds the recipe as read after the update (task 6, plan 9) | Met (fake) | `test_the_parsed_recipe_is_cached_as_mealie_lists_it` compares `date_updated` and checks that `library.refresh()` makes no detail GET. `test_only_the_second_read_failing_keeps_the_earlier_detail` returns `failed=False`. Real `date_updated` parity is in the contract test, not run here. |
| No SQLite write transaction during the new calls (task 7, plan 10) | Met | `parse_imported` takes only the client. In `_import_and_apply`, the slug commit (ADR-018) comes before the call and `library.add` comes after it. The lock test now checks `parse`, `foods`, `food` and `save`. |
| Each new client method has a FakeMealie handler and a contract test (task 8, plan 11) | Met (written); not run | Handlers exist for the parser, foods, units and recipe PATCH. `test_mealie_parsing.py` covers all seven methods. `conftest.py` deletes foods and units after recipes. **Not run here.** |
| AT-048 and other active tests unchanged and passing; `validate all` passes (task 9 and 10, plan 12) | Met | The diff edits no existing test except the AT-054 skip lines and one added case in the lock test. Reproduced above. |

Design and standards:

- The layering is followed. `services/ingredient_parsing.py` depends only on the client and domain
  types. Raw JSON stays in `clients/mealie.py`, and the domain types are frozen slotted
  dataclasses. `_import_and_apply` stays short.
- Timeouts match the design standard: parser, create and PATCH use 30 s, `_patch` makes one
  attempt, and the GET lists use the default with a retry.
- Mealie writes stay inside the allowed `ingredient_parsing` path. The parser POST is correctly
  left out of the fake's `writes`.
- The diff touches nothing under `.github/`. There is no schema, route, template or dependency
  change.
- One difference from the ADR is recorded in the plan: the contract test sets up its recipe with
  the full-recipe PUT instead of a notes PATCH. That is setup only, so it is acceptable.

## Correctness Pass Findings

1. **`clients/mealie.py:563`: a partial PATCH may 500 on v2.8.** Not confirmed as a defect. It
   stays open as an unverified risk (Issues M1).
   - Recorded evidence (commit 057e5f4): the 500 came from a PATCH whose body was
     `recipeIngredient` as bare `{"note": text}` objects plus `recipeServings`. That body differs
     from this one, which sends every line entry as read and the complete `settings` object. So
     the record neither proves nor rules out a 500 here.
   - The plan's fallback was conditional on a contract test showing the 500. It could not run
     locally. PR CI runs it against v2.8.0 with `MEALIE_TEST_REQUIRED=1`, so the scenario is
     caught before merge.
   - The suggested fix (PUT the whole recipe) contradicts ADR-021, which rejected PUT under
     Alternatives Considered. Switching would be a spec question, not a Build fix. Resolution: keep
     ADR-021's PATCH. If CI shows a 500, apply the plan's fallback (PATCH the recipe as read) and
     correct the fake in the same change.
   - Not written to `decisions.md`, as the orchestrator instructed.
2. **`clients/mealie.py:305`: a no-food line with user-entered quantity or unit loses them.**
   Confirmed in mechanism. A target line is any line with no food. The no-food branch sets
   `quantity=0` and `unit=None`, and a parsed food replaces quantity and unit with the parse of the
   note alone. This is exactly ADR-021's rule ("no unit or food and quantity 0"). It only arises
   when a user edits the recipe in Mealie between a failed read-back and the finishing Approve.
   Import lines from create-from-URL have quantity 0 and no unit. Non-blocking Low (L1): an edge
   case outside normal use, behaving as the ADR specifies.
3. **`services/suggestion.py:298`: overlapping approvals of one suggestion.** Confirmed as an
   edge case. B's save fails the "line has changed" guard after A has patched. B reports "weren't
   parsed" and caches its pre-patch detail.
   - The cache self-corrects: B's detail carries the pre-patch `date_updated`, and Mealie's list
     has the post-patch one, so the next library refresh re-reads it.
   - Overlapping approvals were already unguarded before this task (both could reach
     `create_from_url` when no slug was stored). This task widens the window but adds no new kind
     of race.
   - Non-blocking Low (L2): concurrent double submission is outside normal use, and no data in
     Mealie is lost, because the guard refuses to overwrite A's save.
4. **`services/ingredient_parsing.py:80`: a PATCH that times out after Mealie applied it.**
   Confirmed, and as specified. ADR-021 step 5 treats any `MealieError` up to and including the
   save as a parse failure. The stale cache entry self-corrects on the next refresh, as in 3. It
   is a misleading message in a rare case only. Non-blocking Low (L3).
5. **`services/ingredient_parsing.py:46`: names indexed without plural, abbreviation or aliases.**
   Confirmed, and as specified. ADR-021 step 3 says "matched by name, case ignored", and the plan
   criterion 4 says the same. Mealie's parser normally returns an id when it matched a known food
   or unit, so this path covers names the parser didn't recognise. A duplicate is possible only
   when the parser returns an id-less "cups" while a "cup" unit exists with plural "cups".
   Non-blocking Low (L4); widening the match is a spec change to ADR-021.

## Issues

Blocking: none.

Non-blocking:

- **M1 (Medium): real Mealie v2.8 has not accepted the update PATCH in any recorded test.** Every
  import could end in "; its ingredients weren't parsed" and leave orphan foods and units. It does
  not block because:
  - the design follows ADR-021 and the plan;
  - the only recorded 500 came from a different body;
  - PR CI runs the contract test with `MEALIE_TEST_REQUIRED=1` before merge.

  Not run here, and not counted as passed. These criteria depend on that test: plan 2, 3 and 5,
  plan 9 (`date_updated` parity) and plan 11, as they behave against real Mealie.
- **L1 (Low):** a no-food line's user-entered quantity and unit are overwritten on the finishing
  Approve (finding 2). This is ADR-specified behaviour in an edge case.
- **L2 (Low):** overlapping approvals give a misleading suffix to the second request and a
  temporarily stale cache entry (finding 3). This is concurrency outside normal use, and it
  self-corrects.
- **L3 (Low):** a PATCH that times out but was applied is reported as unparsed (finding 4). This is
  specified by ADR-021, and the cache self-corrects.
- **L4 (Low):** name matching ignores plurals, abbreviations and aliases (finding 5). This is
  specified by ADR-021, and the parser usually returns ids.
- **L5 (Low): the lock test does not exercise `list_units` or `create_unit`.** Its scripted parse
  has no unit. The code path is the same as for foods (`_Names`), and no session is reachable from
  `parse_imported`, so the gap is only in coverage.

Spec questions (recorded here instead of `factory/decisions.md`, as the orchestrator instructed):

- Finding 1's suggested PUT contradicts ADR-021's rejection of PUT. Resolution: keep PATCH. Use the
  plan's fallback only if CI's contract test shows a 500.
- Findings 2, 4 and 5 follow ADR-021 as written. Resolution: they stand. Revisit only through an
  ADR amendment.

Follow-ups: one candidate task, "Harden imported-ingredient parsing". It covers:

- if CI shows a 500, the PATCH fallback;
- leaving a no-food line's existing non-zero quantity and unit alone (L1);
- matching units by abbreviation and plural, and foods by plural and aliases (L4);
- adding units to the lock test (L5).

## Test Coverage Review

- **Client (unit):** the request path, body and timeout for each new method. Reply mapping covers
  null and blank names, a non-string note, and nine bad parser shapes, including a wrong length, a
  bool and NaN. It also covers bad list and create replies, and the no-retry rule for POST and
  PATCH. The PATCH body keeps keys, fills `originalText` and leaves blank and food lines unchanged.
  It sends no PATCH for a changed line, a line that gained a food, a non-dict entry, an index out
  of range, or a missing `settings`. Each would fail without the change.
- **Orchestration (integration, real client on FakeMealie):** existing ids, case-insensitive
  matching, a single list call and a single create per name, and a no-food line creating no unit.
  No targets means no request. It covers failure at each step and for 401 and unreachable, with
  the log content checked, and the second-read fallback.
- **Service:** suffix on an unplaced message with one import, the finishing Approve parsing,
  auto-import notes in both directions, cache `date_updated` parity with no re-read on refresh,
  and the extended lock test.
- **Acceptance:** AT-054's five PRD examples through HTTP routes.
- **Contract:** written for all seven methods, including cleanup of foods and units. Not run here
  (M1).
- **Gap:** units are not covered in the lock test (L5).
