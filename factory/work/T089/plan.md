# Task Plan — T089: Show levels on suggestion cards, place by points and keep them on import

Task: T089
Run: RUN-2026-12-29-T089-PLAN
Date: 2026-12-29

## Goal

A web suggestion card shows the same level chips as a planned recipe. A swap is offered when it
gives the plan more preference points, or the same points and more ingredient reuse. A recipe
imported from a suggestion shows its levels on its slot straight away.

Builds on T088, which is on this branch (preview levels, `suggestions.levels`, the drop rule).
It does not use anything from T087.

## Acceptance Criteria

PRD acceptance test turned on: **AT-081** (`tests/acceptance/test_f80_web_preferences.py`, seven
tests, one of them parametrised).

1. All seven `@pytest.mark.skip(reason="pending: F80 web preferences")` lines in that file are
   removed, nothing else in it changes, and every test passes.
2. A suggestion card shows one chip per ticked preference whose level is known in
   `suggestions.levels`, inside the `suggestion-<id>` element, with `data-testid`
   `level-calorie|protein|cost`, the T084 text and ` (est.)` for AI levels. No preference or no
   known level means no chip and no empty list.
3. `place` swaps only when (total preference points over cooked slots, reuse) is strictly greater
   than the plan's now. Equal pairs between candidate slots go to the earlier slot.
4. Unit cases for `place`: more points with less reuse swaps; equal points with more reuse swaps;
   fewer points never swaps, even with more reuse; equal (points, reuse) does not swap; with no
   points the choice is as today. Filling an empty slot ignores points.
5. After an approval or an allow-listed auto-import, `recipe_ai_levels` holds the suggestion's AI
   levels for the imported recipe id, and the slot shows them with no further classifier request.
6. A card with chips has no sideways scroll at 375 px (browser test).
7. `factory/validate all` passes.

## Design

### UI

No new CSS, no new copy. In `web/templates/partials/plan_grid.html`, in each suggestion `<li>`,
directly after the `suggestion-url` line and before `suggestion-placement`:

```jinja
{% if item.chips %}<ul class="level-chips">{% for chip in item.chips %}<li class="level-chip" data-testid="level-{{ chip.measure }}">{{ chip.text }}</li>{% endfor %}</ul>{% endif %}
```

The existing `.level-chips` / `.level-chip` rules give the neutral T084 style. Cards of every
status show chips. The placement line, saving text and `data-placement*` attributes are unchanged.

### Domain

`domain/levels.py`, next to `level_record`:

- `recorded_levels(record: Mapping[str, Mapping[str, str]]) -> RecipeLevels`: the inverse of
  `level_record`, keeping each measure's source; a missing measure is None.
- `ai_only(levels: RecipeLevels) -> RecipeLevels`: keeps only measures whose source is
  `LevelSource.AI`.

`domain/suggestions.py`:

- `SuggestionFit` gains `points: int = 0` (last field).
- `place(..., *, locked=(), points: Mapping[str, int] | None = None)`. `points` maps recipe id to
  preference points. `None` means every value is 0.
- Swap rule: the value of a plan is the tuple (sum of points over cooked slots, `score(...)`).
  With slot S replaced, its points are `total - points.get(S.recipe_id, 0) + suggestion.points`.
  Keep the first allowed slot with the greatest tuple (`>` when updating the best), and swap only
  if that tuple is `>` the current one.
- The fill branch is untouched. Update the docstring to say points come before reuse.

### Data model

No change and no migration. `suggestions.levels` and `recipe_ai_levels` already exist.

## Approach

**Chips** (`services/planning.py`): `SuggestionView` gains `chips: tuple[LevelChip, ...] = ()`.
`_suggestion_views` takes the plan's `preferences` (already computed in `get`) and sets
`chips=level_chips(recorded_levels(row.levels), preferences)`. `level_chips` in
`domain/insights.py` is used as is.

**Placement** (`services/suggestion.py`):

- `_Run` gains `points: Mapping[str, int]` (default empty).
- `_start` builds it only when the plan has preferences:
  `preference_points(recipe.levels, preferences)` for every recipe of
  `with_ai_levels(library, stored_labels)` (plain `library` when `stored_labels` is None). That is
  Mealie's levels merged with the AI's. Then `setdefault` each id in `cooked` to
  `preference_points(RecipeLevels(), preferences)` for a recipe no longer cached. Put this in a
  module-level helper so `_start` does not grow much.
- `_fit` returns the `SuggestionFit` as now; `_consider` sets
  `fit = replace(fit, points=preference_points(levels, run.preferences))` once `levels` (the
  merged preview levels) is known, after the drop rule, and passes `points=run.points` to `place`.
- `extend` and `reload` need no points: a slot taken by an earlier suggestion is claimed, so it is
  never a target and its points are on both sides of the comparison.

**Import** (`services/suggestion.py`, `_import_and_apply`, the one path for approval and
auto-import): after `self._library.add(parsed.detail)` and before the existing commit, call a
small helper:

```python
ai = ai_only(recorded_levels(row.levels))
if ai != RecipeLevels():
    ClassificationRepository(self._session).upsert_levels(
        {parsed.detail.id: (ai, parsed.detail.date_updated)}, self._clock.now()
    )
```

Use `parsed.detail`, not `detail`: ingredient parsing changes `dateUpdated`, and
`ClassificationService.labels()` only returns a levels row whose `source_updated` equals the
cached recipe's. It is in the same transaction as the cache write, with no network call inside. A
failed import or read-back writes nothing; a later successful approval writes it.

Files: `domain/levels.py`, `domain/suggestions.py`, `services/suggestion.py`,
`services/planning.py`, `web/templates/partials/plan_grid.html`, and the tests below.

## Slices

1. `recorded_levels` and `ai_only` with unit tests.
2. `SuggestionFit.points` and `place(points=...)` with unit tests.
3. Wire points into `SuggestionService` (`_Run`, `_start`, `_consider`).
4. Write AI levels on import, with integration tests.
5. Card chips (`SuggestionView`, template), with the browser test.
6. Remove the seven skip markers in `test_f80_web_preferences.py`; run `factory/validate all`.
   Leave `factory/backlog/acceptance.toml` to the factory.

## Test Plan

| Criterion | Tests |
|---|---|
| 1 | `tests/acceptance/test_f80_web_preferences.py`, all enabled |
| 2 | AT-081 `test_f80_suggestion_cards_show_the_level_chips` and `..._no_preference_..._shows_no_chips` |
| 3, 4 | `tests/unit/test_suggestions.py`: new `test_place_...` cases (extend the `run` helper with `points` and a suggestion-points argument); existing cases unchanged cover "no points". AT-081 swap test, both parameters |
| 5 | `tests/integration/test_suggestion_service.py`: (a) auto-import writes the AI levels with `source_updated` equal to the cached `date_updated`, and no classifier request follows the preview's; (b) same for `approve`; (c) a suggestion whose levels are all from Mealie, or empty, writes no row; (d) a failed read-back writes no row. AT-081 `test_f80_an_imported_recipe_keeps_its_levels` |
| 3 (service) | `tests/integration/test_suggestion_service.py`: a library recipe whose low-calorie level comes only from the AI is not swapped for a medium suggestion (proves the merged library levels are used) |
| — | `tests/unit/test_levels.py`: `recorded_levels` round-trips `level_record`, `{}` gives all None; `ai_only` drops Mealie measures |
| 6 | `tests/browser/test_plan_layout.py`, new test at 375 x 800 (below) |
| 7 | `factory/validate all` |

Browser test: reuse the file's setup steps (login, Mealie, provider, tick all three preferences
with the `data-stale` wait). Add one library recipe and one web page with `add_page` whose title
and URL are long unbroken strings, set `fake_finder.urls` to that URL, and script
`fake_classifier.levels(<title>, calorie="medium", protein="medium", cost="medium")` for the
longest chip texts. After `wait_for_plan`, expect the three `level-*` chips inside the
suggestion card to be visible and call `assert_no_overflow(page)`. Use the one `page` context.

## Risks

- The levels written at import last until the next classification, which reclassifies the new
  recipe because it has no meal-fit row, and may replace them or store them as not known
  (accepted by ADR-029). Tests must not run Make plan or Regenerate between import and assertion.
- A level that came from the preview's figures is not written. If Mealie's import then holds no
  figure, that measure is not known until the next classification fills it.
- Existing suggestion tests with a preference ticked could see a different placement; with none
  ticked, `place` must give today's result exactly.

## Decisions

- Cards of every status show chips: PRD 014 N2 names no exception.
- A planned recipe missing from the library cache scores as levels not known in placement, not 0.
- Import writes only the AI-sourced levels, and no row when there are none; `source_updated` is
  the `date_updated` of the detail cached after ingredient parsing.
