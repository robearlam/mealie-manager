# ADR-011: One AI provider, app-chosen model, and AI classification

## Status

Accepted (RUN-2026-12-01-PROJECT-ARCHREV); the "Chosen model" rules (`PREFERRED_MODELS`,
`pick_model`, the lazy pick when `chosen_model IS NULL`, the 404 message, and "app-chosen model") are
superseded by ADR-014. A `NULL` model now means AI features are off until the user chooses one.
The ingredient batch size, cut-off handling and failure flag are amended by ADR-016.
ADR-020 adds the dish-name label, its classifier method and table.
ADR-029 adds recipe levels to the recipe request and its result; ADR-031 adds a third port.

Amends ADR-004 (tables `app_settings`, `llm_providers`, `recipe_cache`; "Nothing else secret is
stored"), ADR-007 (adapter protocol, default models, "active" LLM, "No LLM text ever reaches ... the
DB except URLs") and ADR-005 (Mealie client carries tags and categories). Where they conflict, this
ADR wins. Those ADRs stay Accepted for everything not named here.

## Context

PRD 003 (C3, C4, C7, C8, N1, N2) replaces "several providers, one active, editable model" with one
linked provider and a model the app picks. It adds LLM classification of recipes (meal fit) and
ingredient keys (canonical name, perishable), cached in the database, and it lets the app store those
labels. Classification must never block planning and must go through the adapter layer only.

## Decision

**One provider.** At most one row in `llm_providers`. `services/providers.py` refuses `link` while a
row exists (the UI never offers it; the service enforces it). `app_settings.active_provider` is
dropped, along with "Make active" and `POST /settings/providers/active`.

**Chosen model.** `llm_providers.model` is dropped and `llm_providers.chosen_model` (nullable
string) is added. `NULL` means "pick on first use" (the upgrade case).

- `config.py` holds `PREFERRED_MODELS: dict[str, tuple[str, ...]]`: 2 to 4 entries per provider,
  lightest first, all with web search. It replaces the default-model constants of ADR-007. The real
  names are set by the delivering task and confirmed by the live smoke test; they are a build-time
  constant, never a UI field. `create_app(...)` accepts an override so tests can use `[m1, m2]`.
- `pick_model(preferred, available) -> str | None` is a pure function (first preferred entry that
  appears in `available`). Test and Save call the adapter's `list_models()` and then `pick_model`.
  `None` gives "None of the models Mealie Manager uses are available to this <Provider> key", and
  Save stores nothing.
- The first plan operation after the upgrade with `chosen_model IS NULL` calls the same pick and
  stores the result. If that fails, the plan is still produced from the library and the existing
  provider-error notice is shown.

**Adapter layer** (`clients/llm/`). The adapter classes are built as `(api_key, model | None)`.

- `RecipeUrlFinder` gains `list_models() -> list[str]`; `check_key` is implemented on top of it and
  keeps its errors and messages. Web search uses `chosen_model`.
- New port `RecipeClassifier` in `clients/llm/base.py`, beside `RecipeUrlFinder`, implemented by the
  same adapter classes (no web-search tool for classification):
  - `classify_recipes(recipes: Sequence[RecipeToClassify]) -> dict[str, frozenset[Meal]]`;
  - `classify_ingredients(keys: Sequence[str]) -> dict[str, IngredientLabel]`.

  `RecipeToClassify` is `(id, name, ingredient_keys)`. The stored ingredient keys stand in for
  ingredient lines, so there is no new recipe_cache column for them.
- Parsing is strict and in `base.py`, one function per call. Only the expected labels are kept:
  meals must be in {breakfast, lunch, dinner}; canonical names are normalised (trimmed, lower-case,
  at most 80 characters, no control characters); `perishable` must be a JSON boolean. Unknown ids or
  keys, wrong types and any other field are dropped, and a dropped entry means "unclassified". A
  reply that is not parseable raises `LlmUnavailableError`. Recipe text in a reply is never stored.
- A 404 from a provider on a request that names the model raises the new
  `LlmModelNotFoundError(provider_name, model)`, a subclass of `LlmError`, with the message
  "<Provider> doesn't offer the model Mealie Manager uses (<model>)". Other statuses keep
  "<Provider> returned an error (<status>)".
- Timeout is the existing 60 s per request.

**Classification service** (`services/classification.py`). Called by `planning` on generate and
regenerate, and by `suggestion` before placement, only when a provider is linked.

1. Load cached labels. A recipe needs classification when it has no row or its row's
   `source_updated` differs from the recipe's Mealie `date_updated`. An ingredient key needs it when
   it has no row.
2. Send the missing items in batches of at most 50 recipes or 200 keys, one request per batch.
3. Upsert only parsed labels. A failed batch stores nothing for its items and sets the result's
   `failed` flag. Cached items are never re-requested.
4. Return `ClassificationResult(labels, failed)`. Planning proceeds with whatever is classified.

With no provider linked the service returns empty labels without reading the cache (the cache is
kept but unused). A failure sets `plans.classification_failed`, and the plan page shows "Couldn't
classify some recipes with <Provider>; they can fill any meal for now." (`data-testid`
`classify-notice`). Regenerate recomputes the flag.

**Data** (one new Alembic revision, `0007_classification_single_provider.py`, using batch mode for
the SQLite column drops):

| Table / column | Change |
|---|---|
| `recipe_classifications` | new: `mealie_id` PK (no FK, rows for recipes missing from Mealie are purged on library refresh), `meal_fit` JSON list, `source_updated` string (the recipe's Mealie `date_updated` when classified), `classified_at` |
| `ingredient_classifications` | new: `key` PK (normalised ingredient key), `canonical_name`, `perishable` bool, `classified_at` |
| `recipe_cache.tags` | new JSON list of lower-cased tag and category names, merged |
| `plans.classification_failed` | new bool, default false |
| `llm_providers.model` | dropped; `chosen_model` added |
| `app_settings.active_provider` | dropped |

The upgrade keeps the row for the old `active_provider` (and a lone row when none was active),
deletes all other `llm_providers` rows, and sets `chosen_model` to `NULL`. The migration test
upgrades a database built at revision 0006 with two providers and asserts that result, then the
usual no-autogenerate-diff check.

**Mealie client** (ADR-005 amendment). `domain.models.Recipe` gains `tags: frozenset[str]`
(lower-cased names of Mealie tags and categories together). `MealieClient.list_recipes` and
`get_recipe` read `tags` and `categories` (camelCase stays inside the client); `FakeMealie` models
both. The library service stores them in `recipe_cache.tags`. A tag edit changes Mealie's
`dateUpdated`, so the existing refresh picks it up.

**What the app stores from an LLM** (ADR-007 amendment): URLs, the labels above, and
`chosen_model`. Canonical names are used for matching and for the shared chips only, never as recipe
text. Nothing classification-related is written to Mealie. Mealie writes stay as listed in the
design standard.

**Testing.** `tests/fakes/fake_llm.py` keeps `FakeUrlFinder` and gains `FakeClassifier` (scripted
meal fits and ingredient labels, a request log for the batching tests, an error switch, a hostile
reply switch) and a models list that includes the first preferred model by default. Adapter tests
(`respx`) cover `list_models`, the classification calls, the 404 mapping and hostile replies. The
smoke test per provider adds one `list_models` and one classification request.

## Consequences

- Planning with no provider is unchanged: no reads of the cache, no calls.
- The classification cache is shared across providers and models. Re-linking a different provider
  reuses it; this is accepted for a single-user app.
- Ingredient lines are approximated by stored keys, so classification may see slightly less text than
  Mealie holds. Acceptable for meal fit and canonical names; revisit if real use shows misses.
- The ingredient and recipe caches have no TTL; a recipe changes only through Mealie's updated time.
- Deleting non-active provider keys on upgrade is destructive but stated in the PRD.

## Alternatives Considered

- **Keep `model` and add nothing:** needs a second column meaning "user text" vs "app choice"; the PRD
  drops it.
- **A separate classifier class per provider:** doubles SDK client setup; one adapter implementing
  two small ports is simpler.
- **Store classifications on `recipe_cache`:** the cache row is rewritten on refresh and mixes Mealie
  data with LLM labels; separate tables keep the Mealie copy pure and let the cache survive provider
  removal.
- **Add an `ingredient_lines` column to `recipe_cache`:** more fidelity, but forces a re-fetch of all
  recipe details on upgrade. Not needed by the PRD.
- **Resolve the model on every request:** an extra network call per plan for no gain over storing it.
