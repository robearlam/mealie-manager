# Task Plan — T045: Plain-string ingredient lines

Task: T045
Run: RUN-2026-12-02-T045-PLAN
Date: 2026-12-02

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

Web pages that a real Mealie v2.8 previews with plain-string `recipeIngredient` lines become web
suggestions instead of being silently dropped as "page has no ingredients" (change PRD 005 C1,
ADR-017). Object entries and the drop rules (no name, no usable ingredient line) stay as they are,
and `FakeMealie` now answers test-scrape in the same shape as real Mealie.

## Acceptance Criteria <!-- required -->

PRD acceptance tests turned on: **AT-034** (`tests/acceptance/test_f33_scrape_lines.py`, both
tests). AT-010 (`tests/acceptance/test_f06_web_suggestions.py`) must still pass without any edit.

1. `MealieClient.test_scrape` maps a `recipeIngredient` entry that is a `str` to
   `IngredientLine(None, <entry stripped of leading/trailing whitespace>)`. Internal whitespace is
   kept as Mealie sent it.
2. A string entry that is empty or whitespace only is not a usable line and is left out. A preview
   whose lines are all blank strings (for example `["", "   "]`) raises
   `MealieApiError(200, "page has no ingredients")`, as today.
3. Object entries are read exactly as today (food name, else `note`, `display`, `originalText`).
   Entries that are neither a string nor an object (for example `3`) are still unusable. A missing
   or blank name still raises "page has no recipe name".
4. Lists that mix strings and objects keep their order.
5. `MealieClient.get_recipe` (recipe detail) is unchanged: it keeps reading entries only through
   the existing object mapper.
6. `tests/fakes/recorded/mealie_v2_8_0_test_scrape.json` exists: a schema.org-shaped Mealie v2.8.0
   test-scrape reply with `"name": "Beef Stew"` and `recipeIngredient` the three strings from the
   intake's Risks. Fed through `MealieClient.test_scrape` by a unit test, it gives a
   `ScrapePreview` named "Beef Stew" with exactly three `IngredientLine(None, …)` lines equal to
   those strings.
7. `FakeMealie`'s `POST /api/recipes/test-scrape-url` returns `recipeIngredient` as a list of plain
   strings by default. Setting `fake.scrape_object_entries = True` makes it return the object entries
   it returns today. `GET /api/recipes/{slug}` and `create/url` are unchanged and still use object
   entries.
8. A test that sets the fake's switch shows that object entries still parse into the same
   `ScrapePreview` as the default string entries.
9. Both AT-034 tests are enabled (only the `@pytest.mark.skip` lines are removed) and pass:
   "Beef Stew" becomes one suggestion whose `suggestion-ingredients` contains "chuck beef". A page
   with only blank lines gives no suggestion and the plan page still renders with status 200.
10. `factory/validate all` passes.

## Design <!-- required -->

**Integration contract (Mealie, ADR-005 as amended by ADR-017).** This is the only design kind
touched. There is no UI, route or data-model change.

- `POST /api/recipes/test-scrape-url` reply, `recipeIngredient: list[str | object]`:
  - `str` → `IngredientLine(food_name=None, text=entry.strip())`; usable when `text` is not empty.
  - `object` → existing `_ingredient_line` mapping; usable when `food_name` is set or `text` is not
    empty.
  - anything else → unusable.
  - No usable line → `MealieApiError(200, "page has no ingredients")` (unchanged).
- `GET /api/recipes/{slug}` reply: unchanged (out of scope).

**Fake (`tests/fakes/fake_mealie.py`).**
- New public attribute on `FakeMealie`: `scrape_object_entries: bool = False` (set in `__init__`).
- `_test_scrape` builds `recipeIngredient` as `list(page.ingredients)` when the switch is off, and
  as today's `{"food": None, "note": t, "display": t, "originalText": t}` objects when it is on.
- Update the module docstring line for test-scrape to say it returns plain strings by default
  (ADR-017), with `scrape_object_entries` for objects.

**Recorded reply (`tests/fakes/recorded/mealie_v2_8_0_test_scrape.json`).** A new directory holding
one JSON object in the schema.org shape Mealie v2.8.0's scraper returns:
`"@context": "https://schema.org"`, `"@type": "Recipe"`, `"name": "Beef Stew"`,
`"url": "https://www.recipetineats.com/beef-stew/"`, `"recipeYield"` (a string such as
`"6 servings"`), `"recipeIngredient"` with exactly these three strings (JSON-escaped):

```
"1.2 kg / 2.4lb    chuck beef (, cut into 3.5 cm / 1.5\" cubes (Note 1))"
"1/2 tsp black pepper"
"3 tbsp olive oil (, divided)"
```

and a short `"recipeInstructions"` list of `{"@type": "HowToStep", "text": …}`. There is no
`recipeServings` field, so `servings` parses as `None`. The first string must match
`tests/acceptance/test_f33_scrape_lines.py`'s `LINES[0]` exactly, including the four spaces.

## Approach <!-- required -->

This is a small change in the client's boundary mapping, kept to the scrape path only.

- `src/mealie_manager/clients/mealie.py`:
  - Add a private helper `_scrape_line(raw: object) -> IngredientLine`. It returns
    `IngredientLine(None, raw.strip())` for a `str` and delegates to `_ingredient_line(raw)`
    otherwise. Its docstring cites ADR-017 / PRD 005 C1.
  - In `_scrape_preview`, map entries with `_scrape_line` instead of `_ingredient_line`. The
    usable-line filter (`food_name is not None or text`) already drops blank strings, because a
    stripped blank string has empty text.
  - `_ingredient_line` and `get_recipe` are not changed. The string branch goes in a scrape-only
    wrapper because the task puts "how recipe detail is read" out of scope, and changing the shared
    mapper would also change detail parsing.
- `tests/fakes/fake_mealie.py`: add the switch and the default plain-string reply described in
  Design.
- `tests/fakes/recorded/mealie_v2_8_0_test_scrape.json`: new fixture.
- `tests/unit/test_mealie_client_scrape.py`: new tests (see Test Plan). The existing tests keep
  passing unchanged: scripted replies use objects explicitly, and fake-backed tests only assert
  name, servings and counts.
- `tests/acceptance/test_f33_scrape_lines.py`: delete the two `@pytest.mark.skip` lines and nothing
  else.
- `factory/backlog/acceptance.toml`: set AT-034's `enabled = false` to `enabled = true`, as the other
  delivered M6 tasks (AT-035 to AT-040) did.

No new dependency, no migration and no `.github/` change.

## Slices <!-- required -->

1. **Client.** Add `_scrape_line` and use it in `_scrape_preview`. Add the unit tests for string,
   blank-string, mixed and still-unusable entries (scripted transport).
2. **Recorded reply.** Add `tests/fakes/recorded/mealie_v2_8_0_test_scrape.json` and the unit test
   that loads it with `Path(__file__).resolve().parents[2] / "tests/fakes/recorded/…"` (or relative
   to `tests/fakes`), serves it through an `httpx.MockTransport` and calls
   `MealieClient.test_scrape`.
3. **Fake.** Make plain strings the default in `FakeMealie._test_scrape`, add
   `scrape_object_entries`, and update the docstring. Add the fake-backed tests for both shapes and
   the check that recipe detail still serves objects.
4. **Acceptance.** Remove the two skip markers in `test_f33_scrape_lines.py` and set AT-034 to
   `enabled = true` in `factory/backlog/acceptance.toml`. Run AT-034 and AT-010,
   then `factory/validate all`, and fix any test that relied on the old object default (see Risks).

## Test Plan <!-- required -->

All new tests go in `tests/unit/test_mealie_client_scrape.py`. Test names are suggestions.

| Criterion | Test |
|---|---|
| 1, 4 | `test_scrape_reads_plain_string_lines_trimmed`: scripted reply with `["  2 onions ", {"food": {"name": "lentil"}, "note": "1 cup lentils"}, "salt"]` → `(IngredientLine(None, "2 onions"), IngredientLine("lentil", "1 cup lentils"), IngredientLine(None, "salt"))`. |
| 2 | `test_scrape_blank_string_lines_are_not_usable`: `["", "   ", "pepper"]` → only `IngredientLine(None, "pepper")`. Parametrize the failures test with `{"name": "x", "recipeIngredient": ["", "  "]}` → `MealieApiError`, "Mealie returned an error (200)". |
| 3 | Existing `test_scrape_posts_url_with_30s_timeout_and_returns_preview` and the `[{"note": ""}, 3]` / blank-name cases in `test_scrape_failures_raise_mealie_errors` keep passing unchanged. |
| 5 | `test_recipe_detail_still_reads_objects` (fake-backed): `add_recipe` then `get_recipe` gives the same lines as today. Existing `test_imported_recipe_has_org_url` also covers this. |
| 6 | `test_recorded_v2_8_0_reply_parses_to_three_lines`: load the JSON, serve it from a `MockTransport` for `/api/recipes/test-scrape-url`, assert `name == "Beef Stew"`, `servings is None`, and `ingredients` equal to the three `IngredientLine(None, s)` for the strings in the file, so `len == 3`. |
| 7 | `test_fake_scrape_returns_plain_strings_by_default`: a raw `httpx.Client` post to the fake → every `recipeIngredient` entry is a `str`. `test_fake_recipe_detail_keeps_objects`: raw GET of `/api/recipes/{slug}` → entries are dicts. |
| 8 | `test_fake_object_entries_switch_still_parses`: the same `ScrapeResult` read with the switch off and on gives equal `ScrapePreview`s, and with the switch on the raw reply's entries are dicts. |
| 9 | AT-034: `tests/acceptance/test_f33_scrape_lines.py::test_f33_plain_string_lines_become_a_suggestion` and `::test_f33_a_page_with_only_blank_lines_is_still_dropped`. AT-010: `tests/acceptance/test_f06_web_suggestions.py` unchanged, now running on the fake's default plain strings. |
| 10 | `factory/validate all`. |

## Risks

- **Tests that relied on the fake's object default.** Some integration tests may pass ingredient
  text with surrounding whitespace through `fake.pages`, or compare stored suggestion ingredient text
  exactly. String entries are trimmed and object `note`s are not, so text can differ. Mitigation:
  run the full suite after slice 3. Where a test really depends on object shape, set
  `fake.scrape_object_entries = True` in that test rather than changing the client. Do not weaken
  any acceptance assertion.
- **Ugly ingredient key for the first beef line.** `ingredient_key` reduces
  `1.2 kg / 2.4lb    chuck beef (, … (Note 1))` to something like `/ 2.4lb chuck beef )`, because of
  the nested parentheses and the second unit. AT-034 only asserts that "chuck beef" appears, which
  holds. Improving the parser is out of scope (C1 only requires the lines to be read). Build must
  not "fix" `domain/ingredients.py` in this task.
- **Recorded reply fidelity.** The fixture is written from the strings given at the intake
  checkpoint, not captured byte-for-byte from a live Mealie. ADR-017 accepts that it must be
  re-recorded on a Mealie version bump.
- **`test_mealie_wire_names_stay_in_the_client`.** It scans `src/` only, so the fixture JSON under
  `tests/` does not trip it.

## Decisions

- The string branch lives in a scrape-only `_scrape_line` wrapper, and `_ingredient_line` (used by recipe detail) is unchanged. The task puts "how recipe detail is read" out of scope.
- Only string entries are trimmed. Object entries keep today's text exactly, because the task says objects are "read as today".
- The fake's switch is a public attribute `scrape_object_entries: bool = False` on `FakeMealie`. It matches the fake's existing attribute-style helpers (`pages`) and needs no constructor change.
- The recorded fixture is hand-written in schema.org shape (`@context`, `@type`, `name`, `url`, `recipeYield`, `recipeIngredient`, `recipeInstructions`) with no `recipeServings`. That is what Mealie's scraper output looks like, and no live capture is available to the factory.
- The first recorded ingredient string matches AT-034's `LINES[0]` byte for byte, so the fixture and the acceptance test describe the same reply.
