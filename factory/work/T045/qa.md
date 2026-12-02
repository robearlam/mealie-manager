# QA Review — T045: Plain-string ingredient lines

Task: T045
Run: RUN-2026-12-02-T045-QA
Date: 2026-12-02
Base commit: b643dc5393c238e7669ddbdb17c3bc362bfbdafe
Build commit: a34c8c3

## Verdict

**Pass With Minor Issues**

There are no blocking issues. All ten plan criteria and the four task criteria are met. I reran
`factory/validate all` myself and it passed. The open items are one Low test-strength nit and two
spec questions from the correctness pass. Contract tests could not run (no `MEALIE_TEST_URL`). That
is listed below and not counted as passed.

## Acceptance Criteria Review

Evidence: `git diff b643dc5..HEAD`, and `factory/validate all` rerun by QA. Lint passed, mypy
passed (217 files), and pytest gave 1637 passed, 18 skipped, 9 deselected.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | A `str` entry maps to `IngredientLine(None, entry.strip())`, and internal whitespace is kept | Met | `clients/mealie.py:166-170` `_scrape_line`. `test_scrape_reads_plain_string_lines_trimmed` covers `"  2 onions "` → `"2 onions"` and keeps `"salt    to  taste"` as it is |
| 2 | Blank strings are unusable, and an all-blank preview raises "page has no ingredients" | Met | The filter at `mealie.py:180-186` is unchanged. `test_scrape_blank_string_lines_are_not_usable`. The new parametrised case `["", "  "]` gives `MealieApiError` (200) |
| 3 | Objects are read as before, non-str/non-dict entries are still unusable, and the blank-name rule stays | Met | `_ingredient_line` is untouched. Existing tests `test_scrape_posts_url_with_30s_timeout_and_returns_preview`, `[{"note": ""}, 3]` and `{"name": " "}` pass unchanged |
| 4 | Mixed lists keep their order | Met | `test_scrape_reads_plain_string_lines_trimmed` asserts str/obj/str order |
| 5 | `get_recipe` is unchanged | Met | The diff touches only `_scrape_preview`. `test_recipe_detail_still_reads_objects` |
| 6 | The recorded v2.8.0 fixture exists and parses to "Beef Stew" with 3 `IngredientLine(None, …)` | Met | `tests/fakes/recorded/mealie_v2_8_0_test_scrape.json`: the 3 strings match AT-034 `LINES` byte for byte, including the 4 spaces. `test_recorded_v2_8_0_reply_parses_to_three_lines` (see issue L1 on how strong it is) |
| 7 | Fake test-scrape returns strings by default, the switch gives objects, and detail/create stay objects | Met | `fake_mealie.py` `_test_scrape` and `scrape_object_entries = False`. `test_fake_scrape_returns_plain_strings_by_default`, `test_fake_recipe_detail_keeps_objects`. `create/url` is not in the diff |
| 8 | The switch test shows objects give the same `ScrapePreview` | Met | `test_fake_object_entries_switch_still_parses` |
| 9 | Both AT-034 tests are enabled and pass | Met | Only the two `@pytest.mark.skip` lines and the then-unused `import pytest` were removed. That is required by lint, as in T042, T047 and T048. No assertion changed. Both pass in the full run. AT-034 is `enabled = true` |
| 10 | `factory/validate all` passes | Met | QA rerun: PASS 3/3 |

Task file criteria: AT-034 is enabled and AT-010 passes. `test_f06_web_suggestions.py` is not in the
diff and passes on the fake's new string default. The recorded reply parses to three lines. A test
uses the object switch. Validation passes. All are met.

Contract (step 4, later increment): no earlier acceptance test file's assertions changed. The only
acceptance file touched is `test_f33_scrape_lines.py` (AT-034, this task's own test, with markers
removed). No `.github/` change.

Screens: the task names no mockup, so `factory/validate screens` was not needed.

**Checks not run:** contract tests (`tests/contract/`) skipped because `MEALIE_TEST_URL` is not set.
No criterion of this task depends on them directly. The real v2.8.0 reply shape is covered only by the
hand-written recorded fixture (ADR-017 accepts this). The live check belongs to T052's smoke test.

## Correctness Pass Findings

1. **`mealie.py:169`: whole raw lines go to `ingredient_key`, which gives garbled keys
   (`/ 2.4lb chuck beef )`, `salt, to taste` not matching a `salt` staple).** Confirmed as
   behaviour, but this is a **spec question, not a Build defect**. `ingredient_key` is the existing
   F04 parser. Before this task it already got exactly these free-text lines whenever Mealie sent an
   object with `food: null` and the text in `note`. The task scope ("read as `IngredientLine(None,
   text)`"), ADR-017 and the plan's Risks ("Improving the parser is out of scope … Build must not
   'fix' `domain/ingredients.py`") all leave parsing as it is. It breaks no acceptance criterion:
   AT-034 asserts only that "chuck beef" appears. With an AI provider linked, the canonical-name
   labels (C5/ADR-012) cover much of it. Recorded under Issues as S1 (non-blocking). I recommend a
   follow-up task for the parser (comma tails such as ", to taste", nested parentheses, second
   units).
2. **`mealie.py:190`: only `recipeServings` is read, but the recorded reply has only
   `recipeYield: "6 servings"`.** **Spec question, rejected as a defect of this task.** The intake
   decision (`factory/intake.md` line 22) chose `recipeServings` and treats a missing value as equal
   to `people`. `servings=None` is the defined "unknown" path (T027 decision), so a suggestion with no
   serving count renders correctly, as `cooking for P`. This task did not change that code, and
   reading `recipeYield` would contradict a recorded decision. Recorded under Issues as S2
   (non-blocking).
3. **`test_mealie_client_scrape.py:111`: the recorded-reply test builds its expected lines from the
   same JSON it parses.** **Confirmed, Low.** If the fixture's strings were edited, the test would
   still pass. Only `len == 3` and the name pin the content. AT-034 holds its own copy of `LINES`, so
   the acceptance behaviour is still pinned, but plan criterion 6 ("equal to those strings", meaning
   the intake's strings) is checked only for consistency, not for the literal values. Recorded as L1.

No real Mealie was available, so the contract tests were skipped (see Checks not run).

## Issues

Blocking: none.

Non-blocking:

- **L1 (Low).** `tests/unit/test_mealie_client_scrape.py:111-113`: the expected ingredients come from
  the fixture itself, not from literals. Doesn't block: the parse path is still exercised, AT-034
  pins the first string separately, and the fixture is checked in.
- **S1 (spec question, Medium).** Free-text scrape lines produce untidy ingredient keys
  (`domain/ingredients.py` `ingredient_key`), so staples written with trailing text ("salt, to
  taste") are not dropped and some keys never match library names. Doesn't block: the parser is out
  of scope by task, ADR-017 and plan decision, it is not a regression (object `note` text went
  through the same parser), and no criterion breaks. Resolution: the decision stands for T045, and a
  parser improvement is a follow-up.
- **S2 (spec question, Low).** Scrape previews without `recipeServings` (likely for schema.org
  replies) give `servings=None`. Doesn't block: the intake decision chose `recipeServings` with
  missing meaning `people`, and None renders as `cooking for P`. Resolution: the decision stands.
  Reading `recipeYield` would need an intake/ADR-005 change, and the real field set should be
  confirmed by T052's live smoke run.

The plan said "delete the skip lines and nothing else". `import pytest` was also removed from
`test_f33_scrape_lines.py`. This is not an issue: lint needs it, it matches the T042, T047 and T048
precedent, and no assertion changed.

## Test Coverage Review

Each criterion has a test that would fail without the change:

- Criteria 1, 2 and 4: `test_scrape_reads_plain_string_lines_trimmed` and
  `test_scrape_blank_string_lines_are_not_usable`. Under the old `_ingredient_line`, string entries
  mapped to `IngredientLine(None, "")` and were filtered out, so both would fail. The old code would
  also raise for the first test.
- Criterion 6: `test_recorded_v2_8_0_reply_parses_to_three_lines`. It would raise "page has no
  ingredients" before the change. It is weak against fixture edits (L1).
- Criteria 7 and 8: `test_fake_scrape_returns_plain_strings_by_default` fails against the old fake
  (dicts). `test_fake_object_entries_switch_still_parses` needs the new attribute.
- Criterion 5: `test_recipe_detail_still_reads_objects` and `test_fake_recipe_detail_keeps_objects`
  are guard tests. They pass before and after, which is right for an "unchanged" criterion.
- Criterion 9: AT-034 `test_f33_plain_string_lines_become_a_suggestion` fails without the change. The
  page is dropped, so 0 suggestions. `test_f33_a_page_with_only_blank_lines_is_still_dropped` is a
  guard.
- Criterion 3: existing scripted and parametrised cases, unchanged.

The plan expected some tests to rely on the fake's old object default. None did: the full suite
passes with the new string default and no other test was edited.

## Follow-ups

Candidate follow-up task, "Free-text ingredient line hygiene" (non-blocking, grouped):

- Improve `ingredient_key` for free-text lines: comma tails ("salt, to taste", "onion, diced"),
  nested parentheses, and a second unit after "/" (S1).
- Decide whether scrape previews should fall back to `recipeYield` when `recipeServings` is absent.
  This needs an intake/ADR-005 change, and the field set should be confirmed by T052's live smoke
  run (S2).
- Assert literal strings in `test_recorded_v2_8_0_reply_parses_to_three_lines` (L1).

Decision lines for `factory/decisions.md`. QA could not append these safely in this session (no
in-place edit tool; a full-file rewrite of the shared log was judged too risky), so the orchestrator
should append them:

```
## T045 QA (RUN-2026-12-02-T045-QA)

- T045 (RUN-2026-12-02-T045-QA): Untidy ingredient keys from free-text scrape lines (e.g. "salt, to taste" not matching a `salt` staple) are a spec question, non-blocking — the task, ADR-017 and the plan put the parser out of scope, and object `note` text already used the same parser; parser hygiene is a follow-up.
- T045 (RUN-2026-12-02-T045-QA): Scrape previews read only `recipeServings`, so schema.org replies with only `recipeYield` give no serving count — the intake chose `recipeServings` with missing meaning `people` (spec question, non-blocking); revisit after T052's live smoke run.
```
