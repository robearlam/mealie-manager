# T053 QA — Preview servings and ingredient names

Task: T053
Run: RUN-2026-12-03-T053-QA
Date: 2026-12-03
Base: da9adc49e16420f6cb8a08fba7df0a18c950d8a5
Head: b500c96

## Verdict

**Pass With Minor Issues**

All 8 plan criteria and all 5 task criteria are met. QA ran `factory/validate all` and it passed
3/3: lint (236 files formatted), typecheck (231 source files), and pytest with 1746 passed,
26 skipped, 12 deselected. That matches the build record. There are no blocking issues.

Of the two correctness-pass findings:
- Finding 1 is partly confirmed (3 of 4 scenarios; the `240ml,` scenario is wrong). It is a spec
  question, not a defect: removing `/ <quantity>` when no listed unit follows is what ADR-019's
  "`/ <quantity> [unit or "]`" says (the unit is optional). The plan also records it as a decision,
  tests it (`500 g / 2 large onions` → `large onions`), and lists units outside the list as a known
  risk. Non-blocking.
- Finding 2 is confirmed as an adversarial-input edge case, Low and non-blocking. The old single
  pass had the same quadratic worst case on a different input.

The task names no mockup and changes no template, route, style or `data-testid`, so the `screens`
check does not apply. There is no `.github/` change, no schema change and no new dependency.

## Acceptance Criteria Review

| # (plan) | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | AT-041 enabled and passes: recorded reply → `Serves 6`; `["4", "4 servings"]` and `"Serves 4-6"` → `Serves 4`; `"12 cookies"` → `Serves 12`; `"a big pot"` → no servings | Met | `clients/mealie.py:209` falls back to `_yield_servings` (`:105-118`). The diff of `test_f40_preview_servings.py` removes only the two `@pytest.mark.skip` lines. Both tests (5 cases) pass in QA's run. `acceptance.toml` sets AT-041 `enabled = true`. |
| 2 | AT-045 enabled and passes: card ingredients exactly `black pepper`, `chuck beef`, `olive oil`; `500 g / 1 lb chicken thighs` → `chicken thighs`; blank-line page dropped | Met | `domain/ingredients.py:40-55`. Traced by hand: `1.2 kg / 2.4lb    chuck beef (, cut into 3.5 cm / 1.5" cubes (Note 1))` → brackets removed innermost first → quantity `1.2`, unit `kg`, second measure `/ 2.4lb` → `chuck beef`. The diff of `test_f44_clean_ingredient_names.py` removes only the three skip lines. They pass in QA's run. AT-045 `enabled = true`. |
| 3 | `test_scrape` on the recorded v2.8.0 reply gives `servings == 6` | Met | `test_recorded_v2_8_0_reply_parses_to_three_lines` now asserts `== 6`. The plan and task require this change; it is a unit test, not an acceptance test. |
| 4 | Preview servings rules (`recipeServings` wins when ≥ 1; 0 or missing falls back; first whole number of a string; first string list entry with a number; other type, no number or 0 → none) | Met | `_servings(...) or _yield_servings(...)`: a 0/None `recipeServings` falls through, a usable one wins. `_yield_servings` reads only `str` candidates, and the first one with `[0-9]+` decides (`["0","4"]` → None, as the plan decides). Runs of more than 6 digits → None (plan decision, guards `int()` and SQLite). `test_scrape_servings_fall_back_to_recipe_yield` covers all 13 plan cases. |
| 5 | Ingredient text rules (innermost brackets until none; unmatched bracket keeps the rest; one `/ <quantity> [unit or "]` after quantity and unit, including `500 g/1 lb`; other slashes stay) | Met | `_INNERMOST_BRACKETS` applied with `subn` until 0. `_UNIT_END` lets `/` end a unit only before a number. `_SECOND_MEASURE` is applied once, only when both quantity and unit matched, before `_OF`. `test_text_drops_brackets_and_a_second_measure` covers all 14 plan cases, including `can/tin tomatoes`, `and/or`, `1/2` and `half / half`. |
| 6 | `FakeMealie` test-scrape sends `recipeYield` (omitted when None) and never `recipeServings` | Met | `fake_mealie.py:367-374`, docstring updated. `test_test_scrape_sends_recipe_yield_and_no_recipe_servings` covers servings 4 and None. `_list_recipes`, `_get_recipe` and `_create_from_url` are unchanged. |
| 7 | `get_recipe`, `list_recipes`, cached keys, stored suggestions and `test_f33_scrape_lines.py` are unchanged; f33 still passes | Met | The diff touches only `_scrape_preview` in the client. There is no change in `db/` or `services/`. `test_f33_scrape_lines.py` is not in the diff and passes. `test_food_name_keeps_its_brackets` confirms food-name lines are untouched. |
| 8 | `factory/validate all` passes | Met | QA run: PASS 3/3. |

Task criteria:
- AT-041 and AT-045 are enabled and pass. Met (rows 1, 2).
- A unit test on the recorded reply asserts servings 6. Met (row 3).
- Unit tests cover a list, `"4.5"` → 4, 0, a non-string yield, and `recipeServings` taking
  precedence. Met (row 4).
- Unit tests cover nested and unmatched brackets, `/ 1.5"`, `1/2` and "and/or". Met (row 5).
- `factory/validate all` passes. Met.

Checks QA could not run:
- Contract tests skip without `MEALIE_TEST_URL`. No `MealieClient` method was added, and the
  recorded v2.8.0 reply stands for the real shape (ADR-017), so no criterion depends on them.

Plan and design conformance:
- The code follows the plan's design exactly: the pattern pieces (`_RANGE`, `_UNIT_NAME`,
  `_UNIT_END`, `_UNIT`, `_SECOND_MEASURE`), `subn` for quantity and unit, `_SECOND_MEASURE` only
  when both matched, and `_OF` whenever a unit matched. No units were added to `_UNITS`.
- Raw JSON names (`recipeYield`) stay in `clients/mealie.py` (ADR-005).
  `test_mealie_wire_names_stay_in_the_client` now also guards `recipeYield`.
- `domain/ingredients.py` stays pure (stdlib `re` only). Meal fit, reuse and insights still use
  this one resolver.
- The `_UNIT` and bracket changes also apply to library recipes read from now on. ADR-019 says
  "free-text lines only", not "previews only", and the plan lists this in its Risks. Compared with
  the old code, the changes only remove more measure or note text. Lines that changed key before
  (`a (b (c) d) e` used to leave `d) e`) now come out cleaner. QA found no line whose key gets
  worse.

## Correctness Pass Findings

1. **`domain/ingredients.py:23`: `_SECOND_MEASURE` half-removes a second measure whose unit is not
   in `_UNITS`.** Partly confirmed. Spec question, non-blocking (Low). QA traced each scenario
   against the patterns:
   - `1 cup / 8 fl oz milk` → `fl oz milk`. Confirmed: `fl` matches no unit, and the
     `(?=\s|$)` branch after `8` removes `/ 8 `.
   - `2 cups / 500 millilitres stock` → `millilitres stock`. Confirmed for the same reason.
   - `500g / 1lb 2oz beef` → `2oz beef`. Confirmed: one measure, `/ 1lb`, is removed. The
     compound `1lb 2oz` is not one measure under the rule.
   - `1 cup / 240ml, milk` → the finding says `ml, milk`. **Rejected:** `ml` is followed by `,`,
     which fails `_UNIT_END`. The bare-number branch then needs a space or the end after `240`,
     and every backtrack of `240` fails as well. The pattern does not match, and the key stays
     `/ 240ml, milk`, the same as before this task.

   This is not a defect against the spec. ADR-019 says remove "`/ <quantity> [unit or "]`", with
   the unit optional. The plan records "A second quantity with no recognised unit or `"` must be
   followed by a space or the end of the line". It tests the bare-quantity case
   (`500 g / 2 large onions` → `large onions`). Its Risks say "Units outside the existing list
   (`cm`, `fl oz`) are not handled, so such lines may keep part of a measure", and "other unit
   parsing" is out of the task's scope. In every confirmed scenario the old key was worse or no
   better (`/ 8 fl oz milk`, `/ 500 millilitres stock`, `/ 1lb 2oz beef`), so nothing regresses.
   Widening `_UNITS` (for example `fl oz`, `millilitre`) is a candidate follow-up.
2. **`domain/ingredients.py:53`: `_without_brackets` rescans the whole string once per nesting
   level.** Confirmed, non-blocking (Low). Each pass of `\([^()]*\)` is linear, and the loop runs
   once per nesting level. N nested pairs therefore cost O(N²). With 50,000 nested pairs that is
   on the order of 10⁹ character steps inside one plan run. It needs a deliberately hostile
   ingredient line of about 100 KB that Mealie's scraper passes through unchanged. That is far
   outside normal use, and the plan is single-user and self-hosted. It is not a regression in
   exposure either: the old single-pass `\([^)]*\)` was already quadratic on a line of many `(`
   with no `)`, because each `(` scanned to the end of the line. The new pattern is linear on that
   input. A single left-to-right stack pass, or a cap on line length before normalising, would
   make both cases linear. Candidate follow-up.

## Issues

| # | Severity | Blocking | Issue | Why it doesn't block |
|---|---|---|---|---|
| 1 | Low | No | Spec question: a second measure with a unit outside `_UNITS` loses only `/ <quantity>`, leaving the unit glued to the name (`1 cup / 8 fl oz milk` → `fl oz milk`) (finding 1). | Follows ADR-019's optional unit and the plan's recorded decision and Risks. No PRD example is affected. Each case was as bad or worse before. |
| 2 | Low | No | `_without_brackets` is quadratic in nesting depth on hostile page text (finding 2). | Needs a crafted line of about 100 KB with thousands of nested brackets. The old pattern was quadratic on other hostile input, so this is not a regression. Normal recipe lines nest 1–3 deep. |
| 3 | Low | No | QA's spec-question resolution for finding 1 is not yet in `factory/decisions.md`. QA has a whole-file Write tool only, and rewriting the 826-line shared file (which has an uncommitted plan section) risked corrupting it. | Record-keeping gap, not a code defect. The exact line is below for the orchestrator to append. |

Line for `factory/decisions.md` (append under `## T053 plan (RUN-2026-12-03-T053-PLAN)`):

```
- T053 (RUN-2026-12-03-T053-QA): A second measure whose unit is not in `_UNITS` loses only `/ <quantity>` and keeps its unit (`1 cup / 8 fl oz milk` → `fl oz milk`, `2 cups / 500 millilitres stock` → `millilitres stock`) — spec question, non-blocking; ADR-019's `/ <quantity> [unit or "]` makes the unit optional, the plan records the bare-quantity rule and lists unknown units as out of scope, and every such line was as bad or worse before T053.
```

### Follow-ups

Candidate follow-up task, "Ingredient text hardening":
- Extend the unit vocabulary used by `_UNIT` and `_SECOND_MEASURE` with common metric and US
  forms seen on recipe sites (`fl oz`, `millilitre(s)`, `cm`), or let `_SECOND_MEASURE` take one
  following word as the unit when the first measure had a unit (issue 1). This needs a decision
  amending ADR-019's "other unit parsing" exclusion.
- Make bracket removal linear: one left-to-right pass with a depth counter that drops matched
  pairs and keeps text after an unmatched `(`. Or cap free-text line length before normalising
  (issue 2). Keep the existing unit cases as the regression suite.

## Test Coverage Review

Every criterion has a test that would fail without the change:
- **AT-041, recorded reply.** Before the change the preview read only `recipeServings`, which is
  absent, so there was no `suggestion-servings` and the test fails. The parametrised cases fail the
  same way.
- **AT-045.** The old `_PARENTHETICAL` left `cubes ` text and a stray `)`, and the old `_UNIT`
  kept `/ 2.4lb`. `500 g / 1 lb chicken thighs` gave `/ 1 lb chicken thighs`.
- **The recorded-reply unit test** (`== 6`) and the 13 servings cases all fail on the old
  `_scrape_preview`. The two `recipeServings` precedence cases (0.0 → yield 6, 2.0 → 2) pin the
  `or` ordering.
- **The 14 ingredient cases.** The nested, unmatched and slash cases fail on the old patterns. The
  guard cases (`1/2 tsp`, `and/or`, `can/tin`, `half / half`, `1 cup / 1-2 oz / 30 ml`) pin "one
  measure only" and "other slashes stay".
- **The fake's own test** fails on the old fake, which sent `recipeServings`.
- **The blank-line page test** was carried over from AT-034 and still passes.

What the tests also check:
- The acceptance files are changed by skip-line removal only. `test_f33_scrape_lines.py` (AT-034,
  superseded) is untouched.
- `test_scrape_writes_nothing` still expects servings 4, now through the fake's `recipeYield`.
  That exercises the fallback end to end through `FakeMealie`.

Gaps, all non-blocking:
- No unit test pins the behaviour of finding 1 (a unit outside the list after the slash), so a
  later change to it would go unnoticed.
- No test bounds the time of `_without_brackets` on deep nesting (finding 2).
