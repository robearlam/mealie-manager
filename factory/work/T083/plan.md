# Task Plan — T083: Plan by Lower calorie and Higher protein using Mealie's figures

Task: T083
Run: RUN-2026-12-28-T083-PLAN
Date: 2026-12-28

## Goal

The user ticks Lower calorie, Higher protein or Lower cost on the plan form, and the plan stores those
preferences, shows them beside its heading and keeps them on Regenerate. The planner chooses recipes by
preference points before ingredient reuse, using calorie and protein levels worked out from Mealie's
nutrition figures. With nothing ticked, a seed gives the same plan as before.

## Acceptance Criteria

Acceptance tests turned on: **AT-076** (`tests/acceptance/test_f75_plan_preferences.py`) and **AT-077**
(`tests/acceptance/test_f76_preference_planning.py`). `test_f77_*` (AT-078) and `test_f78_*` belong to
T084 and stay skipped.

1. `GET /` shows a "Preferences" fieldset with three unticked checkboxes `name="preferences"`, values
   `lower_calorie`, `higher_protein`, `lower_cost`. Without a provider with a model, `lower_cost` is
   disabled and `cost-hint` reads exactly `Link an AI provider to plan by cost`. With one, it is enabled
   and there is no hint.
2. Ticks survive the form's `GET /?...` re-render and a 422 or Mealie-error re-render.
3. A plan made with ticks stores them. `plan-preferences` reads for example
   `Lower calorie · Higher protein` on the plan page, after HTMX edits and after Regenerate. A plan with
   none, including every earlier plan, has no `plan-preferences` element. `plan-heading` text is unchanged.
4. `lower_cost` posted to `POST /plans` without a provider with a model is dropped. A stored `lower_cost`
   stays on Regenerate.
5. Calories: the first number, 400 or less is low, over 400 to 650 medium, over 650 high. Protein: 25 or
   more is high, 10 to under 25 medium, under 10 low. A comma followed by three digits is a thousands
   separator. No number means not known.
6. Points per ticked preference: 2 at the wanted level, 1 at medium or not known, 0 at the unwanted level.
7. The planner ranks: fewest empties, fewest avoided, most points over cooked slots, most reuse, seed.
   Preferences never empty a slot. Leftover slots earn nothing.
8. With no preference, the plan for a seed is identical to before (slots and node count), and earlier
   planner and acceptance tests pass unedited.
9. Swap options on a preference plan are ordered by points (descending), then the reuse the swap would
   give (descending), then name. Without preferences they stay in name order.
10. The first plan run or Regenerate after the upgrade reads every recipe's detail once (one read per
    recipe, shared with the tags re-read). Later runs read only changed recipes. A failed detail read
    leaves the flags false. No nutrition figure is stored or written to Mealie.
11. An imported web recipe's cache row gets its Mealie levels at read-back.
12. Revision `0013` upgrades an existing database. Earlier plans have `preferences = []`.
13. `factory/prd.md` has the new Out of Scope wording.
14. `factory/validate all` passes.

## Design

### Domain: `domain/levels.py` (new, pure, imports nothing from `models.py`)

```python
class Level(StrEnum): LOW="low"; MEDIUM="medium"; HIGH="high"
class Preference(StrEnum): LOWER_CALORIE="lower_calorie"; HIGHER_PROTEIN="higher_protein"; LOWER_COST="lower_cost"
class LevelSource(StrEnum): MEALIE="mealie"; AI="ai"

@dataclass(frozen=True, slots=True)
class MeasureLevel:  level: Level; source: LevelSource
@dataclass(frozen=True, slots=True)
class RecipeLevels:  calorie: MeasureLevel | None = None; protein: ... = None; cost: ... = None

def first_number(text: str | None) -> float | None
def calorie_level(text: str | None) -> Level | None
def protein_level(text: str | None) -> Level | None
def mealie_levels(calories: str | None, protein: str | None) -> RecipeLevels
def stored_levels(calorie: str | None, protein: str | None) -> RecipeLevels   # cache columns; source MEALIE
def preference_points(levels: RecipeLevels, preferences: Collection[Preference]) -> int
```

- Number pattern: `[0-9]+(?:,[0-9]{3}(?![0-9]))*(?:\.[0-9]+)?`, first match, commas removed.
- Wanted and unwanted: lower_calorie wants low calorie, higher_protein wants high protein, lower_cost wants
  low cost. The opposite end scores 0.
- Do not write the Mealie-over-AI merge (T085).

### Domain: models, planner, variety, reuse

- `domain/models.py`: add `Nutrition(calories: str | None = None, protein: str | None = None)`;
  `RecipeDetail.nutrition: Nutrition = Nutrition()` as the **last** field (existing callers are
  positional); `Recipe.levels: RecipeLevels = RecipeLevels()` as the last field;
  `PlanRequest.preferences: tuple[Preference, ...] = ()` as the last field. `ScrapePreview` is unchanged.
- `plan_meals(..., points: Mapping[str, int] | None = None)`; `PlanOutcome.points: int = 0` (declare it
  after `avoided`, so positional construction still works).
  - `_Library.points: list[int]` (0 when absent).
  - `_Search.best` becomes `(empties, avoided, points, reuse)`; `self.points` is added and undone in `_step`.
  - `_not_better(empties, avoided, points_bound, reuse_bound)`: no best is False; `(empties, avoided)`
    differing decides as today; else if `points_bound != best_points` return
    `points_bound < best_points`; else `reuse_bound <= best_reuse`.
  - Candidate sort key: `(avoided, -points, -gain)`. The shuffle is untouched.
  - In the candidate loop the points bound is `self.points + lib.points[index] + upper(depth + 1)`; in
    `_step`, after state is updated, `self.points + upper(depth + 1)`.
- `domain/pointsbound.py` (new): `PointsBound`, built **only when some recipe has points > 0**
  (`None` otherwise, so the no-preference search does no extra work and upper is 0).
  - `cap[i]`: walk the dates, in order, of the slots whose meal recipe `i` fits; count each date where
    `is_allowed(last, date, no_repeat_days)` and then set `last = date`; start from `lib.last_cook[i]`.
    This gives 1 when `no_repeat_days` is 0 and 0 when history blocks the whole plan.
  - State: `pool[p]` = remaining cooks of recipes with `p` points; `by_meal[meal][p]` the same for recipes
    fitting `meal`; per-meal slot counts for each suffix of the slots; per-meal claimed leftover count.
  - `upper(depth)`: `k_m` = slots of meal `m` from `depth` on minus claimed ones. Return
    `min(sum over m of top(by_meal[m], k_m), top(pool, sum k_m))`, where `top(avail, k)` takes from the
    highest points down.
  - Methods `use(i)`, `release(i)`, `claim(meal)`, `unclaim(meal)`. Call them in `_step` and in the leftover
    branch of `run`, beside the existing `claimed_bound` and `last_cook` updates, so every change is undone.
- `domain/reuse.py`: add a function returning, per candidate id, `reuse_score(others + [candidate], weights)`.
- `domain/variety.swap_options`: keyword-only `rank: Mapping[str, tuple[int, int]] | None = None`
  (points, reuse). Sort by `(-points, -reuse, name, id)`; without `rank`, `(name, id)` as today.

### Mealie client

`get_recipe` reads `body["nutrition"]["calories"]` and `["proteinContent"]` into `Nutrition`. A non-empty
string is kept; a finite int or float (not bool) becomes `str(value)`; a missing or non-dict `nutrition`
and any other value shape give None. No write path changes.

### Data model (revision `0013`, down `0012`)

| Table / column | Type |
|---|---|
| `recipe_cache.calorie_level`, `protein_level` | nullable String |
| `recipe_ai_levels` | `mealie_id` String PK; `calorie`, `protein`, `cost` nullable String; `source_updated` nullable String; `classified_at` DateTime(tz) not null |
| `app_settings.nutrition_reread_done` | Boolean not null, server default false (batch alter, as `0008`) |
| `plans.preferences` | JSON not null, server default `'[]'` |

ORM models must match (`test_no_autogenerate_diff`). Use `op.add_column` for `plans` and `recipe_cache`
(no table rebuild). Include a `downgrade`.

Repositories:
- `RecipeCacheRepository.upsert` takes `calorie_level`, `protein_level` (default None).
- `ClassificationRepository.delete_missing_recipes` also deletes from `recipe_ai_levels` with the same
  single DELETE form. Nothing else reads or writes that table in this task.
- `PlanRepository.add` takes `preferences: Sequence[str] = ()`.
- Replace `mark_tags_reread_done` with `mark_rereads_done()`, setting both flags.

### Services

- `LibraryService.refresh` and `add` store `mealie_levels(detail.nutrition.calories,
  detail.nutrition.protein)` as level words; `cached()` builds `Recipe.levels` with `stored_levels`.
  `add` is the import read-back path, so it must store them too.
- `PlanService._refresh_library`: `done = tags_reread_done and nutrition_reread_done`;
  `refresh(full_detail=not done)`; on a clean full read, `mark_rereads_done()` and commit.
- `PlanService.create`: preferences in `Preference` order; drop `LOWER_COST` when `self._classification` is
  None or its `provider_name()` is None; store them.
- `PlanService._generate(..., preferences)`: pass
  `points={r.id: preference_points(r.levels, preferences)}` when preferences are non-empty, else None.
- `PlanService.regenerate`: read `plan.preferences`, with no filtering.
- `PlanView.preferences: tuple[Preference, ...] = ()`, filled in `get`.
- `PlanEditService._allowed`: when the plan has preferences, build `rank`. Resolve all cached recipes with
  `resolve(sorted(keys), labels.ingredients, staple_set(staples))`, take `weights = name_weights(all)`,
  `others` = the resolved names of every other cooked (`recipe`) slot, then pair `preference_points` with
  the reuse function's score. Extract this into a helper to keep the method short.
- Suggestion placement is unchanged (see Decisions).

### UI

- `web/forms.py`: `PlanForm.preferences: tuple[Preference, ...] = ()` with a `mode="before"` validator like
  `_check_meals` (unknown values ignored, fixed order, no error when empty); `to_request` passes it.
- `web/routes/pages.py`:
  - `plan_new`: read `request.query_params.getlist("preferences")` into the form values.
  - `create_plan`: `preferences: Annotated[list[str] | None, Form()] = None`, passed to `PlanForm` and
    into `submitted`.
  - `_form_context`: add `cost_enabled` (from `request.state.ai_enabled`), `cost_hint` and
    `preference_labels`.
  - `_render_plan`: add `preference_labels`.
- `messages.py`: `COST_HINT = "Link an AI provider to plan by cost"` and
  `PREFERENCE_LABELS = {"lower_calorie": "Lower calorie", "higher_protein": "Higher protein",
  "lower_cost": "Lower cost"}`.
- `partials/plan_form.html`: after the Leftovers fieldset, a `fieldset.choice-group` with legend
  `Preferences`, a `div.options.options-3` of `label.option` checkboxes (ids `plan-preference-<value>`).
  `lower_cost` gets `disabled` and no `checked` when not `cost_enabled`, followed by
  `<small class="hint" data-testid="cost-hint">`.
- `partials/plan_grid.html`: inside `header.plan-head`, after the `h2`, only when `plan.preferences`:
  `<p class="plan-preferences" data-testid="plan-preferences">` with the labels joined by ` · `.
- `static/app.css`: `.plan-preferences` with `margin: 0`, `color: var(--ink-muted)`, `font-size: 13px`.
  The existing `.option` rules already cover the disabled tile and phone stacking.
- The mockups predate this group; follow the existing choice-group components.

### PRD

`factory/prd.md`, Out of Scope: replace the nutrition line with
`- Dietary restrictions and allergies; calorie or protein targets and counting. (assumed)`.

## Approach

Levels are a small pure module. The client carries Mealie's raw text only as far as `LibraryService`, which
stores level words, so the planner, swap options and (later) chips all read `Recipe.levels`. Points enter
the existing branch and bound as one more key above reuse, with their bound kept in its own module so the
no-preference path is untouched. The one-off re-read reuses the `tags_reread_done` mechanism. This follows
ADR-029 with no new dependency.

Files: `domain/{levels,pointsbound}.py` (new), `domain/{models,planner,variety,reuse}.py`,
`clients/mealie.py`, `db/{models,repositories}.py`, `db/migrations/versions/0013_levels_preferences.py`
(new), `services/{library,planning,plan_editing}.py`, `web/{forms,routes/pages}.py`, `messages.py`,
`web/templates/partials/{plan_form,plan_grid}.html`, `web/static/app.css`, `factory/prd.md`, and under
`tests/` the fake, unit, integration, contract and acceptance files below.

## Slices

1. `domain/levels.py` and `tests/unit/test_levels.py`.
2. Nutrition read: `Nutrition` and `RecipeDetail.nutrition`, client parsing, `FakeRecipe.calories` and
   `.protein`, `FakeMealie.add_recipe(..., calories=None, protein=None)`, detail always sending
   `"nutrition": {"calories": ..., "proteinContent": ...}`; client unit tests and the contract test.
3. Revision `0013`, ORM, repositories, migration tests.
4. Library stores and returns levels; `Recipe.levels`; both re-read flags; integration tests.
5. Planner points and `PointsBound`; brute-force, identity and performance tests.
6. `PlanRequest.preferences`, form, routes, service (store, drop cost, Regenerate, `PlanView`), templates,
   CSS, messages.
7. Swap-option ranking.
8. Remove the skip markers in F75 and F76 (the markers only), set `enabled = true` for AT-076 and AT-077 in
   `factory/backlog/acceptance.toml`, edit the PRD line, run `factory/validate all`.

## Test Plan

| Criteria | Tests |
|---|---|
| 1, 2, 3, 4, 8 | AT-076 (F75). Integration (`test_plan_routes.py` additions): 422 re-render and HTMX `GET /` keep ticks; HTMX Make plan stores preferences; a stored `lower_cost` survives Regenerate after the provider is removed; `lower_cost` dropped with a provider that has no model. |
| 5, 6 | `tests/unit/test_levels.py`: 400, 401, 650, 651 kcal; 25, 24.9, 10, 9 g; `1,200 kcal`; `412 kcal`; `31.5 g`; no number (`n/a`, empty, None); points per level and source for each preference, summed over several, and 0 with none. |
| 5 | `tests/unit/test_mealie_client.py` additions: string, number, missing `nutrition`, non-dict `nutrition`, bool or list values. |
| 7 | AT-077 (F76). New `tests/unit/test_planner_points.py`: import `_case` and `_brute_force` from `test_planner_bound`, give each recipe seeded points 0 to 6, re-key every leaf as `(empties, avoided, -points, -reuse)`, and assert over some 3000 cases that the outcome is exhaustive and equals the best (this covers leftovers, meal fit, history and `no_repeat_days` 0 to 2). Also a small `PointsBound` case: caps with `no_repeat_days=0` and with history. |
| 8 | Same file: `points=None`, `{}` and all zeros give equal slots, reuse and `nodes`. Existing planner and acceptance tests unedited. |
| 7 (speed) | `test_planner_performance.py`: keep both tests and add the same two libraries with seeded points (0, 1, 2): under 10 s, no empties. |
| 9 | AT-077 swap test. Unit: `swap_options` with `rank` (points, then reuse, then name) and without; the reuse function. Integration: two candidates on equal points ordered by reuse against the other slot. |
| 10 | New `tests/integration/test_nutrition_reread.py`: after resetting only `nutrition_reread_done`, one detail GET per recipe and levels stored; none on the next run; Regenerate also re-reads; a failing detail keeps both flags false and is retried; with both flags false there is still one GET per recipe. AT-033 (F32) unedited. |
| 10, 11 | Integration (`test_library_service.py`): levels stored and cleared when the figures change; `add` stores levels; `fake_mealie.writes` stays empty; `recipe_ai_levels` rows of a deleted recipe are purged. |
| 12 | `test_migrations.py`: add the new table and columns to `EXPECTED`; change the head assertions from `0012` to `0013`; new test upgrading from `0012` with a plan, a cache row and settings, giving `[]`, null levels, flag false and the single-row constraint kept. |
| Contract | `tests/contract/test_mealie_recipes.py`: create a recipe, PUT `nutrition.calories` and `nutrition.proteinContent`, assert `get_recipe(...).nutrition`; a recipe without figures gives both None. Runs in CI only. |
| 13, 14 | Read the PRD line; `factory/validate all`. |

## Risks

- **Planner identity.** Any change to sort order, shuffle or pruning when no points exist changes plans for
  a seed. Keep the bound object `None` then, and check the node count.
- **Loose points bound.** When the recipes with most points all leave leftovers, or meals compete for the
  same few recipes, the bound can exceed what is reachable. Reuse then cannot prune and the search stops on
  its 5 s budget with a good but not proven plan. The budget keeps the time limit.
- **Preferences favour cooked slots.** Even a medium or unknown recipe earns 1 point, so a preference plan
  uses fewer leftovers. This is intended (ADR-029); `lower_cost` alone does this until T085.
- **Web suggestions on a preference plan.** Until M18, a swap suggestion is offered on reuse alone and
  approving it can lower the plan's points.
- **Mealie's nutrition shape** is only proven by the CI contract test. kJ values and decimal commas give
  wrong levels.
- **First run after the upgrade** reads the whole library once; a recipe whose detail always fails repeats
  the full read each run, as the tags re-read already does.

## Decisions

Each is also in the decision log.

- Nutrition on `ScrapePreview` and the fake `ScrapeResult` is left to M18; only `RecipeDetail` carries it
  now, because the task puts web previews out of scope.
- Suggestion placement stays reuse-only until suggestions have levels (M18), and the Mealie-over-AI merge is
  written in T085: the task lists planner points and swap order only.
- The points bound caps each recipe by the cooks its fitting slot dates allow, and takes the lower of a
  per-meal and a whole-plan total, in `domain/pointsbound.py`: admissible and cheap.
- A swap option's reuse score is that of the other cooked slots plus the candidate, with library-wide
  weights; leftover knock-on effects are ignored.
- Posted preferences are de-duplicated into a fixed order and unknown values ignored; a disabled Lower cost
  box renders unticked.
