# T035 Plan: Meal fit

Run: RUN-2026-12-01-T035-PLAN. Task base commit: 716084474537391032d21f4401a5410ee67a3b04. Task: `factory/backlog/tasks/T035-meal-fit.md` (Epic E11, Milestone M4, depends on T033).

## Goal

A cooked slot is only filled with a recipe that suits its meal. A recipe's meal fit is resolved in this order: its Mealie tags or categories (`Breakfast`, `Lunch`, `Dinner`, `Not a meal`, case-insensitive, `Not a meal` wins), then the stored AI classification, otherwise every meal. Recipes that are not a meal (desserts, sauces, sides) never appear in a generated plan or in the manual swap options. A slot with no eligible recipe shows "No recipe — find more or leave empty". Leftover slots ignore the target meal. With no provider and no tags nothing changes (ADR-012, PRD C4).

## Acceptance Criteria

1. AT-023: the seven `@pytest.mark.skip(reason="pending: F22 meal fit")` lines (one per test) in `tests/acceptance/test_f22_meal_fit.py` are deleted and nothing else in the file changes. All pass, and `factory/backlog/acceptance.toml` flips `enabled = true` for AT-023, as earlier tasks did.
2. `MealieClient.list_recipes` and `get_recipe` return `tags: frozenset[str]` on `RecipeSummary` and `RecipeDetail`: the lower-cased, stripped, non-empty `name` of every entry of Mealie's `tags` and `categories` arrays, merged. A missing, non-list or malformed field gives an empty set and never an error; malformed entries inside a list are skipped.
3. `FakeMealie.add_recipe(..., tags=None, categories=None)` and `update_recipe(..., tags=None, categories=None)` support both, emit them in the list and detail JSON, and `update_recipe` bumps `date_updated` as it does today. A contract test shows real Mealie returns the merged lower-cased set.
4. `LibraryService` stores the tags in `recipe_cache.tags` (sorted list) on refresh and on `add`, and `cached()` returns them as `Recipe.tags`. A tag change in Mealie (which bumps `dateUpdated`) is picked up on the next refresh.
5. `domain/mealfit.py` (pure): `tag_meal_fit`, `effective_meal_fit` and `meal_fit(tags, classified_fit)` as specified under Design. Unit tests cover every precedence case.
6. `plan_meals` fills a cooked slot only with a recipe whose fit contains the slot's meal. The result is still deterministic for a fixed seed, and the budget and performance behaviour is unchanged. With no fit information every recipe fits every meal, so AT-002, AT-004 and AT-008 pass unchanged.
7. A leftover slot is still filled by its source recipe whatever the target meal (a unit test: breakfast-only source recipe, `next_day_lunch`, the lunch slot is a leftover of it). A source recipe is chosen for a cooked slot by that slot's meal only.
8. A slot with no eligible recipe is `empty` and renders `NO_RECIPE_SLOT` (the text already exists; nothing new to render).
9. `GET /plans/{id}/slots/{slot_id}/options` and `POST .../swap` apply the same rule for the slot's meal, on top of the variety rule. A recipe that is not a meal is not listed and a forced POST for it is refused as not allowed.
10. With no provider linked the stored classification rows are never read (they may be stale after an unlink); tags still apply.
11. The planner performance test (500 recipes, 7 days, 3 meals, under 10 s) still passes, and `factory/validate all` passes.

PRD acceptance tests turned on: AT-023. Kept passing unchanged: AT-002, AT-004, AT-008 (and AT-022 plus the existing classification integration tests).

## Design

Kinds that apply: data model (no schema change) and the Mealie integration contract. There is no new route, page, template or UI markup.

### Mealie integration contract

Camel-case JSON stays inside `clients/mealie.py`. Mealie returns `tags` and `categories` as arrays of objects `{"id", "name", "slug"}`.

```python
def _tag_names(body: dict[str, Any]) -> frozenset[str]:
    """Lower-cased names from Mealie's ``tags`` and ``categories`` arrays, merged (C4)."""
```

`RecipeSummary` and `RecipeDetail` gain `tags: frozenset[str] = frozenset()` (default last, so every existing construction still works). `Recipe` gains `tags: frozenset[str] = frozenset()`.

`FakeMealie` JSON for list and detail: `"tags": [{"name": t, "slug": slugify(t)} for t in recipe.tags]` and the same for `"categories"`. `FakeRecipe` gains `tags: list[str]` and `categories: list[str]` (default empty lists).

### Data model

No migration. `recipe_cache.tags` (JSON list, default `[]`) already exists from migration 0007 and in `RecipeCache`. `RecipeCacheRepository.upsert` gains a `tags: Collection[str]` keyword (stored sorted). Existing rows hold `[]` until their recipe's `dateUpdated` moves; the plan accepts this (see Risks and Decisions).

### Domain: `domain/mealfit.py`

```python
def tag_meal_fit(tags: Iterable[str]) -> frozenset[Meal] | None:
    """None when no meal tag is present; empty when ``not a meal`` is (it wins); else the meals named."""

def effective_meal_fit(
    tag_fit: frozenset[Meal] | None, ai_fit: frozenset[Meal] | None
) -> frozenset[Meal]:
    """tag fit, else the AI fit, else every meal. An empty set means not a meal."""

def meal_fit(tags: Iterable[str], classified_fit: frozenset[Meal] | None) -> frozenset[Meal]:
    """The task's entry point: effective_meal_fit(tag_meal_fit(tags), classified_fit)."""

def meal_fits(
    recipes: Iterable[Recipe], classified: Mapping[str, frozenset[Meal]]
) -> dict[str, frozenset[Meal]]:
    """Recipe id -> fit for every recipe; the one place planning and swapping resolve it."""
```

Tags compared stripped and lower-cased (they already are lower-case from the client, the function lower-cases again so it is safe on its own). `Not a meal` also matches with extra inner spaces collapsed.

### Planner

`plan_meals(..., meal_fit: Mapping[str, frozenset[Meal]] | None = None)`: recipe id to fit; a missing id or `None` mapping means every meal. In `_Search` add `slot_meals: list[Meal]` and `fits: list[frozenset[Meal]]` (indexed like `keys`). The candidate list for a cooked slot becomes

```python
free = [i for i in range(len(self.keys))
        if slot_meal in self.fits[i] and is_allowed(self.last_cook[i], day, n)]
```

Leftover slots (`source[depth] >= 0`) are handled before this line and need no change. A cooked slot with no candidate takes the existing `empties + 1` branch.

`swap_options(..., *, meal: Meal | None = None, meal_fit: Mapping[str, frozenset[Meal]] | None = None)`: when both are given, a recipe whose fit lacks `meal` is skipped. Defaults keep the existing unit tests unchanged.

### Services

- `ClassificationService.labels() -> ClassificationResult`: the stored labels without any request: empty when no provider is linked, else `self._result(failed=False)`. `classify()` is unchanged.
- `PlanService._generate` replaces `del classification` with `meal_fit=meal_fits(recipes, classification.meal_fit)` passed to `plan_meals`. The comment about "ignores it yet" is updated (reuse is T036).
- `PlanEditService.__init__` gains an optional keyword `classification: ClassificationService | None = None`. `_allowed` computes `meal_fits(cached, labels.meal_fit)` (empty labels when the service is `None`) and passes `meal=Meal(slot.meal)` and the fit to `swap_options`. `swap` reuses `_allowed`, so it enforces the rule too.
- `web/deps.py`: `get_plan_edit_service` also takes `providers` and `clock` and passes `classification=ClassificationService(db, providers, clock)`.
- `services/suggestion.py` keeps constructing `PlanEditService` without classification: tags still apply to an approved recipe's placement, the AI fit does not. Suggestion meal fit belongs to T038.

## Approach

The smallest change that matches ADR-012: resolve fit once per request as a plain mapping (`meal_fits`), hand it to the pure planner and to `swap_options`, and keep `Recipe` free of AI labels. Tags travel with the recipe (`Recipe.tags`), AI labels travel in `ClassificationResult`, and `domain/mealfit.py` is the only place the precedence lives, so planner and swap options cannot disagree.

The ADR's `PlannerRecipe.meal_fit` is not introduced: the planner takes a `Mapping[str, frozenset[Meal]]` instead, because `Recipe` is shared by insights, suggestions and variety, and T036 will reshape the planner input anyway.

Files affected:

- `src/mealie_manager/domain/models.py` (tags on `RecipeSummary`, `RecipeDetail`, `Recipe`)
- `src/mealie_manager/domain/mealfit.py` (new)
- `src/mealie_manager/domain/planner.py`, `src/mealie_manager/domain/variety.py`
- `src/mealie_manager/clients/mealie.py`
- `src/mealie_manager/db/repositories.py` (`upsert` tags)
- `src/mealie_manager/services/library.py`, `classification.py`, `planning.py`, `plan_editing.py`
- `src/mealie_manager/web/deps.py`
- `tests/fakes/fake_mealie.py`, `tests/contract/test_mealie_recipes.py`
- `tests/acceptance/test_f22_meal_fit.py` (markers only), `factory/backlog/acceptance.toml`
- new tests: `tests/unit/test_mealfit.py`, additions to `tests/unit/test_planner.py` (or a new `test_planner_mealfit.py`), `tests/unit/test_variety_swap.py`, `tests/unit/test_mealie_client.py` (or the existing client test file), `tests/integration/test_library_service.py`, `tests/integration/test_plan_editing.py`, `tests/integration/test_plan_routes.py` (or a new `test_meal_fit.py`).

## Slices

1. Models and client. Add `tags` to the three models; `_tag_names` and its use in `list_recipes` (via `_summary`) and `get_recipe`. `FakeMealie` tags and categories (add, update, list JSON, detail JSON). Client unit tests against the fake and a contract test. Run lint, typecheck, unit.
2. Cache. `RecipeCacheRepository.upsert(tags=...)`, `LibraryService.refresh` and `add` pass `detail.tags`, `cached()` returns them. Integration test: tags stored and refreshed after `update_recipe`.
3. `domain/mealfit.py` with unit tests for every precedence case (see Test Plan).
4. Planner. Add `meal_fit` parameter and the candidate filter. Unit tests, including the leftover test. Run the performance test.
5. Swap options. `swap_options` meal filter, `ClassificationService.labels()`, `PlanEditService` and `deps`. Integration tests.
6. Plan creation. Wire `_generate` to pass the fits. Remove the AT-023 skip markers (only those lines), flip `acceptance.toml`, run the acceptance file, then `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1 | `tests/acceptance/test_f22_meal_fit.py` enabled: AI not-a-meal across four seeds, `Not a meal` tag in three cases without AI, category counts as tag, tag beats AI, no eligible recipe leaves slots empty, untagged library unchanged, swap options follow fit |
| 2 | Unit (client against `FakeMealie` and a raw `MockTransport` body): tags and categories merged and lower-cased; missing, `null`, non-list and malformed entries give an empty set without raising; duplicates collapse |
| 3 | Contract `test_mealie_recipes.py`: a recipe created with a tag and a category reads back in `get_recipe` and `list_recipes` as the merged lower-cased set (skips without `MEALIE_TEST_URL`). Fake unit test: `update_recipe(tags=...)` changes the JSON and bumps `date_updated` |
| 4 | Integration: refresh stores `recipe_cache.tags` sorted; `update_recipe(tags=["Breakfast"])` then refresh updates the cache; `LibraryService.add` stores the detail's tags; `cached()` exposes them |
| 5 | Unit `test_mealfit.py`: no tags and no AI gives all three; no tags with an AI set gives that set; AI empty set gives not a meal; `Breakfast` tag beats an AI `dinner`; several meal tags give the union; `Not a meal` plus `Breakfast` gives empty; `Not a meal` in `NOT A MEAL` and padded forms; unrelated tags (for example `vegan`) count as no tag so AI or all applies; empty tag set |
| 6 | Unit planner: slots of mixed meals take only fitting recipes; a not-a-meal recipe is never placed over many seeds; no fit mapping and a mapping that omits ids behave like today; fit interacts with no-repeat (the only fitting recipe is in the window gives an empty slot); budget cut-off still returns a plan. Existing planner unit tests untouched. AT-002, AT-004, AT-008 run in the full suite |
| 7 | Unit `test_planner_leftovers.py` style: a `Breakfast`-only recipe with servings of at least twice the people, `next_day_lunch`, day 1 breakfast plus day 2 lunch: the lunch slot is `leftover` of the breakfast recipe. Also with `same_meal` target |
| 8 | Acceptance `test_f22_no_eligible_recipe_leaves_the_slot_empty` plus an integration assertion that `slot-<date>-dinner` has `data-kind="empty"` |
| 9 | Unit `swap_options` with meal and fit; integration `test_plan_editing.py`: options list excludes a tagged `Not a meal` recipe and a breakfast-only recipe for a dinner slot, and `POST .../swap` with it is refused (the existing not-allowed behaviour); a recipe with no label still appears |
| 10 | Integration: linked provider with a stored `not a meal` label, then unlink, then plan: the recipe is planned again; a tag still excludes it. Counting no read of `recipe_classifications` follows the existing no-provider test in `test_classification_service.py` |
| 11 | `tests/integration/test_planner_performance.py` unchanged and green; `factory/validate all` |

Routes: no new route, so the route-test rules (422, unauthenticated redirect) are unchanged and already covered for the options and swap routes.

## Risks

- Existing cache rows hold `tags = []`, and refresh only refetches a recipe when its `dateUpdated` changes. A recipe tagged in Mealie before this change shows no tags until it is edited. No backfill is added; see Decisions.
- The planner filter shrinks candidate lists; with a heavily tagged library more slots become empty. This is the specified behaviour. The branch-and-bound pruning is unaffected because it only reads the per-slot candidate list.
- Approving a web suggestion places the imported recipe via `PlanEditService.swap`, which now applies tags. A web recipe that Mealie tags `Not a meal` on import would be refused with the "repeat" wording. Rare and covered by T038 (suggestion meal fit); not fixed here.
- Real Mealie: whether `GET /api/recipes` (the list) includes `tags` and `categories` is not confirmed; the contract test checks the list; the library only reads detail, so a list without tags does not affect planning.
- Swapping a leftover slot into a cooked recipe applies the fit of that slot's meal even though the slot was a leftover; this is intended (the new recipe is cooked there).

## Decisions

- Build the entry point `meal_fit(tags, classified_fit)` from ADR-012's `tag_meal_fit` and `effective_meal_fit` — the task names the one function, the ADR names the two, and the composed function keeps both.
- The planner takes `meal_fit: Mapping[str, frozenset[Meal]] | None` instead of a `PlannerRecipe.meal_fit` field — avoids reshaping `Recipe` for insights and suggestions; T036 owns the planner-input redesign.
- Put `tags` on `RecipeSummary`, `RecipeDetail` and `Recipe` with an empty default — the task says both client methods read them, and the default keeps the many existing constructions in tests valid.
- The cache reads tags from `get_recipe` detail only — the library already fetches detail whenever `dateUpdated` changes, and Mealie bumps it when tags change.
- No one-off backfill of tags for already-cached recipes — recipes edited in Mealie refresh; a forced refetch would cost one request per recipe on every upgrade for a small gain, and the cache is rebuilt when a recipe changes.
- `ClassificationService.labels()` reads stored labels with no LLM request for swap options — the options route must not call the provider or spend 60 s.
- Meal fit applies to the slot's meal even when the slot being swapped is currently a leftover — a swap puts a cooked recipe there.
- `PlanEditService` takes `classification` as an optional keyword, `None` meaning tags only — keeps `SuggestionService`'s construction unchanged and T038 free to wire it.
- Tag matching is case-insensitive with inner whitespace collapsed — PRD says case-insensitive; collapsing spaces stops `Not  a meal` slipping through.
- Flip `enabled = true` for AT-023 in `acceptance.toml` with the marker removal — earlier tasks (T017, T033, T034) did the same to keep the manifest accurate.
