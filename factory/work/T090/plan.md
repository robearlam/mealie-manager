# Task Plan — T090: Plan around meals already in Mealie

Task: T090
Run: RUN-2026-12-29-T090-PLAN
Date: 2026-12-29

## Goal

With "Reuse ingredients from meals already in Mealie on these dates" ticked, recipes already in
Mealie's meal plan on the plan's dates count towards ingredient reuse and the no-repeat window.
The plan page names them. They are never put in a slot, bought, saved or changed (PRD 014 N4,
ADR-032).

## Acceptance Criteria

1. The plan form has a `reuse_existing` checkbox (value `on`) labelled exactly
   `Reuse ingredients from meals already in Mealie on these dates`. `GET /` with no `start` in the
   query renders it ticked. With `start`, it is ticked only when the query has
   `reuse_existing=on`. A `POST /plans` without the field is unticked. A 422 re-render keeps the
   submitted state.
2. An entry is counted only when all of these hold: it has a `recipe_id` that is in the library
   cache; its date is a plan date; its (date, entry type) is not one of the plan's slots. Notes are
   not counted. The same recipe twice is two counted meals. Entry types outside the three meals
   (for example `side`) are counted.
3. Counted recipes add to the planner's name counts and reuse score. They never fill a slot, earn
   preference points, or count as cooked or leftover.
4. With `no_repeat_days` N above 0, a recipe is not cooked on a day fewer than N days before or
   after any counted date of it. With N = 0, counted meals block nothing. A leftover slot is not a
   cook and is not blocked.
5. The plan stores `reuse_existing` and the counted meals (`date`, `meal`, `recipe_id`, `name`).
   Viewing the plan does not read Mealie again. Regenerate reads it again and replaces the list.
6. The plan page shows, under the grid, `data-testid="counted-meals"` with
   `Counting N meals already in Mealie: <names>` (`Counting 1 meal ...` for one), names joined by
   `, `. Nothing is rendered when none are counted.
7. When the box is ticked and the meal-plan read fails, the run fails as a failed history read
   does: the Mealie message is shown, Make plan stores no plan, and Regenerate changes nothing.
8. With the box unticked, no extra Mealie request is made and a seed gives the same plan as before.
9. The browser tap-target test counts 14 targets and the new one is at least 44 px high.
10. `factory/validate all` passes.

AT tests turned on: none. AT-083 (`tests/acceptance/test_f82_reuse_mealie_meals.py`) keeps every
skip marker until T091, including the tests that would already pass.

## Design

### UI

- `partials/plan_form.html`: after the Preferences fieldset and before the hidden `seed` input:

  ```html
  <fieldset class="choice-group">
    <legend>Meals already in Mealie</legend>
    <div class="options">
      <label class="option" for="plan-reuse-existing"><input id="plan-reuse-existing" name="reuse_existing" type="checkbox" value="on"{% if form.reuse_existing %} checked{% endif %}> Reuse ingredients from meals already in Mealie on these dates</label>
    </div>
  </fieldset>
  ```

- `app.css`: the label wraps on a phone. Add `flex: none` to `.option input` so the box does not
  shrink. Add `.counted-meals` to the `.plan-preferences` rule (same muted 13px text). Tokens only.
- `partials/plan_grid.html`: directly after `</table>`:
  `{% if counted_text %}<p class="counted-meals" data-testid="counted-meals">{{ counted_text }}</p>{% endif %}`.
- `messages.py`: `COUNTED_MEALS = "Counting {count} {noun} already in Mealie: {names}"`.
  `_render_plan` in `web/routes/pages.py` builds `counted_text` (noun `meal` or `meals`, `None` when
  `plan.counted` is empty).

### Route and form

- `POST /plans` takes `reuse_existing: Annotated[str, Form()] = ""`. It is passed to `PlanForm`,
  and `submitted["reuse_existing"] = reuse_existing == "on"` for re-renders.
- `PlanForm.reuse_existing: bool = False` with a `mode="before"` validator returning
  `value == "on"`. `to_request()` passes it on.
- `_form_values` (`GET /`):
  `"reuse_existing": "start" not in sent or sent.get("reuse_existing") == "on"`.
- `PlanRequest.reuse_existing: bool = False`, added as the last field.

### Domain

- `domain/models.py`: frozen, slotted `CountedMeal(date: date, meal: str, recipe_id: str, name: str)`.
- New `domain/counted.py` (pure):

  ```python
  def counted_meals(
      entries: Iterable[MealplanEntry], recipes: Iterable[Recipe], slots: Sequence[Slot]
  ) -> tuple[CountedMeal, ...]
  ```

  Plan dates are `{slot.date}`; planned keys are `{(slot.date, slot.meal.value)}`. `name` is the
  library recipe's name; `meal` is the entry type. Order: date, then breakfast, lunch, dinner, then
  other entry types by name, then recipe name.
- `domain/variety.py`:

  ```python
  def blocked_days(
      cooks: Collection[date], days: Iterable[date], no_repeat_days: int
  ) -> frozenset[date]
  ```

  Empty when `no_repeat_days <= 0`; otherwise the `days` where `swap_allowed(cooks, day, n)` is
  false. The `> 0` guard is required: `swap_allowed` with N = 0 rejects any day that has a cook.
- `domain/planner.py`: `plan_meals(..., counted: Sequence[tuple[str, date]] = ())`, pairs of
  (recipe id, date). Ids not in `recipes` are ignored.
  - `_Library` gains `counted: list[int]` (recipe indices, one per counted meal) and
    `blocked: list[frozenset[date]]` (per recipe, `blocked_days` over the slot dates). `_library`
    needs the slot dates and `no_repeat_days` for this.
  - `_Search.__init__` seeds after `counts` and `reuse` are set up: for each index in
    `lib.counted`, `self.reuse += self._gain(index)`, then increment `counts` for its names.
  - The `free` list in `run` also requires `day not in lib.blocked[i]`.
  - Nothing else in the bound changes: `slot_bound` is still the whole total of a recipe's names,
    so it stays an upper bound when counts start above zero.
  - `PlanOutcome.reuse` is `reuse_score` over counted plus cooked recipes; update its comment and
    the docstring.
- `domain/pointsbound.py`: `PointsBound(..., blocked: Sequence[frozenset[date]] | None = None)`,
  default no blocked days. `_cap` (called from `__init__` and `_shortage`) and `_best_points` skip
  blocked days, so the bound and the claim heuristics agree with `free`. `_shortage` passes each
  recipe's set with its `fits` and `last_cook`.

### Data model

Revision `0015_counted_meals.py`, `down_revision = "0014"`:

- `plans.reuse_existing` Boolean, not null, server default false.
- `plans.counted_meals` JSON, not null, server default `'[]'`: objects
  `{"date": "YYYY-MM-DD", "meal": str, "recipe_id": str, "name": str}`.

Mirror both in `db/models.py`. `PlanRepository.add` takes `reuse_existing: bool = False` and
`counted: Sequence[CountedMeal] = ()`; new `set_counted_meals(plan_id, counted)`. The repository
does the JSON conversion.

### Service (`services/planning.py`)

- Module function
  `counted_for(client, recipes, slots, reuse_existing) -> tuple[CountedMeal, ...]`: returns `()`
  with no request when unticked or `client` is None; otherwise calls
  `client.mealplans(first slot date, last slot date)` and then `counted_meals`. It is separate from
  `history_for`, and errors propagate.
- `create` and `regenerate` call it before `_generate`, which takes `counted` and passes
  `[(m.recipe_id, m.date) for m in counted]` to `plan_meals`. Regenerate uses `plan.reuse_existing`
  and calls `set_counted_meals` with the result alongside `set_seed`.
- The call sits before any plan write, so no SQLite write transaction is held across it.
- `PlanView.counted: tuple[str, ...] = ()`: the stored names in stored order.

## Approach

Counted meals are a separate input to the planner, not fixed slots (ADR-032): they seed the reuse
counts and a per-recipe set of blocked dates. Both are empty when the box is unticked, so the
search, its random draws and its node count are unchanged. The existing `MealieClient.mealplans`
and `FakeMealie` handler are enough, so there is no new client method, contract test or dependency.

Files: `domain/{models,counted,variety,planner,pointsbound}.py`, `db/models.py`,
`db/repositories.py`, the new migration, `services/planning.py`, `web/forms.py`,
`web/routes/pages.py`, `messages.py`, `partials/{plan_form,plan_grid}.html`, `static/app.css`, and
tests.

Not in this task (T091): `domain/insights.py`, shared chips, `×N`, "to buy", swap options
(`services/plan_editing.py`), suggestion placement and the search's ingredient list
(`services/suggestion.py`). The app never writes to a counted entry; save needs no change.

## Slices

1. `CountedMeal`, `domain/counted.py`, `blocked_days`, with unit tests.
2. Planner and `PointsBound`: `counted` and blocked days, with unit and brute-force tests.
3. Migration 0015, ORM model, repository, migration tests.
4. Form, `PlanRequest`, routes, checkbox, CSS, browser tap-target count.
5. Service fetch, storage and Regenerate, view, the line on the plan page, integration tests.
6. `factory/validate all`.

## Test Plan

Unit:

- `tests/unit/test_counted.py` (criterion 2): recipe entry counted; note ignored; unknown recipe id
  ignored; date before or after the plan ignored; entry in a planned slot ignored; same date, other
  meal counted; `side` counted; same recipe twice gives two; order.
- `tests/unit/test_variety.py` (criterion 4): `blocked_days` before and after the counted date,
  exactly N days away allowed, N = 1 blocks only the same day, N = 0 blocks nothing.
- `tests/unit/test_planner_counted.py` (criteria 3, 4, 8):
  - counted ingredients decide between two otherwise equal recipes, over several seeds;
  - a counted recipe later than a slot blocks that slot; `no_repeat_days=0` blocks nothing;
  - `counted=()` and only-unknown ids give the same slots, reuse and nodes as today over the
    `_case` range;
  - brute force over `_case(number)` with seeded random counted meals dated in and around the plan,
    `no_repeat_days` in 0, 1, 2, with and without random points. The test's own brute force
    excludes blocked candidates by date distance (not by calling `blocked_days`) and scores
    `reuse_score(counted + cooked)`. Assert `exhaustive`, the (empties, avoided, -points, -reuse)
    key and that the assignment is among the best.
- `tests/unit/test_planner_points.py`: add a case that a blocked day lowers `PointsBound.upper`.
- Form: `PlanForm` gives False for a missing or other value and True for `on`.

Integration (`tests/integration/test_plan_counted.py`, through the routes with `FakeMealie`):

- criterion 1: checkbox ticked on `GET /`, unticked with `?start=`, ticked with
  `?start=...&reuse_existing=on`; a 422 re-render keeps it in both states.
- criteria 3, 6: the F82 library plans `Chicken salad` at seeds 1 to 6; exact one-meal and
  two-meal lines; no line when unticked or when only a note or a planned-slot entry exists.
- criterion 4: with `no_repeat_days=7` a counted recipe is planned on none of five days.
- criterion 5: stored `reuse_existing` and `counted_meals` rows; a later `GET` keeps the old line
  and makes no meal-plan request; Regenerate (sync) shows and stores the new list and keeps it when
  the entry is unchanged.
- criterion 7: with `no_repeat_days=0` and the read failing, Make plan shows `plan-status` and
  stores no plan; Regenerate keeps slots, seed and counted meals. Cover the HTMX run too: it ends
  failed with the Mealie message.
- criterion 8: unticked makes no meal-plan request with `no_repeat_days=0`, and one (the history
  read) otherwise; ticked makes the extra one over exactly the plan's dates.
- save leaves the counted entry in place and the shopping list holds only planned recipes.

Migration (`tests/integration/test_migrations.py`): add the two columns to `EXPECTED`, change the
head assertions from `0014` to `0015`, and add a test that an existing plan upgraded from `0014`
reads `reuse_existing` 0 and `counted_meals` `[]`. `test_no_autogenerate_diff` covers the model.

Browser (criterion 9): in `tests/browser/test_run_flows.py` change the count to 14 and its comment
to include the reuse box. The existing loop checks the height.

The existing `tests/integration/test_planner_performance.py` must still pass unchanged.

## Risks

- The box is ticked by default, so browser flows that submit the real form now make one more
  meal-plan request. A test that counts or fails that path through the form must allow for it.
- A blocked date can leave a slot empty that was filled before. This is the intended no-repeat rule.
- The stored list can go out of date until Regenerate (ADR-032).
- Until T091, chips, "to buy", swaps and suggestions ignore counted meals, so a swap can pick a
  recipe the no-repeat rule would block for a counted meal.

## Decisions

- Revision `0015`, not `0014` as ADR-032 says: T089 already used `0014`.
- The checkbox has its own fieldset, legend `Meals already in Mealie`, after Preferences: it is not
  a preference and the mockup predates it. The tap-target count becomes 14.
- `GET /` with `start` ticks the box only when the query has `reuse_existing=on`, so the form's
  change request keeps the user's choice.
- The line orders meals by date, then meal, and names a recipe once per counted meal, so the names
  match N.
- `PlanOutcome.reuse` includes counted recipes; the constant part does not change which plan wins.
