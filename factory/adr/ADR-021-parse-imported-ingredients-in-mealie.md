# ADR-021: Imported recipes have their ingredients parsed in Mealie

Date: 2026-12-03

## Status

Accepted (RUN-2026-12-03-PROJECT-ARCHREV)

Amends ADR-005 (client methods, timeouts, fake), ADR-018 (import path) and the design standard's
list of Mealie writes.

## Context

PRD 007 C4. Mealie's create-from-URL stores each ingredient line as a note. After every import the
app is to run Mealie's NLP parser, create missing foods and units, and save the result. Parsing must
never block or repeat an import.

## Decision

**Client** (`clients/mealie.py`; paths and payloads to be confirmed against v2.8.0 by the contract
tests, which win over this table).

| Method | Mealie endpoint |
|---|---|
| `parse_ingredients(lines)` | `POST /api/parser/ingredients` (`{"parser": "nlp", "ingredients": [...]}`) |
| `list_foods()` / `create_food(name)` | `GET /api/foods?perPage=-1` / `POST /api/foods` |
| `list_units()` / `create_unit(name)` | `GET /api/units?perPage=-1` / `POST /api/units` |
| `save_parsed_ingredients(slug, parsed)` | `GET /api/recipes/{slug}`, then one `PATCH /api/recipes/{slug}` |

Methods take and return domain dataclasses. Parser, create and update calls use the 30 s timeout and
are not retried. A reply of an unexpected shape, or a parser reply whose length differs from the
request, raises `MealieApiError`.

**The update** sends only `recipeIngredient` and `settings`.

- `recipeIngredient` is the full list as just read, same order and length. Each entry keeps its
  `referenceId`, `title` and other fields. `originalText` is set to the old note when it is empty.
- A parsed line with a food gets quantity, unit, food (`id` and `name`) and note.
- A line with no food found keeps its text as the note, with no unit or food and quantity 0.
- Blank lines and lines that already have a food are sent back unchanged.
- `settings` is the object as just read with `disableAmount` false. Mealie hides quantity, unit and
  food while it is true. All settings are sent, so none falls back to a default.

**Orchestration** (`services/ingredient_parsing.py`, called only from the one import path in
`services/suggestion.py`).

1. Runs after `get_recipe(imported_slug)` succeeds, before the recipe is cached and placed.
2. Parses the lines with no food and non-blank text. If there are none, nothing is called or written.
3. A food or unit with a Mealie id is used as is. Otherwise it is matched by name, case ignored,
   against Mealie's list, and created once if missing (also once within one recipe).
4. Saves, then reads the recipe again. That detail is cached and used for placement. If only this
   read fails, the earlier detail is used with no suffix; the next library refresh corrects the cache.
5. Any `MealieError` from steps 2 to 4, up to and including the save, including auth and outage, is
   a parse failure: it is logged (error class only), not retried, and the import carries on with the
   unparsed detail.

**Message.** A parse failure appends "; its ingredients weren't parsed" to whichever post-import
message applies. A successful auto-import stays silent; a failed parse adds that import's usual
message with the suffix to the run notes, even when the recipe was placed.

**No transaction** is open during these calls: the slug is committed first (ADR-018) and nothing is
written to SQLite until parsing is done (ADR-015).

**Fake and contract tests.** `FakeMealie` models the five parser, food and unit routes and the
recipe `PATCH`; its parser succeeds by default. Contract tests create their recipe with
`POST /api/recipes` plus a `PATCH` of notes (real Mealie will not import a local page), then check
parse, food and unit creation, the saved lines, the kept settings and fields, and that the detail's
updated time matches the recipe list's. They delete the foods and units they create.

## Consequences

- Approve and auto-import make several more Mealie calls and take longer.
- Parser mistakes become foods and units in the user's Mealie.
- A failed save may leave newly created foods or units behind; the recipe is unchanged.
- A crash between import and save leaves the recipe unparsed unless its read-back is still pending.
- Current-plan chips may differ from the suggestion card, as the new food keys have no AI label yet.

## Alternatives Considered

- **`PUT` the whole recipe:** more fields to lose.
- **Parse in the app or with the LLM:** the PRD asks for Mealie's parser, and the app stores no LLM
  text.
- **One parser call per line:** more calls for the same result.
- **Leave `disableAmount` as imported:** the parsed values would not show in Mealie.
