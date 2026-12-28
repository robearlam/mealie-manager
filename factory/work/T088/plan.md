# Task Plan — T088: Tell the web search the preferences and meals, and drop bad matches

Task: T088
Run: RUN-2026-12-29-T088-PLAN
Date: 2026-12-29

## Goal

The web search asks for recipes that match the plan's ticked preferences and planned meals. Every
web preview gets calorie, protein and cost levels, stored with the suggestion. A preview at the
wrong end of any ticked preference is never stored or imported, and the app searches again for the
shortfall (PRD 014 C4 and N1, ADR-030).

## Acceptance Criteria

1. For each of the three adapters, after `prefer(...)` with all three preferences and two meals the
   search request holds "low in calories", "high in protein", "cheap to make" and both meal names.
   `prefer` itself makes no request.
2. After `prefer((), meals)` the request differs from the request without `prefer` by the meals line
   only.
3. `find_recipe_urls` keeps its signature and its call in `SuggestionService`.
   `SuggestionService` calls `prefer` before every search (Make plan, Regenerate, Find more) with
   the plan's stored preferences and meals.
4. With "Lower calorie" ticked, a high-calorie preview is not stored and not imported (also on an
   Always allow site), its URL is in `exclude_urls` of the next search, and that search asks for
   the shortfall.
5. A preview whose level for a ticked preference is unknown, or medium, is kept.
6. A Mealie figure wins over the AI's level, measure by measure. A failed or missing classification
   leaves only the Mealie figures.
7. With no preference ticked nothing is dropped for its levels.
8. `test_scrape` returns `ScrapePreview.nutrition` from a schema.org `nutrition` object
   (`calories`, `proteinContent`), and an empty `Nutrition()` without one.
9. Preview levels need no extra LLM request: they come from the `classify_suggestion` request that
   gives the meal fit.
10. Each stored suggestion holds its known levels in `suggestions.levels` as
    `{"calorie": {"level": "low", "source": "mealie"}, ...}`. Unknown measures are absent. No
    nutrition figure is stored.
11. Revision `0014` upgrades existing suggestions to `levels = {}`.
12. The live Make plan smoke test reports whether real previews carried nutrition.
13. The earlier search tests (including the `find_recipe_urls` stand-in of AT-044) pass unedited,
    and `factory/validate all` passes.

PRD acceptance tests: none turned on. AT-081 (`tests/acceptance/test_f80_web_preferences.py`) stays
skipped, all of it, until T089. Do not touch that file.

## Design

### Data model

Revision `0014` (`down_revision = "0013"`), file
`db/migrations/versions/0014_suggestion_levels.py`:

- upgrade: `op.add_column("suggestions", sa.Column("levels", sa.JSON(),
  server_default=sa.text("'{}'"), nullable=False))`
- downgrade: `op.drop_column("suggestions", "levels")`

`db/models.py`, `Suggestion`:
`levels: Mapped[dict[str, dict[str, str]]] = mapped_column(JSON, nullable=False,
server_default=text("'{}'"))`.

`SuggestionRepository.add` gains `levels: Mapping[str, Mapping[str, str]] | None = None`
(None stores `{}`).

### Internal contracts

- `clients/llm/base.py`:
  - `RecipeUrlFinder.prefer(preferences: Sequence[Preference], meals: Sequence[Meal]) -> None`
    (replaces what later searches say; empty clears; no request).
  - `FinderMixin`: `_preferences: tuple[Preference, ...] = ()`, `_meals: tuple[Meal, ...] = ()`,
    and `prefer`.
  - `build_prompt(..., dish_names=(), preferences: Sequence[Preference] = (),
    meals: Sequence[Meal] = ())`.
- Prompt lines, placed directly after the ingredient lines and before the domains section, each
  omitted when its sequence is empty, in the order given:
  - `The recipes are for these meals: lunch, dinner.` (meal values)
  - `Prefer recipes that are: low in calories, high in protein, cheap to make.` (only the ticked
    words)
- `domain/models.py`: `ScrapePreview.nutrition: Nutrition = Nutrition()`. Move `Nutrition` above
  `ScrapePreview`.
- `domain/levels.py`:
  - `poorly_matches(levels, preferences: Collection[Preference]) -> bool`: True when
    `preference_points(levels, (p,)) == 0` for any ticked `p`.
  - `level_record(levels) -> dict[str, dict[str, str]]`: keys `calorie`, `protein`, `cost`, known
    measures only, values `{"level": ..., "source": ...}` as plain strings.
- `services/classification.py`: `SuggestionLabels` gains
  `levels: RecipeLevels = field(default_factory=RecipeLevels)` (the AI's levels).

No UI and no route changes.

## Approach

- **Adapters:** `anthropic.py`, `openai.py`, `gemini.py` only pass `self._preferences` and
  `self._meals` to `build_prompt`. All three already inherit `FinderMixin`.
- **Client:** `_scrape_preview` in `clients/mealie.py` adds
  `nutrition=_nutrition(body.get("nutrition"))`, reusing the recipe-detail helper.
- **Classification:** `_suggestion_meals` returns the whole `RecipeLabels | None` (rename to
  `_suggestion_recipe`); `classify_suggestion` fills `meals` and `levels` from it. The two early
  returns (no provider, no classifier) keep the default empty levels. An ingredient failure does
  not affect the levels.
- **Suggestion service** (`services/suggestion.py`):
  - `_Run` gains `preferences: tuple[Preference, ...]` and `meals: tuple[Meal, ...]`, set in
    `_start` from `plan.preferences` and `plan.meals`.
  - `_ask` calls `finder.prefer(run.preferences, run.meals)` beside `avoid_dishes`. This is the one
    search call site, so Make plan, Regenerate and Find more are all covered.
  - `_fit` also returns the AI's levels (for example `tuple[SuggestionFit, RecipeLevels] | None`;
    empty levels without a classification service). Its meal-fit drops are unchanged.
  - `_consider`, after the `_fit` drop and before `place`:
    `levels = merge_levels(mealie_levels(preview.nutrition.calories, preview.nutrition.protein),
    ai)`; if `poorly_matches(levels, run.preferences)` return. The URL is already in `run.seen` and
    `run.stored` is not incremented, so the exclusion and the shortfall need no more code. Returning
    here also precedes auto-import.
  - Pass `levels=level_record(levels)` to `self._suggestions.add`.
  - `_consider` is already long: put the merge and drop in a small helper if it grows further.
- **Fake** (`tests/fakes/fake_llm.py`): `FakeUrlFinder` gains `preferences` and `meals` attributes
  (default `()`), `prefer` (records no call), and `FinderCall.preferences` / `FinderCall.meals`
  (default `()`), copied in `find_recipe_urls`.

`FakeMealie` already sends `nutrition` in test-scrape and `FakeClassifier.levels` already exists.
No new dependency. T087 is not on this branch; nothing here depends on it.

## Slices

1. Domain: move `Nutrition`, add `ScrapePreview.nutrition`, `poorly_matches`, `level_record`; unit
   tests.
2. Client: read preview nutrition; unit test.
3. Finder: protocol, mixin, `build_prompt`, three adapters, fake; prompt, mixin and adapter tests.
4. Data: revision `0014`, model, repository; migration tests.
5. Services: `SuggestionLabels.levels`, `_Run`, `prefer` call, drop rule, stored levels;
   integration tests.
6. Smoke test report; `factory/validate all`.

## Test Plan

| Criteria | Test |
|---|---|
| 1, 2 | `tests/integration/test_llm_{anthropic,openai,gemini}.py`, new tests in each using the file's existing mock-transport harness: all three words and both meals in the request, no request from `prefer`; with `()` preferences the prompt minus the meals line equals the prompt without `prefer` |
| 1, 2 | `tests/unit/test_llm_prompt.py`: line wording and position, subset of preferences, empty leaves the prompt unchanged; `tests/unit/test_finder_mixin.py`: `prefer` replaces and clears |
| 3 | integration (`test_suggestion_service.py`): `finder.calls` carry the plan's preferences and meals on every search of a multi-search run and on a second `discover` (Find more) |
| 4 | integration: page with `calories="800"`, `lower_calorie` set, replies scripted: no row, next call's `excluded_urls` holds the URL and `count` is the shortfall; same with the site on Always allow: no `create-url` request to Mealie |
| 5, 6 | integration with `cenv`: unknown and medium kept; figure low + AI high kept with source `mealie`; figure high + AI low dropped; no figure + AI high dropped; `classifier.fail` keeps a page with no figure |
| 7 | integration: no preference, AI and figures high: all stored |
| 9 | integration: still exactly one `recipes` request per scraped page |
| 10 | unit `tests/unit/test_levels.py` for `level_record` and `poorly_matches` (all three preferences, medium, unknown, several ticked, none ticked); integration asserts the stored JSON, including an AI `cost` |
| 8 | `tests/unit/test_mealie_client_scrape.py`: body with `{"@type": "NutritionInformation", "calories": "270 calories", "proteinContent": "12 g"}`, and one without `nutrition` |
| 11 | `tests/integration/test_migrations.py`: new test upgrading to `0013`, inserting a plan and a suggestion, then `run_migrations`, asserting `levels == "{}"`; add `levels` to `EXPECTED["suggestions"]`; change the five head assertions from `"0013"` to `"0014"` |
| 12 | `tests/smoke/test_plan_run.py` (below) |
| 13 | `factory/validate all` |

Set preferences in the service integration tests with a new helper that does
`update(Plan).values(preferences=[...])` after `env.plan(...)`, so existing tests and `Env` methods
stay as they are.

Smoke test: with `monkeypatch`, wrap `MealieClient.test_scrape` to call the original and record
each returned `preview.nutrition`. After the post and before the assertions,
`warnings.warn(f"{provider}: {n} of {m} previews carried nutrition")`, where "carried" means
`calories` or `protein` is not None. It does not fail when `n` is 0. Say so in the module docstring.
It is deselected by `factory/validate` and is run by hand.

Do not add a contract test for preview nutrition, and do not edit `tests/fakes/recorded/`.

## Risks

- Real Mealie may return no nutrition in previews; then only AI levels apply. The hand-run smoke
  test shows which (ADR-030).
- Without a provider model that answers, a level stays unknown and nothing is dropped for it, by
  design.
- A dropped preview is not stored, so a later Find more may fetch and classify it again. This is how
  the other drops already behave.
- A strict preference can leave fewer suggestions than the target after the 3 searches; the existing
  shortfall message covers it.

## Decisions

Added to the decision log for T088:

- The prompt adds two lines after the ingredient list, only when there is something to say (meals;
  "Prefer recipes that are: ..."). ADR-030 fixes the words, not the sentences, and empty values must
  leave the prompt unchanged for earlier tests.
- Each stored suggestion keeps every known level whatever is ticked; unknown measures are left out.
  The PRD gives every preview levels, and T089 decides which chips show.
- The finder's meals and preferences come from the stored plan row, not its slots: it is what the
  user ticked, and is the same for every search path.
- The smoke test reports preview nutrition through a warning and does not fail when there is none:
  it shows in the pytest summary without `-s`, and ADR-030 allows no nutrition.
