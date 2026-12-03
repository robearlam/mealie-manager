# Task Plan — T060: Parse imported ingredients

Task: T060
Run: RUN-2026-12-03-T060-PLAN
Date: 2026-12-03
Base commit: a8600b3

## Goal

Every recipe the app imports, whether approved or auto-imported from an allowed site, has its
ingredient lines parsed by Mealie's NLP parser and saved back to the recipe in Mealie. Missing foods
and units are created once. A parse failure never fails, blocks or repeats the import: the
post-import message gains "; its ingredients weren't parsed" (PRD 007 C4, ADR-021).

## Acceptance Criteria

PRD acceptance test turned on: **AT-054** (`tests/acceptance/test_f53_parse_ingredients.py`, five
tests). It extends the behaviour of AT-011 and AT-012. AT-048 must keep passing.

1. AT-054 passes. The only edits to that file are removing the five skip markers and the then unused
   `import pytest`. `factory/backlog/acceptance.toml` sets AT-054 to `enabled = true`.
2. After Approve, the finishing Approve of a pending read-back, or an auto-import, each line with
   non-blank text and no food is sent to `POST /api/parser/ingredients` with `"parser": "nlp"`, in
   one call, in recipe order.
3. A line with a parsed food is saved with the parsed quantity, unit (or none), food (`id` and
   `name`) and note. A line with no parsed food is saved with its original text as the note, no
   unit, no food and quantity 0.
4. A food or unit that arrives from the parser with an id is used as is. Otherwise it is matched by
   name, ignoring case, against Mealie's list, and created only if missing, once even when several
   lines of one recipe name it.
5. The update is one `PATCH /api/recipes/{slug}` whose body has exactly the keys `recipeIngredient`
   and `settings`. The list has the same length and order. Each entry keeps `referenceId`, `title`
   and its other fields; `originalText` is set to the old note when it was empty. Blank lines and
   lines that already had a food are sent back unchanged. `settings` is the object as just read with
   only `disableAmount` changed, to false.
6. A recipe with no line to parse causes no parser, food, unit or update call.
7. Any `MealieError` (including auth and unreachable, and an unexpected reply shape or a parser
   reply of the wrong length) from the parser, a food or unit call, or the save leaves the recipe
   imported with its lines unchanged, is not retried, and never calls `create_from_url` again. One
   warning is logged with the error class name only (no message, URL, title or traceback). The
   recipe is still cached and placed.
8. On failure, whichever post-import message applies (placed, "has changed", no-repeat, unplaced,
   not placed) ends with `; its ingredients weren't parsed`. For an auto-import that message goes
   into the run notes even when the recipe was placed. A successful auto-import adds no note.
9. After a successful save the recipe is read again; that detail is cached (its `date_updated`
   equals the one in Mealie's list, so the next library refresh does not re-read it) and used for
   placement. If only that read fails, the earlier detail is used and no suffix is added.
10. No SQLite write transaction is open during any parser, food, unit or update call.
11. Every new `MealieClient` method has a `FakeMealie` handler and a contract test; contract tests
    delete the recipes, foods and units they create.
12. All other active tests pass unchanged, and `factory/validate all` passes.

## Design

No new page, route, form field, `data-testid`, style or database change. The suffix appears in the
existing `suggestion-status` and `discovery-status` texts.

### Domain types (`domain/models.py`, frozen slotted dataclasses)

```python
class NamedRef:          # a Mealie food or unit
    name: str
    id: str | None = None

class ParsedIngredient:  # one parser result
    quantity: float
    unit: NamedRef | None
    food: NamedRef | None
    note: str

class IngredientUpdate:  # one line to rewrite
    index: int           # position in recipeIngredient
    text: str            # RecipeDetail.ingredients[index].text as parsed
    parsed: ParsedIngredient
```

### Integration contract (`clients/mealie.py`, all raw JSON stays here)

| Method | Calls | Notes |
|---|---|---|
| `parse_ingredients(lines: Sequence[str]) -> tuple[ParsedIngredient, ...]` | `POST api/parser/ingredients` `{"parser": "nlp", "ingredients": [...]}` | 30 s, once |
| `list_foods() -> tuple[NamedRef, ...]` / `list_units()` | `GET api/foods` / `api/units`, `perPage=-1` | normal GET (10 s, one retry) |
| `create_food(name: str) -> NamedRef` / `create_unit(name)` | `POST api/foods` / `api/units` `{"name": name}` | 30 s, once |
| `save_parsed_ingredients(slug: str, updates: Sequence[IngredientUpdate]) -> None` | `GET api/recipes/{slug}`, then `PATCH api/recipes/{slug}` | PATCH 30 s, once |

Reply mapping:

- Parser reply: a JSON array, same length as the request, of `{"ingredient": {"quantity", "unit",
  "food", "note"}}`. `quantity` null or missing gives 0; a bool, non-number or non-finite value is
  an error. `unit`/`food` null, or with a blank or missing `name`, gives None; `id` is optional.
  `note` that is not a string gives "". Anything else of the wrong shape raises `MealieApiError`.
- Food and unit lists: `{"items": [{"id", "name"}]}`; `items` not a list is `MealieApiError`;
  entries without a non-empty string id and name are skipped.
- Create reply: an object with non-empty `id` and `name`, else `MealieApiError`. Do not use
  `_post_json` here (it turns bad replies into `{}`).
- `save_parsed_ingredients`: `recipeIngredient` must be a list and `settings` an object. For each
  update, the entry at `index` must exist, be an object, have no food name, and
  `_ingredient_line(entry).text` must equal `update.text`; otherwise `MealieApiError` and no PATCH.
  Then, on a copy of the entry:
  - if `originalText` is empty, set it to the old `note` (the old line text if `note` is empty too);
  - with `parsed.food`: set `quantity`, `unit` (`{"id", "name"}` or null), `food` (`{"id",
    "name"}`), `note` (the parsed note);
  - without: `note` = `update.text`, `unit` = null, `food` = null, `quantity` = 0.
  - Every other key, and every entry without an update, is sent back as read.
- Transport errors become `MealieUnreachableError`, and statuses go through `_check_status`. Add a
  `_patch` helper beside `_post`.

## Approach

**`services/ingredient_parsing.py` (new).**

```python
@dataclass(frozen=True, slots=True)
class ParseOutcome:
    detail: RecipeDetail  # what to cache
    failed: bool

def parse_imported(client: MealieClient, detail: RecipeDetail) -> ParseOutcome
```

1. Targets are `(index, text)` for each `detail.ingredients` entry with `food_name is None` and
   `text.strip()`. No targets: return `ParseOutcome(detail, False)` with no calls.
2. Inside one `try ... except MealieError`: `parse_ingredients`; resolve each food and unit; build
   one `IngredientUpdate` per target; `save_parsed_ingredients(detail.slug, updates)`. On error log
   `"Ingredient parsing failed: error=%s", type(exc).__name__` and return
   `ParseOutcome(detail, True)`.
3. Resolving: a ref with an id is kept. Otherwise look up `name.strip().casefold()` in a dict built
   from the list call (made lazily, at most once per kind per recipe); use Mealie's ref (its id and
   spelling). If missing, create with the stripped name and add the result to the dict. A line with
   no food resolves and creates nothing, including its unit.
4. After the save, `get_recipe(detail.slug)` in its own `try`; on `MealieError` return the earlier
   detail with `failed=False` (log the error class only).

It takes only the client: no session, so it cannot write to SQLite.

**`services/suggestion.py`.**

- `_import_and_apply`: after `_read_back` succeeds, call `parse_imported`, then
  `library.add(outcome.detail)`, `finish_import`, commit, `_apply` as today. If `outcome.failed`,
  append the suffix to `applied.message`.
- `ReviewResult` gains `unparsed: bool = False` (defaulted, so existing constructions stand).
- `_auto_import`: append `result.message` to `run.notes` when `recipe_id is None or
  result.unparsed`; separately, reload when `recipe_id is not None and key is not None`.
- `SuggestionService.__init__` and all existing public signatures are unchanged.
- Update the module docstring to mention that imports are parsed.

**`messages.py`:** `SUGGESTION_NOT_PARSED = "; its ingredients weren't parsed"` (ASCII apostrophe).

**`tests/fakes/fake_mealie.py`.**

- Routes: `POST /api/parser/ingredients`, `GET`/`POST /api/foods`, `GET`/`POST /api/units`, and
  `PATCH /api/recipes/{slug}` (matched in `handle` like the detail GET).
- Helpers per the AT-054 docstring: `parse_as(line, *, quantity, unit, food, note)` (unit and food
  are names; replies carry no ids), `fail_parser()`, `food_names` and `unit_names` (properties, in
  creation order), `add_food(name)`, `ingredient_lines(recipe)` returning objects with `quantity`,
  `unit` (name or None), `food` (name or None), `note`. Add `fail_request(method, path,
  status=500)` for the other failure cases; `fail_parser` uses it.
- Default parser result: quantity 0, no unit, no food, note = the line.
- `FakeRecipe` gains `entries: list[dict[str, object]] | None = None` and `settings: dict` (default
  includes `disableAmount: True` plus a few others such as `public`, `locked`, `showNutrition`).
  `_create_from_url` fills `entries` with real-shaped lines (`referenceId`, `title` None, `quantity`
  0, `unit` None, `food` None, `note`, `display`, `originalText` ""). The detail GET returns
  `entries` when set, otherwise exactly today's shape (`tests/unit/test_fake_mealie.py` asserts that
  dict exactly), and adds `settings`.
- `PATCH` stores `entries` and `settings` from the body and bumps `date_updated` (same counter as
  `update_recipe`). It leaves `recipe.ingredients` as the original texts. A patch key other than
  those two raises `UnexpectedRequestError`. `update_recipe(ingredients=...)` clears `entries`.
- `writes` excludes the parser call, as it does test-scrape (it changes nothing in Mealie).
- Update the module docstring.

**Existing stubs checked (carry-forward).** No existing signature changes. The transports in
`tests/acceptance/test_f33`, `f38`, `f40`, `f44`, `f47` and `f48` pass unlisted paths to
`FakeMealie`, so the new routes reach it. `test_f47`'s stub also times out `PATCH
/api/recipes/beef-stew`, but only while `timing_out` is set, when the read-back fails first and no
parse runs. The `MealieClient` subclasses in `tests/integration/test_suggestion_service.py` override
only existing methods. The default parser finds no food, so ingredient keys of imported recipes do
not change in existing tests.

## Slices

1. Domain dataclasses, the new client methods, `FakeMealie` routes and helpers, with unit tests.
2. Contract tests and the `foods`/`units` cleanup in `tests/contract/conftest.py`.
3. `services/ingredient_parsing.py` with its integration tests.
4. Wire into `services/suggestion.py` and `messages.py`, with integration tests.
5. Enable AT-054 and update `acceptance.toml`; run `factory/validate all`.

## Test Plan

| Criteria | Tests |
|---|---|
| 1, 2, 3, 8 | `tests/acceptance/test_f53_parse_ingredients.py` (all five) |
| 2, 5, 11 | new `tests/unit/test_mealie_client_parsing.py`: request paths, bodies and 30 s timeouts; reply mapping; wrong length and bad shapes raise `MealieApiError`; POST/PATCH not retried; PATCH body has only the two keys; `referenceId`, `title`, other fields and other settings kept; empty `originalText` filled, non-empty kept; blank and already-food lines unchanged; changed line at an index sends no PATCH |
| 11 | same file or `test_fake_mealie.py`: new fake routes; parser is not a write; PATCH bumps `date_updated` |
| 4, 6, 7, 9 | new `tests/integration/test_ingredient_parsing.py` (real client on `FakeMealie`): existing id used with no list call; case-insensitive match; one create for two lines naming one food or unit; no targets means no requests; failure at each of parser, food list, food create, unit create, PATCH (500), plus 401 and unreachable, returns `failed` with the recipe unchanged; log holds the class name and not the message; only the second read failing gives the earlier detail and `failed=False` |
| 7, 8, 9 | `tests/integration/test_suggestion_service.py`: approve with parse failure keeps one `create/url` call and adds the suffix to a non-placed message too; finishing Approve after a failed read-back parses; auto-import not placed plus parse failure gives one note with the suffix; successful placed auto-import gives no note; cached `date_updated` equals the fake's and a following `library.refresh()` makes no detail GET for it |
| 10 | extend `test_no_write_transaction_is_open_during_network_calls` (or add a sibling) so the client subclass checks the lock in `parse_ingredients`, `list_foods`, `create_food`, `save_parsed_ingredients`; script a food so those run |
| 11 | new `tests/contract/test_mealie_parsing.py` (see below) |
| 12 | `factory/validate all`; AT-048 and others unedited |

Contract tests (Mealie v2.8.0; skip without `MEALIE_TEST_URL`):

- `parse_ingredients` on two lines returns two results, with a food for `2 cups flour`. The parser
  may create nothing, so assert food and unit lists are unchanged by the call.
- `create_food`/`list_foods` and `create_unit`/`list_units` round trip with uuid-suffixed names.
- `save_parsed_ingredients`: create the recipe with `POST /api/recipes` and the existing
  full-recipe `PUT` approach, with a section `title` on one line; save one food line and one
  no-food line; then check through raw HTTP the quantity, unit, food and note, kept `referenceId`,
  `title` and `originalText`, `disableAmount` false with the other settings equal, and name and
  servings unchanged; and `get_recipe(slug).date_updated` equals the `list_recipes` entry's.
- In `conftest.py`, add `"foods": ("/api/foods", "id")` and `"units": ("/api/units", "id")` to
  `_COLLECTIONS` after `recipes`, so only what the test created is deleted, after the recipes that
  use it.

## Risks

- **Unverified paths and payloads.** Contract tests win over ADR-021; correct client and fake
  together. They usually run only in CI, so state in the build report whether they ran.
- **Partial PATCH.** `tests/contract/test_mealie_recipes.py` records that Mealie v2.8 answered a
  partial PATCH with 500. Sending `settings` may avoid this, but it is unproven. If the contract
  test shows a 500, the fallback is to PATCH the recipe as just read with only `recipeIngredient`
  and `settings.disableAmount` changed; record that as a deviation from ADR-021 in the build report
  and adjust criterion 5's tests. Because parse failures are silent apart from the suffix, this
  contract test is the only guard.
- **Per-line flags.** Real Mealie may also carry `isFood` or `disableAmount` on each line. They are
  sent back as read unless the contract test shows parsed values do not persist.
- **Parser mistakes** become foods and units in the user's Mealie (accepted by ADR-021).
- **Slower imports:** several more calls per recipe, inside the plan run for auto-imports.
- `services/suggestion.py` is already long; keep the new logic in `ingredient_parsing.py` and keep
  `_import_and_apply` under about 40 lines.

## Decisions

- `save_parsed_ingredients` takes `IngredientUpdate(index, text, parsed)` rather than a full list —
  the client keeps the raw lines, and the service names only the lines it parsed.
- If a line to rewrite has changed or gained a food between the read and the save, the save is
  refused as a parse failure — it avoids overwriting an edit made in Mealie meanwhile.
- The text sent to the parser is the line text `get_recipe` already maps (note, then display, then
  original text) — one rule for line text, and imports store it in the note.
- A line with no food creates no unit — ADR-021 saves it with no unit, so one would be orphaned.
- The suffix flag is `ReviewResult.unparsed` — the auto-import path must know to add a note even
  when the recipe was placed, without matching message text.
- Later suggestions in the same run still score the auto-imported recipe by its preview names
  (`_Run.resolved`) — the T056 decision stands; new Mealie food keys have no labels yet.
- Run notes are still dropped when a later Mealie outage or auth error stops the run, as other
  import notes are today — changing run status handling is out of scope.
- The fake returns today's detail shape for `add_recipe` recipes and the full line shape only for
  imported or patched ones — an existing unit test asserts the old dict exactly.
- Contract recipes are set up with the existing full-recipe `PUT`, not a notes-only `PATCH` — real
  v2.8 is recorded as rejecting a partial PATCH, and setup is not what is under test.
