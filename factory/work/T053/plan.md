# T053 — Preview servings and ingredient names: plan

Run: RUN-2026-12-03-T053-PLAN

## Goal

Web suggestion cards show servings and clean ingredient names from what real Mealie v2.8 sends:
servings from `recipeYield` when there is no usable `recipeServings`, and free-text ingredient lines
without bracketed notes or a second `/` measure (PRD 006 C1 and C5, ADR-019).

## Acceptance Criteria

1. AT-041 (`tests/acceptance/test_f40_preview_servings.py`) is enabled and passes: the recorded
   reply shows `Serves 6`; `["4", "4 servings"]` and `"Serves 4-6"` show `Serves 4`;
   `"12 cookies"` shows `Serves 12`; `"a big pot"` shows no `suggestion-servings`.
2. AT-045 (`tests/acceptance/test_f44_clean_ingredient_names.py`) is enabled and passes: the card
   ingredients are exactly `black pepper`, `chuck beef`, `olive oil`;
   `500 g / 1 lb chicken thighs` gives `chicken thighs`; a page with only blank lines is dropped.
3. `MealieClient.test_scrape` on `tests/fakes/recorded/mealie_v2_8_0_test_scrape.json` returns
   `servings == 6`.
4. Preview servings rules:
   - a usable `recipeServings` (a number of 1 or more after rounding down) wins over `recipeYield`;
   - missing or 0 `recipeServings` falls back to `recipeYield`;
   - a string gives its first whole number (`"4.5"` gives 4);
   - a list gives the first whole number of its first string entry that holds one;
   - another type, no number, or 0 gives none.
5. Ingredient text rules (free-text lines only; lines with a food name are unchanged):
   - bracket pairs are removed innermost first until none is left;
   - an unmatched bracket removes nothing after it;
   - after a leading quantity and unit, one directly following `/ <quantity> [unit or "]` is removed,
     including when the first unit touches the slash (`500 g/1 lb`);
   - other slashes stay (`1/2`, `and/or`, a second alternative, `can/tin`).
6. `FakeMealie`'s test-scrape sends `recipeYield` (omitted when servings is None) and never
   `recipeServings`.
7. `get_recipe`, `list_recipes`, cached keys, stored suggestions and
   `tests/acceptance/test_f33_scrape_lines.py` are unchanged; the f33 tests still pass.
8. `factory/validate all` passes.

PRD acceptance tests: AT-041, AT-045 (AT-045 supersedes AT-034).

## Design

No UI, route or data model change, and no new `MealieClient` method. The existing template already
renders `Serves N` and one `<span>` per ingredient. The task names no mockup.

### Preview servings (`clients/mealie.py`)

Add a helper beside `_servings`, for example `_yield_servings(value: object) -> int | None`:

- candidates: `[value]` if it is a `str`; the `str` entries if it is a `list`; otherwise none;
- take the first candidate matching `[0-9]+`, and its first match;
- return that integer if it is at least 1, else None. The first candidate with a number decides,
  so `["0", "4"]` gives None;
- a digit run longer than 6 characters gives None (see Decisions).

In `_scrape_preview` only:

```python
servings=_servings(body.get("recipeServings")) or _yield_servings(body.get("recipeYield")),
```

### Ingredient text (`domain/ingredients.py`)

- `_PARENTHETICAL` becomes innermost-only, `\([^()]*\)`. Apply it with `subn` (replacement `" "`)
  until the count is 0.
- Build the patterns from shared pieces:
  - `_RANGE`: `_NUMBER` with the optional dash and second `_NUMBER` (the body of today's `_QUANTITY`);
  - `_UNIT_NAME`: `(?:{_UNITS})(?:es|s)?\.?`;
  - `_UNIT_END`: `(?=\s|$|/\s*{_NUMBER})`, so a `/` ends a unit only when a quantity follows it;
  - `_UNIT`: `^\s*{_UNIT_NAME}{_UNIT_END}\s*`;
  - `_SECOND_MEASURE`: `^/\s*{_RANGE}(?:\s*(?:{_UNIT_NAME}{_UNIT_END}|")|(?=\s|$))\s*`.
- In `ingredient_key`, use `subn` for the quantity and unit. Apply `_SECOND_MEASURE` once, only when
  both matched, and before `_OF`. `_OF` still runs whenever a unit matched. Then collapse spaces as
  today.
- Do not add units to `_UNITS`.

### Fake (`tests/fakes/fake_mealie.py`)

In `_test_scrape`, drop `recipeServings` from the body. Add
`"recipeYield": f"{page.servings} servings"` only when `page.servings is not None`. Update the
module docstring to say so. `_list_recipes`, `_get_recipe` and `_create_from_url` do not change.

## Approach

Two independent, local changes at the existing seams: preview mapping in the client (ADR-005, raw
JSON stays there) and key normalisation in the pure domain function that both the library and the
previews already use. No new dependency.

Files:

- `src/mealie_manager/clients/mealie.py`
- `src/mealie_manager/domain/ingredients.py`
- `tests/fakes/fake_mealie.py`
- `tests/unit/test_mealie_client_scrape.py`, `tests/unit/test_ingredients.py`,
  `tests/unit/test_fake_mealie.py`
- `tests/acceptance/test_f40_preview_servings.py`, `test_f44_clean_ingredient_names.py` (remove the
  `skip` markers only)

## Slices

1. Preview servings and the fake together: helper, `_scrape_preview`, `FakeMealie._test_scrape`,
   unit tests, then remove the two skip markers in `test_f40`.
2. Ingredient text: patterns and `ingredient_key`, unit tests, then remove the three skip markers in
   `test_f44`.
3. `factory/validate all`.

## Test Plan

| Criterion | Tests |
|---|---|
| 1 | `test_f40_preview_servings.py` |
| 2 | `test_f44_clean_ingredient_names.py` |
| 3 | `test_mealie_client_scrape.py`: in `test_recorded_v2_8_0_reply_parses_to_three_lines`, change `preview.servings is None` to `== 6` |
| 4 | `test_mealie_client_scrape.py`, parametrised over scripted bodies (below) |
| 5 | `test_ingredients.py`, parametrised (below) |
| 6 | `test_fake_mealie.py` (the fake's own tests): raw reply with servings 4 has `recipeYield == "4 servings"` and no `recipeServings`; with servings None it has neither key |
| 7 | existing `test_get_recipe_servings_accepts_mealie_floats`, library tests and `test_f33`, unedited; one new case: `IngredientLine("Beef (chuck)", ...)` keeps `beef (chuck)` |
| 8 | `factory/validate all` |

Servings cases (`recipeServings`, `recipeYield` → servings):

- absent, `["4", "4 servings"]` → 4
- absent, `["a pot", "6 servings"]` → 6
- absent, `"4.5"` → 4
- absent, `"0 servings"` → None; absent, `["0", "4"]` → None
- absent, `4` → None; `{"value": 4}` → None; `[4]` → None; `[]` → None; `"a big pot"` → None
- absent, `"1234567 servings"` → None
- `0.0`, `"6 servings"` → 6
- `2.0`, `"6 servings"` → 2

Ingredient cases (line → key):

- `chuck beef (, cut into cubes (Note 1))` → `chuck beef`
- `onion (a (b (c))) chopped` → `onion chopped`
- `2 onions (chopped` → `onions (chopped`
- `chuck beef (see (note 1)` → `chuck beef (see`
- `100 g / 1.5" ginger` → `ginger`
- `1.2 kg / 2.4lb    chuck beef` → `chuck beef`
- `500 g/1 lb chicken thighs` → `chicken thighs`
- `1 cup / 240 ml of milk` → `milk`
- `500 g / 2 large onions` → `large onions`
- `1 cup / 1-2 oz / 30 ml milk` → `/ 30 ml milk`
- `1/2 tsp black pepper` → `black pepper`
- `2 cups and/or stock` → `and/or stock`
- `can/tin tomatoes` → `can/tin tomatoes`
- `1 cup half / half` → `half / half`

Existing assertions to keep: `test_scrape_writes_nothing` still expects servings 4 (now through
`recipeYield`). Add `recipeYield` to the names in `test_mealie_wire_names_stay_in_the_client`.

No contract test is needed: no new client method, and real Mealie cannot scrape the local fixture
pages on the happy path (ADR-017); the recorded reply stands for the real shape.

## Risks

- The fake's preview no longer sends `recipeServings`. Tests that depend on preview servings (for
  example `test_suggestion_saving_routes.py`) rely on the new parsing, so slice 1 lands both at once.
- The `_UNIT` change also applies to library recipes read from now on. The slash end is limited to
  "followed by a quantity" to avoid altering other lines.
- Unchanged library recipes keep old cached names until edited in Mealie (accepted in ADR-019), so a
  new preview name may not match an old cached one until then.
- `recipeYield` such as `"12 cookies"` is read as 12 servings. This is what PRD C1 asks for.
- Units outside the existing list (`cm`, `fl oz`) are not handled, so such lines may keep part of a
  measure. Other unit parsing is out of scope.

## Decisions

- Only string entries of a `recipeYield` list are read, and the first one holding a number decides,
  even if it is 0 — the ADR names a string or list of strings, and "0 gives none".
- A `recipeYield` digit run longer than 6 characters gives no servings — page-controlled text must
  not overflow the SQLite integer or `int()` and break a plan run.
- The second measure is removed only when both a quantity and a unit were matched first — ADR-019
  says "after the first quantity and unit".
- A `/` ends a unit only when a quantity follows it — this covers `500 g/1 lb` without turning
  `can/tin tomatoes` into `/tin tomatoes`.
- A second quantity with no recognised unit or `"` must be followed by a space or the end of the
  line — otherwise an unknown unit would be left glued to the name.
- `FakeMealie` sends `recipeYield` as `"<n> servings"` with no switch for other shapes — it matches
  the recorded reply, and tests needing other shapes script their own reply.
- The existing recorded-reply assertion `servings is None` becomes `== 6` — the task requires it.
