# Task Plan — T084: Show level chips and preference figures on the plan

Task: T084
Run: RUN-2026-12-28-T084-PLAN
Date: 2026-12-28

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

On a plan with preferences, each recipe slot shows a chip in words for every ticked preference
whose level is known, and the summary bar says how many cooked meals match each preference
(PRD 014 N2, ADR-029). The figures stay right after every change to the plan.

## Acceptance Criteria <!-- required -->

Turns on **AT-078** (`tests/acceptance/test_f77_mealie_levels.py`) and **AT-079**
(`tests/acceptance/test_f78_level_chips.py`).

1. AT-078 and AT-079 pass. Every `@pytest.mark.skip(reason="pending: F77 ...")` and
   `("pending: F78 ...")` marker is deleted and nothing else in those files changes.
2. A recipe slot (`data-kind="recipe"`) shows, inside its `slot-<date>-<meal>` element, one chip per
   ticked preference with a known level: `level-calorie`, `level-protein`, `level-cost`, in that
   order. The text is `Low|Medium|High calorie|protein|cost`, plus ` (est.)` when the level's source
   is the AI.
3. A level that is not known gives no chip. Leftover and empty slots have no chip.
4. For each ticked preference the summary bar has one element (`summary-lower-calorie`,
   `summary-higher-protein`, `summary-lower-cost`) whose whole text is
   `N of M meals low calorie` / `high protein` / `low cost`.
   - M is the number of cooked (recipe) slots.
   - N is the number of those at the wanted level (low calorie, high protein, low cost).
   - It is shown even when M is 0 (`0 of 0 meals low calorie`) and always says `meals`.
5. A plan with no preferences has no chip and no extra figure.
6. Chips and figures refresh after swap, clear, regenerate and approve, with and without HTMX.
7. Chips are neutral (no saffron, no beet, no dot), use token variables for every colour and radius,
   and work in light and dark.
8. With all three preferences ticked, the plan page does not scroll sideways at 375 px.
9. `factory/validate all` passes.

Out of scope: chips on suggestion cards, AI levels (no cost chip appears until T085, so a
`lower_cost` plan reads `0 of M meals low cost`), editing levels.

## Design <!-- required -->

### Domain

`domain/levels.py`: add a public helper and make `preference_points` use it, so the mapping of
preference to measure and wanted level exists once:

```python
def wanted_level(levels: RecipeLevels, preference: Preference) -> tuple[MeasureLevel | None, Level]:
    """The preference's measure of a recipe, and the level it wants."""
```

`domain/insights.py`:

```python
@dataclass(frozen=True, slots=True)
class LevelChip:
    measure: str   # "calorie" | "protein" | "cost"
    text: str      # "Low calorie", "Low cost (est.)"

@dataclass(frozen=True, slots=True)
class PreferenceFigure:
    preference: Preference
    matching: int  # N
    cooked: int    # M
    words: str     # "low calorie" | "high protein" | "low cost"

def level_chips(levels: RecipeLevels, preferences: Collection[Preference]) -> tuple[LevelChip, ...]
def preference_figures(
    slots: Sequence[SlotState],
    recipe_levels: Mapping[str, RecipeLevels],
    preferences: Collection[Preference],
) -> tuple[PreferenceFigure, ...]
```

- Both iterate `Preference` in enum order and keep only the ticked ones.
- The measure name is `calorie` for `LOWER_CALORIE`, `protein` for `HIGHER_PROTEIN` and `cost` for
  `LOWER_COST`. `words` is the wanted level plus the measure.
- Cooked slots are those with `kind is SlotKind.RECIPE and recipe_id is not None`, as in
  `plan_insights`. A recipe id missing from `recipe_levels` has no known level: it counts in M only.
- A recipe in two slots counts twice.
- `plan_insights` and `PlanInsights` do not change.

### View model (`services/planning.py`)

- `SlotView` gains `chips: tuple[LevelChip, ...] = ()` as the last field.
- `PlanView` gains `figures: tuple[PreferenceFigure, ...] = ()`.
- `PlanService.get` builds `levels = {recipe.id: recipe.levels for recipe in cached}` and the plan's
  `preferences` tuple once. It fills `chips` (keyword argument) only for rows of kind `recipe` with
  a recipe id, using `levels.get(id, RecipeLevels())`, and `figures` from the existing `states`.

No route, form, schema, client or message change. Every edit route already re-renders
`plan_grid.html` through `PlanService.get`, and approve adds the imported recipe to the cache
(`LibraryService.add`), so the refresh needs no extra wiring.

### UI

`web/templates/partials/plan_grid.html`:

- Inside the `slot-...` element, in the existing `{% if slot.kind == "recipe" %}` block, after
  `slot-servings` and before the shared chips:

```jinja
{% if slot.chips %}<ul class="level-chips">{% for chip in slot.chips %}<li class="level-chip" data-testid="level-{{ chip.measure }}">{{ chip.text }}</li>{% endfor %}</ul>{% endif %}
```

- In `.summary`, after the leftovers stat and before the suggestions callout:

```jinja
{% for figure in plan.figures %}<p class="stat" data-testid="summary-{{ figure.preference.replace('_', '-') }}"><span class="stat-num">{{ figure.matching }} of {{ figure.cooked }}</span> <span class="stat-label">meals {{ figure.words }}</span></p>{% endfor %}
```

`web/static/app.css`, next to `.chips`/`.chip`:

- `.level-chips`: flex, wrap, `gap: var(--space-1)`, no margin, padding or list style.
- `.level-chip`: `padding: 2px var(--space-2)`, `border: 1px solid var(--line)`,
  `border-radius: var(--radius-pill)`, `background: var(--surface-sunk)`, `color: var(--ink)`,
  `font-size: 13px`, `line-height: 18px`.
- Do not reuse `.chip` (it is saffron, for shared ingredients only). `tokens.css` does not change.
- The figures reuse `.stat`; `.summary` already wraps, so no new phone rule is expected.

## Approach <!-- required -->

ADR-029 and ADR-010 settle it: two pure functions in `domain/insights.py`, called from
`PlanService.get`, rendered by the one plan partial. Levels already sit on `Recipe.levels` from the
cache (T083), so nothing is stored or fetched. The `(est.)` branch is driven by
`LevelSource.AI`, which only unit tests produce until T085 merges AI levels into `Recipe.levels`;
T085 then needs no change here.

Files affected:

- `src/mealie_manager/domain/levels.py`
- `src/mealie_manager/domain/insights.py`
- `src/mealie_manager/services/planning.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`
- `src/mealie_manager/web/static/app.css`
- `tests/fakes/fake_mealie.py`
- `tests/unit/test_insights.py`, `tests/integration/test_plan_insights.py`,
  `tests/browser/test_plan_layout.py`
- `tests/acceptance/test_f77_mealie_levels.py`, `test_f78_level_chips.py` (skip markers only)
- `factory/backlog/acceptance.toml` (`enabled = true` for AT-078 and AT-079)

## Slices <!-- required -->

1. **Domain:** `wanted_level` in `levels.py`; `LevelChip`, `PreferenceFigure`, `level_chips` and
   `preference_figures` in `insights.py`, with unit tests.
2. **View and template:** the two new view fields, `PlanService.get`, the chips and figures in
   `plan_grid.html`. Then remove the F77 and F78 skip markers and set both manifest entries to
   enabled.
3. **Style:** `.level-chips` and `.level-chip` in `app.css`.
4. **Refresh and layout tests:** add `calories: str | None = None` and `protein: str | None = None`
   to `FakeMealie`'s `ScrapeResult`; `_create_from_url` passes them to `add_recipe`, and
   `_test_scrape` sends them as `nutrition.calories` / `nutrition.proteinContent` when either is set
   (unchanged reply otherwise). Add the integration and browser tests.
5. `factory/validate all`.

## Test Plan <!-- required -->

**Unit** (`tests/unit/test_insights.py`):

- `level_chips`: parametrised over all three measures and three levels, with source Mealie and AI
  (`(est.)`) (criterion 2).
- Unknown level gives no chip; no preferences gives `()`; only ticked measures appear; order is
  calorie, protein, cost whatever the input order (criteria 2, 3, 5).
- `preference_figures`: N counts only the wanted level (medium, unwanted and unknown do not; AI
  levels do); M counts recipe slots only, a repeated recipe twice, a recipe missing from the mapping
  in M only; no cooked slot (empty list, and only empty/leftover slots) gives `0 of 0` for each
  ticked preference; no preferences gives `()` (criteria 4, 5).
- The existing `tests/unit/test_levels.py` and `test_planner_points.py` pass unchanged after the
  `preference_points` refactor.

**Acceptance:**

- `test_f78_*`: chips and figures (criteria 2, 4), swap refresh (6), two preferences, leftovers (3),
  no preference (5).
- `test_f77_*`: thresholds, not known, one-off re-read, seen through the chips (criteria 1, 2, 3).

**Integration** (`tests/integration/test_plan_insights.py`):

- Clear, parametrised full-page and HTMX: after clearing one of two cooked slots the figure drops
  from `... of 2` to `... of 1` and the cleared slot has no chip; clearing both gives `0 of 0`
  (criteria 4, 6).
- Regenerate keeps the figure in step with the chips shown (criterion 6).
- Approve: one library recipe, a `lower_calorie` plan with `days=2` so one slot is empty, one
  suggested page with `calories` set on its `ScrapeResult`; after `/suggestions/{id}/approve` the
  filled slot has a `level-calorie` chip and the figure counts two meals. Link the provider and set
  the finder's URLs as `tests/integration/test_suggestion_saving_routes.py` does (criterion 6).
- A `lower_cost` plan with a provider linked shows `0 of M meals low cost` and no `level-cost` chip.
- Use `chips()` and `make_plan()` from `tests/acceptance/preference_helpers.py`.

**Browser** (`tests/browser/test_plan_layout.py`, one new test):

- At 375 px, link Mealie and a provider through the UI (as `_connect` in `test_suggestions.py`),
  with recipes that have long names, `calories` and `protein`. Tick all three preferences, waiting
  for the form re-render after each tick (the `data-stale` marker technique of
  `commit_plan_field`), then Make plan.
- Assert `level-calorie` and `level-protein` are visible, all three `summary-*` are visible, and
  `assert_no_overflow(page)`; repeat the overflow check after
  `page.emulate_media(color_scheme="dark")` (criteria 7, 8). One browser context only.

Criterion 7 (tokens only, neutral) is also a review check on the CSS diff; criterion 9 is
`factory/validate all`.

## Risks

- `Recipe.levels` holds Mealie levels only until T085. T085 must merge AI levels in
  `LibraryService.cached()` for `(est.)` and cost chips to appear.
- A recipe deleted from Mealie after planning drops out of the cache: its slot shows no chip but
  still counts in M.
- The chip parser in `preference_helpers.py` needs chips to be descendants of the `slot-...`
  element, not of the surrounding `.slot` card.
- The phone summary gains up to three figures and gets taller; this is accepted, only sideways
  scrolling is ruled out.

## Decisions

Each is in the decision log (`factory-state decision add`).

- Each ticked preference shows its figure even with no cooked slot (`0 of 0`), and the noun is
  always `meals`: the PRD gives one sentence form and AT-079 expects `1 of 1 meals`.
- N counts cooked slots at the wanted level, AI estimates included and unknown excluded, and the
  figure has no `(est.)`: the PRD puts the suffix on chips only.
- Level chips get their own neutral style (sunk surface, line border, no dot) in the order calorie,
  protein, cost, and figures reuse the summary `stat` component after leftovers: the mockups
  predate them.
- Chips and figures are derived from the recipe cache at each render and not stored: ADR-010, so
  they follow every edit.
- `FakeMealie`'s `ScrapeResult` gains `calories` and `protein` now: the refresh-after-approve test
  needs an imported recipe with levels, and the testing standard already names the fields.
