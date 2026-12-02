# QA Review — T043: One-time tag re-read

Task: T043
Run: RUN-2026-12-02-T043-QA
Date: 2026-12-02
Base commit: d6aa11a226c2ad0ef14126745771ed0d9ccc0d88
Head: e24bc8a

## Verdict

**Pass With Minor Issues**

The task meets every acceptance criterion. It matches the plan's design and ADR-014 and turns on AT-033. `factory/validate all` was reproduced and passes: lint, typecheck (203 files) and tests (1478 passed, 28 skipped, 9 deselected), the same as the build record. There are no blocking issues. The open items are one Medium edge case (a recipe whose detail read fails every time), one Low coverage gap, and one spec question, which is settled by a recorded decision.

## Acceptance Criteria Review

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | AT-033 skip markers removed, nothing else changed, passes | Met | `git diff` on `tests/acceptance/test_f32_tags_reread.py` removes only the three `@pytest.mark.skip` lines and the `import pytest` line, which lint would otherwise flag as unused. No assertion or docstring changed. All 3 tests pass in the reproduced run. `acceptance.toml` sets AT-033 `enabled = true`. |
| 2 | Migration 0008 adds `tags_reread_done` (bool, not null, default false); a 0007 database keeps its row and check constraint; no autogenerate diff | Met | `0008_tags_reread_flag.py`: `batch_alter_table` adds `sa.Boolean()`, `server_default=sa.false()`, `nullable=False`, and the downgrade drops it. The model in `db/models.py` matches. `test_0008_adds_the_flag_false_and_keeps_settings` upgrades from 0007 with `no_repeat_days=30`: the value is kept, the flag is 0, and a second row still raises `IntegrityError`. `test_app_settings_single_row_with_defaults` asserts the flag is false. `test_no_autogenerate_diff` passes. |
| 3 | `refresh(full_detail=True)` reads every listed recipe whatever its `date_updated`; the default is unchanged; `detail_failed` reports per-recipe failures | Met | `library.py:53` uses `list(summaries) if full_detail else self._changed(...)`, and `_changed` is the old filter moved unchanged into a helper. `detail_failed` is reset at the start and set when a `MealieApiError` is caught. Tests: `test_full_detail_reads_every_recipe_and_refreshes_tags` (2 detail GETs with no `dateUpdated` change; tags and categories refreshed), `test_detail_failed_is_reported_and_resets` (covers full read, clean reset and default mode), and the existing `test_second_refresh_fetches_no_detail` still passes. |
| 4 | After the first `create` or `regenerate` with a clean read the flag is true; the next plan makes zero detail GETs for unchanged recipes | Met | `PlanService._refresh_library()` (`planning.py:146-153`) is called from both `create` and `regenerate`. Tests: AT-033 test 2, `test_create_and_regenerate_read_detail_only_until_the_flag_is_set`, `test_regenerate_does_the_full_read_when_the_flag_is_false`, `test_fresh_install_first_plan_sets_the_flag`. |
| 5 | A failed detail read still produces the plan (200), the flag stays false, and the next plan reads everything again; after a clean pass reads stop | Met | AT-033 test 3 checks the 200 status, the full re-read count on retry, that `Garlic sauce` is excluded after the retry, and that the third plan makes no reads. `test_failed_read_keeps_the_flag_false_and_still_plans` checks the flag directly. |
| 6 | An auth or unreachable error during the full read behaves as today and the flag stays false | Met (see Low issue 2) | `MealieAuthError` and unreachable errors propagate out of `pool.map` before the commit, so `_refresh_library` never reaches `mark_tags_reread_done`. `test_auth_error_on_full_detail_fails_the_refresh` covers this at library level. No plan-level test checks the flag after an auth error. |
| 7 | `factory/validate all` passes | Met | Reproduced: `RESULT: PASS (3/3 passed)`. |

No mockup is named, so the screen check does not apply. The task does not touch `.github/` (`git diff --stat` lists none). Of the earlier acceptance files, only `test_f32_tags_reread.py` changed, and only its markers and the unused import were removed.

Design and standards: the code matches the plan's Approach line by line. Imports still point only downward. The schema change is made through a new Alembic revision. There are no new messages, routes or Mealie client methods. Meal fit gives Mealie tags priority over AI labels (`domain/mealfit.py:28`), so an old AI classification cannot override tags that the re-read restored.

## Correctness Pass Findings

1. **`services/library.py:53`: list-page skips never re-read but the flag can be set.** Spec question (non-blocking), and its failure scenario is wrong. The decision recorded for T043 is explicit: only a failed per-recipe detail fetch counts as a re-read failure, and list-page skips do not. The scenario also does not reproduce. A list item that does not parse has no usable id or slug, so the app cannot read its detail. It is also missing from `present`, so `self._cache.delete_missing(present)` (`library.py:72`) removes its cache row. No stale untagged copy is left for the planner. The resolution is added to `factory/decisions.md`.
2. **`services/planning.py:146`: a permanent detail failure keeps the flag false forever.** Confirmed, non-blocking (Medium). If one recipe's detail read always fails (404 or 500), every `create` and `regenerate` repeats the full detail read of the whole library. This follows ADR-014 as written ("a failed or partial refresh leaves it unset (retried next plan)"). Plans are still produced and still correct, and that one recipe was already re-read on every refresh before this task. The cost is extra Mealie load and latency, not wrong behaviour, and it happens only when Mealie keeps erroring on a recipe. It is listed as Issue 1 and as a follow-up.
3. **`services/planning.py:147`: the flag is read and then written in a second commit, so two concurrent first plans both do the full read.** Rejected. Both requests produce correct plans and both set the same value, so nothing goes wrong. The plan's Risks section accepts this explicitly ("both read fully and both set the flag; harmless").
4. **`services/library.py:32`: `detail_failed` is public mutable state and stays False if `refresh` raises.** Rejected. A public attribute beside `problems` is a recorded T043 decision. When `refresh` raises, the exception propagates through `_refresh_library` before the flag is read, so the stale `False` is never used to set the flag. The only caller reads it right after a successful `refresh`.

## Issues

| # | Severity | Blocking | Location | Issue | Why it doesn't block |
|---|---|---|---|---|---|
| 1 | Medium | No | `services/planning.py:146-153` | If one recipe's detail read fails every time, the full library re-read runs on every plan with no limit and no notice beyond the existing `problems` log line. | Outside normal use. The plans are still correct, and the ADR-014 retry rule is followed as written. Only performance is affected. |
| 2 | Low | No | `tests/integration/test_tags_reread.py` | No plan-level test checks that `tags_reread_done` stays false after an auth or unreachable error during the full read. The library-level test and the code structure (the exception propagates before `mark_tags_reread_done`) cover it indirectly. | The behaviour is correct, and the existing plan-route error tests still pass. Only a direct test of the flag is missing. |
| 3 | — | No (spec question) | `services/library.py:49-53` | Correctness finding 1: should list-page skips count as a partial re-read? Settled by the recorded T043 decision. Skipped list items are removed from the cache, so they cannot leave stale tags. | It is a spec question, not a defect. The resolution is in `factory/decisions.md`. |

The diff of `tests/acceptance/test_f32_tags_reread.py` also removes the unused `import pytest`. The convention says to remove "the marker and nothing else", but lint requires this removal and it changes no assertion, so it is not an issue.

## Test Coverage Review

- **AT-033 (3 tests):** each one would fail without the change. Without `full_detail`, the first plan after `reset_tags_reread()` makes no detail reads, so `Garlic sauce` keeps empty tags (test 1), the read count is 0 rather than 3 (test 2), and the retry makes no reads (test 3).
- **Migration:** the 0008 upgrade test, the defaults assertion, the `EXPECTED` column set and the `version_num == "0008"` assertions all fail without the revision.
- **`full_detail` / `detail_failed`:** `test_full_detail_reads_every_recipe_and_refreshes_tags` fails without `full_detail`, because only changed recipes would be read and none changed. `test_detail_failed_is_reported_and_resets` fails without the attribute. The default changed-only behaviour stays covered by `test_second_refresh_fetches_no_detail`.
- **Plan service:** `test_tags_reread.py` covers `create`, `regenerate`, the fresh install and a failed read, each asserting the persisted flag. Both call sites of `_refresh_library` are exercised.
- **Auth error with full read:** covered at library level only (Low issue 2).
- **Unreachable error with full read:** not tested separately. It takes the same propagation path as the auth error, and today's tests cover it in the default mode.
- **Checks not run:** contract tests, because `MEALIE_TEST_URL` is not set. No contract surface changed: `MealieClient` is untouched.

## Follow-ups

Candidate follow-up task (non-blocking, grouped): **Bound the tag re-read retry.**
- Issue 1: once a full read has failed only on the same recipe(s) N times in a row, stop forcing a full read. One option is to record the clean set and re-read only the failures. Another is to set the flag when every failure is a 404 for a recipe the list still shows. Either needs an ADR-014 amendment, because the ADR currently says "retried next plan" with no limit.
- Issue 2: add a plan-level test that an auth error during the first full read returns the existing error message and leaves `tags_reread_done` false.
