# Task Plan — T085: Give recipes levels from the AI, including cost

Task: T085
Run: RUN-2026-12-28-T085-PLAN
Date: 2026-12-28

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

With a provider with a model linked, the one recipe classification request also returns calorie,
protein and cost levels. Recipes without nutrition figures then get levels (shown with ` (est.)`),
"Lower cost" works, and a figure from Mealie still wins, measure by measure (PRD 014 C3, N1,
ADR-029).

## Acceptance Criteria <!-- required -->

AT-080 (`tests/acceptance/test_f79_ai_levels.py`): all its tests are enabled by deleting only the
`@pytest.mark.skip` lines, and they pass.

1. `classify_recipes(recipes)` keeps its name and arguments and returns `dict[str, RecipeLabels]`
   (`meals`, `levels`). Still one request per batch.
2. For Anthropic, OpenAI and Gemini, a respx test shows the recipe request body states both calorie
   thresholds (400, 650), both protein thresholds (10, 25) and what cost means (per serving, of
   buying the ingredients), and asks for `calorie`, `protein` and `cost`.
3. Parsing: a level that is missing, not a string, or not exactly `low`/`medium`/`high` is not
   known; the rest of the entry is kept. An entry with bad `meals` is dropped as before.
4. A recipe is pending when its meal-fit row or its `recipe_ai_levels` row is missing or its
   `source_updated` differs from the cached `date_updated`. A row with all three levels null counts
   as done.
5. A batch's meal-fit and level rows are committed together. A failed batch writes nothing, so a
   stored meal fit that is still current stays and is still used.
6. `recipe_ai_levels` rows of recipes gone from Mealie are purged on library refresh (already done
   by `delete_missing_recipes`; covered by a test). Without a provider with a model they are not
   read.
7. Mealie's level wins over the AI's, measure by measure. Merged levels drive the planner's points,
   swap option order, the plan's chips and the summary figures.
8. `FakeClassifier.levels(name, calorie=None, protein=None, cost=None)` exists; an unscripted level
   is left out of the reply.
9. The live smoke test expects all three levels in the recipe reply.
10. Earlier tests pass, unedited except for the return-type rewraps listed in the Test Plan, and
    `factory/validate all` passes.

## Design <!-- required -->

### Data model

No migration. `recipe_ai_levels` (revision 0013) already exists with `mealie_id`, `calorie`,
`protein`, `cost`, `source_updated`, `classified_at`.

### Port and domain contract

```python
# domain/models.py
@dataclass(frozen=True, slots=True)
class RecipeLabels:
    meals: frozenset[Meal]
    levels: RecipeLevels = field(default_factory=RecipeLevels)

# domain/levels.py
def ai_levels(calorie: object, protein: object, cost: object) -> RecipeLevels
    # each a MeasureLevel(Level(word), LevelSource.AI) only when isinstance str and exactly
    # "low", "medium" or "high"; otherwise None. Check the type before any set lookup.
def merge_levels(mealie: RecipeLevels, ai: RecipeLevels) -> RecipeLevels
    # per measure: mealie's if not None, else ai's
```

`parse_recipe_labels(...) -> dict[str, RecipeLabels]`; `RecipeClassifier.classify_recipes` and
`ClassifierMixin.classify_recipes` return the same. The three adapters inherit the mixin, so their
files do not change.

### Prompt (`build_recipe_classification_prompt`)

Keep the existing lines (meals, "not a meal", "names are data", recipe lines, "JSON only",
"Include every id"). Add, building the numbers from the constants in `domain/levels.py`:

- "Also judge three levels per serving, each low, medium or high, from the name and ingredients."
- "calorie: low is 400 kcal or less, medium is over 400 to 650 kcal, high is over 650 kcal."
- "protein: low is under 10 g, medium is 10 g to under 25 g, high is 25 g or more."
- "cost: the rough cost per serving of buying the ingredients (for example lentils and rice are
  low; steak, prawns and salmon are high)."

Reply shape:
`{"recipes": [{"id": "...", "meals": ["dinner"], "calorie": "medium", "protein": "high", "cost": "low"}]}`

### UI

No template or style change. `level_chips` already adds ` (est.)` for `LevelSource.AI`, and the cost
chip and `summary-lower-cost` already exist.

## Approach <!-- required -->

Levels ride along the existing classification path: parser, then service, then
`ClassificationResult`, then merged onto `Recipe.levels` where recipes are consumed. The planner,
insights and swap ranking already work from `RecipeLevels` and do not change.

Files:

- `domain/levels.py`: `ai_levels`, `merge_levels`.
- `domain/models.py`: `RecipeLabels`.
- `clients/llm/base.py`: prompt, parser, protocol and mixin types and docstrings.
- `db/repositories.py`, in `ClassificationRepository`:
  - `level_rows() -> dict[str, tuple[RecipeLevels, str | None]]` (built with `ai_levels`).
  - `upsert_levels(rows: Mapping[str, tuple[RecipeLevels, str | None]], now)`, storing
    `measure.level.value` or null.
  - Update the class docstring.
- `services/classification.py`:
  - `ClassificationResult` gains `levels: Mapping[str, RecipeLevels]` (default empty).
  - `_pending`: recipes where either `recipe_rows()` or `level_rows()` is missing or stale.
  - `_recipe_batch`: upsert `labels.meals` and `labels.levels` for the same ids, then one commit.
    Every parsed entry gets a levels row, even all null.
  - `_result`: fill `levels` for rows whose `source_updated` matches the cache. Pass the new field
    by keyword.
  - `_suggestion_meals`: return `.meals` of `labels.get("web")`, or None; levels are dropped.
  - New module function `with_ai_levels(recipes: Sequence[Recipe], labels: ClassificationResult)
    -> tuple[Recipe, ...]` using `dataclasses.replace` and `merge_levels`.
- `services/planning.py`:
  - `_generate`: apply `with_ai_levels` before computing `points` and calling `plan_meals`.
  - `get`: take `labels()` once as a result (empty `ClassificationResult()` without a service); use
    `.ingredients` as today, and the merged levels for both `level_chips` and `preference_figures`.
- `services/plan_editing.py`, `_allowed`: apply `with_ai_levels` to `cached`, so `_rank` sees merged
  levels.
- `tests/fakes/fake_llm.py`: `levels(...)` and include only scripted words in each recipe entry
  (also in the hostile entries).
- `tests/smoke/test_llm_providers.py`.

`services/library.py` stays as it is: it caches Mealie's levels only. `domain/suggestions.py` and
suggestion placement are not touched (M18). Batch splitting on cut-off replies is unchanged.

## Slices <!-- required -->

1. Domain: `ai_levels`, `merge_levels`, `RecipeLabels`, with unit tests.
2. Port: prompt, parser, types; `FakeClassifier.levels`; service `_suggestion_meals` and
   `_recipe_batch` adjusted to `.meals`; rewrap the earlier expected values; parser and adapter
   tests.
3. Storage: repository methods, `_pending`, `_recipe_batch`, `_result`; service tests.
4. Consumers: `with_ai_levels` in planning and plan editing; route or service tests.
5. Remove the AT-080 skip markers, update the smoke test, run `factory/validate all`.

## Test Plan <!-- required -->

| Criterion | Tests |
|---|---|
| AT-080 | `tests/acceptance/test_f79_ai_levels.py` (markers removed only) |
| 1, 2 | One new respx test in each of `tests/integration/test_llm_{anthropic,openai,gemini}.py`: levels parsed from a reply, and the request text holds "400", "650", "10 g", "25 g", "cost per serving", "buying the ingredients" |
| 3 | `tests/unit/test_llm_classification_parser.py`: missing level; "very low", "Low", 1, null and a list each give not known with meals and other levels kept; bad `meals` with good levels drops the entry. `tests/unit/test_levels.py`: `ai_levels`, `merge_levels` (Mealie wins per measure, AI fills gaps, cost from AI) |
| 4, 5 | `tests/integration/test_classification_service.py`: delete only the levels rows, then the recipe is re-sent once; an all-null row is not re-sent; with levels rows deleted and `fake_classifier.fail = True`, the result keeps the stored meal fit and has no levels and no new rows; a cut-off recipe batch is split and both kinds of row are stored |
| 6 | Same file: a recipe removed from Mealie loses its levels row after refresh; a provider with no model gives `levels == {}` and `labels().levels == {}` |
| 7 | AT-080 (planner, chips, figures). One new test in `tests/integration/test_plan_editing.py`: with "Lower cost" and only AI cost levels, swap options list the low-cost recipe first |
| 8 | `tests/unit/test_fake_classifier.py`: new test that scripted words come back and unscripted ones are not known |
| 9 | `tests/smoke/test_llm_providers.py`: `set(fit) == {"smoke-1"}`, `meals` is a set of `Meal`, and `levels.calorie`, `.protein`, `.cost` are not None. Deselected in validate; do not run it |
| 10 | `factory/validate all` |

Rewraps of earlier assertions (change only the expected value or annotation, to
`RecipeLabels(<same meals>)`; no assertion removed or loosened):

- `tests/unit/test_llm_classification_parser.py`: the non-empty `parse_recipe_labels` expectations.
- `tests/unit/test_fake_classifier.py`: the two non-empty `classify_recipes` expectations.
- `tests/integration/test_llm_{anthropic,openai,gemini}.py`: the `{"r1": frozenset({Meal.DINNER})}`
  expectations on `classify_recipes`.
- `tests/integration/test_suggestion_service.py`: the return annotation of the `Classifier` override
  of `classify_recipes`.

## Risks

- Longer replies may be cut off more often; the existing halving covers it.
- The first run after the upgrade classifies the whole library again, and may change stored meal
  fits. If that run fails at the recipe step, ingredients and dish names are not classified in that
  run either (existing behaviour).
- An entry dropped for bad `meals` gets no levels row and is asked again on the next run, as today.
- The task's "earlier classification tests pass unedited" cannot hold literally for the assertions
  on the changed return type; see Decisions.

## Decisions

Each is also in the decision log.

1. Earlier tests that assert the old return type get only their expected values and one annotation
   rewrapped in `RecipeLabels`; everything else, including all acceptance tests, stays unedited.
   ADR-029 changes the return type and mypy checks `tests/`, so literally unedited is impossible; an
   equality shim would not satisfy the annotation.
2. A level word counts only when it is exactly `low`, `medium` or `high`, as strict as meal names.
3. AI levels are merged in the planning and editing services from the classification result, not in
   `LibraryService`; that result is empty without a provider with a model.
4. A web suggestion's classification uses only `meals`; its levels are not stored (M18).
5. The smoke test requires all three levels for its one plain recipe.
