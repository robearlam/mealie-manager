# Plan — T038: Suggestion swaps and canonical figures

Task: T038
Run: RUN-2026-12-02-T038-PLAN
Date: 2026-12-02

## Goal

Finish the classification behaviour for web suggestions. Each suggestion is classified from its
test-scrape data (name and ingredient keys) before placement. A suggestion classified as not a meal,
or fitting none of the plan's meals, is dropped. A suggestion is placed as a swap for the cooked slot
where replacing the recipe gives the highest reuse score (`domain/reuse.py`), only when that score is
strictly higher than the current plan's, and only into a slot whose meal it fits. Fill placement for
empty slots is unchanged apart from the meal-fit check. Otherwise the suggestion stays an extra
option (`none`, `no change to the shopping list`). The summary bar, shared chips and card text
compare ingredients by canonical name when a provider is linked, by key when not (ADR-011, ADR-012;
PRD C5b, N2, C8). No UI is restyled.

## Acceptance Criteria

- [ ] AT-025 (`tests/acceptance/test_f24_reuse_suggestions.py`, 5 tests) and AT-028
      (`tests/acceptance/test_f27_classification.py`, 9 tests) are enabled by removing the
      `@pytest.mark.skip` lines and nothing else, and pass.
- [ ] Suggestion placement: the swap target is the allowed, meal-fitting cooked slot with the highest
      `reuse_score` after replacing its recipe with the suggestion; chosen only when strictly higher
      than the current plan's score; ties go to the earlier slot. Otherwise placement is `none`.
- [ ] An empty slot is still filled first (earlier allowed empty slot whose meal the suggestion fits).
- [ ] A suggestion whose AI meal fit is empty (not a meal), or contains none of the plan's meals, is
      not stored. Without a provider, or when classification fails, a suggestion fits every meal.
- [ ] Reuse in swap scoring uses `domain.ingredients.resolve`, `reuse.name_weights` and
      `reuse.reuse_score`, the same functions the planner uses; a suggestion's names resolve through
      the same stored ingredient labels.
- [ ] Summary bar, `shared-<ingredient>` chips and card saving text come from `domain/insights.py`
      over resolved names (already wired in `PlanService.get`; verified, not rebuilt). Without a
      provider they equal today's keys and wording.
- [ ] A unit test over a mixed classified and unclassified plan shows the planner, insights and swap
      scoring agree on names and weights.
- [ ] Only labels are stored: meal fit and canonical name/perishable. No suggestion text from the
      classifier reaches any table; cached labels survive provider removal and are unused while
      unlinked (AT-028).
- [ ] AT-010, AT-011, AT-012, AT-013, AT-015, AT-016, AT-018 pass unchanged.
- [ ] Plan and review screens still match `plan-review.png` and `web-suggestions.png` at desktop and
      phone width (no template or CSS change planned).
- [ ] The 500-recipe performance test still passes.
- [ ] `factory/validate all` passes.

PRD acceptance tests turned on: AT-025 (C5b), AT-028 (N2, C8). Flip both to `enabled = true` in
`factory/backlog/acceptance.toml`, as T035 to T037 did.

## Design

UI: none. `plan_grid.html` already renders `data-placement`, `data-placement-kind`,
`suggestion-saving` and `shared-<ingredient>`; the cards and chips keep their markup.

Routes and data model: none. No migration. Ingredient labels for a suggestion's unseen keys go
through the existing `ClassificationRepository.upsert_ingredients` (labels only). The suggestion's
meal fit is used in memory and not stored (the `suggestions` row has no column for it and needs none).

Domain (pure), `domain/suggestions.py`:

```python
@dataclass(frozen=True, slots=True)
class SuggestionFit:        # what placement needs to know about the suggestion
    names: Mapping[str, int]        # resolved name -> weight (staples dropped)
    meals: frozenset[Meal]          # meals it suits; empty = not a meal

def place(
    suggestion: SuggestionFit,
    slots: Sequence[SlotState],
    resolved: Mapping[str, Mapping[str, int]],   # recipe id -> resolved names (library + earlier web picks)
    cooks: Collection[date],
    no_repeat_days: int,
    *,
    locked: Collection[SlotKey] = (),
) -> PlacementChoice
```

Rules: allowed slots as today (`swap_allowed`, not locked) and additionally `slot.meal` in
`suggestion.meals`. First allowed empty slot fills. Else for each allowed cooked slot compute
`reuse_score` of the plan's cooked recipes' names with that slot's recipe replaced by the suggestion's
names, with weights from `name_weights` over every resolved recipe plus the suggestion. Choose the
highest, earlier slot on ties; choose swap only if strictly above the current plan's score (same
weights). Else `none`.

`union_keys` and `placement_fits` stay (insights uses them). `plan_insights` and `suggestion_saving`
signatures stay: they already take resolved names.

Service: `ClassificationService` gains

```python
@dataclass(frozen=True, slots=True)
class SuggestionLabels:
    meals: frozenset[Meal] | None        # None = could not be classified (fits every meal)
    ingredients: Mapping[str, IngredientLabel]   # stored labels for the suggestion's keys

def classify_suggestion(self, name: str, keys: Sequence[str]) -> SuggestionLabels
```

It asks `classifier.classify_recipes([RecipeToClassify("web", name, sorted keys)])` and
`classify_ingredients` for keys with no stored label, stores only the ingredient labels, never raises
on `LlmError` (returns `meals=None` and whatever labels are stored). No linked provider means no
request and `SuggestionLabels(None, {})`.

## Approach

Files: `src/mealie_manager/domain/suggestions.py`, `src/mealie_manager/services/classification.py`,
`src/mealie_manager/services/suggestion.py`, `src/mealie_manager/web/deps.py` (wire
`classification` into `SuggestionService`); tests and `factory/backlog/acceptance.toml`.

`services/suggestion.py`:

- `SuggestionService.__init__` gains optional keyword `classification: ClassificationService | None
  = None` (None means no classification, keeps the existing constructor in
  `tests/integration/test_suggestion_service.py` valid). `get_suggestion_service` passes it.
- `_start`: load stored labels once (`classification.labels().ingredients`, or `{}`), and build
  `run.resolved = {recipe.id: resolve(recipe.ingredient_keys, labels, staple_keys)}` for the cached
  library, replacing `recipe_keys` raw keys. `plan_keys` becomes the union of resolved names of the
  plan's cooked recipes. Staples are already removed by `resolve`.
- `_consider`: after the scrape and the name/keys check, call `classify_suggestion(title, keys)`.
  Build names with `resolve(keys, labels_for_this_suggestion + run labels, staple_keys)`; drop when
  names are empty. Meal fit: `meals` from the classifier, or every meal when None. Drop when `meals`
  is empty or `meals` has no meal among the plan's meals (the distinct meals in `run.states`). Call
  `place`.
- Remove the old rule "not fill and shares no key with the plan, then drop" (it contradicts AT-025's
  "extra option" example, where lentil soup shares nothing and is kept with `none`). Today's unit and
  integration tests that pinned it are updated (see Test Plan).
- `run.extend` records the accepted suggestion's resolved names under its fake id so later
  suggestions see the plan as it would be, as today.
- Approval and allow-list import keep going through `PlanEditService.swap` unchanged. The imported
  recipe is classified with the library on the next Generate; until then it has no AI label and fits
  every meal, so approval of a placed suggestion is not newly blocked (see Decisions).

`PlanService.get` and `_suggestion_views`: already resolve through labels; verify only, add the
mixed-plan test. `saving_text` and shared chips need no code change. If the test shows a gap, fix it
in `domain/insights.py` and nowhere else.

No Mealie call is added; the app fetches no page itself.

## Slices

1. Domain: `SuggestionFit` and the new `place` with unit tests (swap by reuse, strictly higher, tie
   to earlier slot, meal-fit filter, locked slots, fill first, staples). Update `tests/unit/test_suggestions.py`.
2. Classification service: `classify_suggestion` with integration tests (request count, labels only,
   no provider, failure never raises, keys already labelled are not requested again).
3. Suggestion service: classify before placement, drop not-a-meal and no-fit, resolved names,
   remove the overlap drop rule; wire `deps.py`. Update `tests/integration/test_suggestion_service.py`.
4. Mixed classified/unclassified consistency unit test (planner vs insights vs swap scoring).
5. Enable AT-025 and AT-028 (remove skip lines), flip `acceptance.toml`, run the acceptance files and
   the AT-010 to AT-018 files unchanged.
6. `factory/validate all`; compare the plan page and suggestion cards against the mockups at desktop
   and phone width (markup unchanged, so a read-through of the rendered HTML).

## Test Plan

Unit (`tests/unit/test_suggestions.py`, `tests/unit/test_insights.py`):

- Swap target is the slot where reuse rises most (AT-025 example 1: A chicken/peppers/rice/soy sauce,
  C beef/pasta/tomato/cheese, suggestion rice/peppers/egg/soy sauce picks C, score 0 to 3).
- Equal or lower score gives `none`; equal scores for two slots go to the earlier slot.
- A suggestion that suits only breakfast is not placed in a dinner slot but is in a breakfast slot;
  empty meals means no placement (the service drops it).
- Fill still beats a better swap; blocked empty falls to the next; locked slots excluded but counted.
- Perishable weight 2 changes the winning slot (resolved weights, via `resolve` with labels).
- Mixed plan test: one recipe's key `2 chicken breasts, diced` labelled `chicken breast`, another
  `chicken breast` classified, a third unclassified: `plan_meals` reuse, `plan_insights.shared_counts`
  and `place` scoring name the same canonical key and use the same weights.
- Existing `place` tests that used raw count semantics are updated to the score rule; those that
  assert the old "lower count" outcome for equal-reuse cases are rewritten, not weakened.

Integration:

- `tests/integration/test_suggestion_service.py`: `test_no_shared_key_and_no_empty_slot_is_dropped`
  becomes "stored as an extra option (`none`)"; `test_only_a_shared_staple_does_not_count` and the
  swap tests move to the reuse rule; add not-a-meal dropped, fits-no-plan-meal dropped, fits kept,
  classification failure keeps the suggestion with `none`/swap by reuse, one classify request per
  scraped suggestion, no request without a provider.
- `tests/integration/test_classification_service.py`: `classify_suggestion` cases above, plus the
  hostile reply stores no recipe text (labels only).
- `tests/integration/test_suggestion_saving_routes.py`, `test_plan_discovery_routes.py`: re-check the
  card text; adjust fixtures only where placement changed.

Acceptance: remove the skip markers in `test_f24_reuse_suggestions.py` (5) and
`test_f27_classification.py` (9) and nothing else; run them plus AT-010, AT-011, AT-012, AT-013,
AT-015, AT-016, AT-018 files unchanged. AT-017 (`test_f17_extra_option_shows_no_change`) must also
stay green.

Performance: `tests/integration/test_planner_performance.py` is run; the planner is untouched.

## Risks

- An unchanged earlier acceptance test could contradict the reuse rule or the removed overlap drop
  rule (notes: report, do not edit). Check `test_f17_*` and `test_f06_*` first in slice 3; if one
  fails, stop and report it.
- AT-025's second example needs the overlap drop rule gone; the integration test that pinned it is
  an allowed update, but a PRD-level example in AT-006 to AT-009 might also rely on it.
- One classify request per scraped suggestion (not batched) costs up to `suggestion_count + empties`
  extra LLM calls per discovery; acceptable at the default counts. Batching across the reply is a
  follow-up if it proves slow.
- `FakeClassifier` keys requests by recipe id; a constant id `web` could collide in its `meal_fit`
  lookup, which matches by recipe name per the acceptance contract. Verify in slice 2 and adjust the
  request id to be unique per call (`web:<n>`) if needed.
- Suggestions carry no tags, so only the AI label decides their meal fit; a tagged `Not a meal`
  recipe imported later is caught only at the next Generate.
- Reuse scoring with library-wide weights differs from plan-only weights when a perishable appears
  only in unplanned recipes; this matches the planner (ADR-012) and is the intended consistency.

## Decisions

- Suggestion meal fit comes from the AI label only (no tags in `ScrapePreview`); an unclassifiable
  suggestion fits every meal, like an unclassified recipe — classification failure must never block.
- The meal-fit check applies to fill targets as well as swap targets: the task says a suggestion's
  slot must fit its meal.
- The no-overlap drop rule is removed: AT-025 requires a no-gain suggestion to stay as an extra
  option with `none`, and `suggestion_count` already bounds the number shown.
- Swap scoring uses library-wide name weights plus the suggestion's: the ADR fixes one weight per name
  per planning call, so planner, insights and swap scoring must agree.
- One classification request per suggestion, with only its ingredient labels stored: keeps the labels
  cache warm for the library without storing recipe-level data for a recipe Mealie does not yet hold.
- `ClassificationService.classify_suggestion` never raises and does not set `plans.classification_failed`:
  that flag describes library classification at generation time.
- Approving an imported suggestion is not newly refused on meal fit: the imported recipe has no label
  until the next Generate. The distinct refusal message from T035 QA stays out of scope.
- `SuggestionService` takes `classification` as an optional keyword, as `PlanEditService` did in T035,
  so existing constructions keep working.
- `acceptance.toml` flips AT-025 and AT-028 to `enabled = true` with the marker removal, as T035 to
  T037 did.
