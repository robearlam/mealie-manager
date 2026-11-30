# T007 Plan: Leftovers

Run: RUN-2026-11-30-T007-PLAN. Task base commit: cffea54. Task: `factory/backlog/tasks/T007-leftovers.md` (Epic E3, Milestone M1, depends on T006).

## Goal

Place leftover slots after cooked ones, following the plan's leftover setting (PRD feature 5, ADR-006 "Leftovers"). A cooked recipe that serves at least twice the people eating gets one leftover slot at the target the setting names. Leftover slots render as "Leftovers: <recipe name>" with `data-kind="leftover"`. A recipe serving fewer than the people eating shows the note "serves S, cooking for P". The slot count stays `days x meals`. The objective and the variety rule stay as T005 and T006 delivered them.

## Acceptance Criteria

1. AT-004: the six `@pytest.mark.skip(reason="pending: F05 leftovers")` lines in `tests/acceptance/test_f05_leftovers.py` are deleted (nothing else edited) and all six tests pass.
2. `next_day_lunch`, `people=2`, `meals=[lunch, dinner]`, 2 days, Monday dinner servings 4: Tuesday lunch is `data-kind="leftover"` with text "Leftovers: Monday stew", and Monday's lunch or dinner is that recipe with `data-kind="recipe"`.
3. `same_meal`, `meals=[dinner]`, servings 4: the day after the cook is a leftover slot, and the day after that (when in the plan) is a different recipe.
4. servings 6, people 2: exactly one leftover slot results. The extra 2 portions are dropped.
5. `none`: no slot is a leftover, and every slot has its own recipe.
6. `people=4`, servings 2: no leftover slot, and `data-testid="slot-note"` reads "serves 2, cooking for 4" inside the cooked slot. Servings missing or 0: treated as `people`, no leftover, no note.
7. Unit tests cover the PRD examples, the surplus drop, the last-day case (target outside the plan), the missing-target case (meal not in the plan), the already-decided target case, and a leftover slot never producing leftovers or counting as a cook.
8. `POST /plans` with `next_day_lunch` and no lunch is still refused with 422 and "Next day's lunch needs lunch selected". This is already delivered and tested in T004; the task keeps it passing and adds no code for it.
9. T005 and T006 tests still pass without edits. `factory/validate all` passes.

PRD acceptance tests turned on: AT-004.

## Design

No UI redesign, route or API change. The data model needs no migration.

**Plan grid (`partials/plan_grid.html`).** Each slot `<td>` keeps its `data-testid="slot-<date>-<meal>"` and `data-kind`.
- `kind == "leftover"`: the text is `Leftovers: {{ slot.recipe_name }}`. No `data-recipe-id`, as today.
- `kind == "recipe"`: the recipe name, then `<small data-testid="slot-note">serves S, cooking for P</small>` when `slot.note` is set.
- `kind == "empty"`: unchanged.

**Stored rows (`plan_slots`, existing columns).** A leftover row has `kind="leftover"`, `mealie_recipe_id` and `recipe_name` copied from the source recipe, and `leftover_of_slot_id` set to the cooked row's id. T-save will read the kind to write a note entry titled "Leftovers: <name>" and skip the shopping list. The name column holds the bare recipe name; the "Leftovers: " prefix is added at render and at save.

**`PlanView` / `SlotView` (`services/planning.py`).** `SlotView` gains `note: str | None = None`.

## Approach

**`domain/planner.py`** (pure; the stdlib only)
- `PlannedSlot` gains `kind: SlotKind = SlotKind.RECIPE` (default keeps the existing call sites; a `recipe` of None means `EMPTY`) and `leftover_of: Slot | None = None`. A leftover slot has `kind=LEFTOVER`, `recipe` = the source recipe, `leftover_of` = the source slot.
- `plan_meals` gains keyword args `people: int = 1` and `leftovers: LeftoverMode = LeftoverMode.NONE`. Defaults make the T005/T006 behaviour unchanged.
- Pre-compute once:
  - `target_of[i]`: the slot index for `same_meal` (date+1, same meal) or `next_day_lunch` (date+1, lunch), else -1. -1 also when the target is outside the plan or the meal is not in the plan.
  - `has_leftover[r]` per recipe: `s = servings or people` (None and 0 both mean `people`) and `s - people >= people`.
- `_Search` gets `target_of`, `has_leftover`, and `source: list[int]` (per slot, -1 = not a leftover). The in-flight `source` is copied to `best_source` with `best_assignment` at each improved leaf.
- `run`: if `source[depth] >= 0`, set `current[depth] = LEFTOVER_MARK (-2)`, call `run(depth + 1, empties)` and return. The slot costs nothing, adds no keys, and does not touch `last_cook` (not a cook).
- `_step`, for `index >= 0`: after the `last_cook` and key updates, `t = target_of[depth]`. If `has_leftover[index]`, `t >= 0` and `source[t] < 0`, then set `source[t] = depth` and remember it. Undo it after the recursion, before the key and `last_cook` undo. "Already decided" is a target already holding a leftover from an earlier slot, because every other later slot is still undecided. Earlier slots win.
- Pruning is unchanged. The `break` on sorted new-key counts stays valid because the bound only grows.
- The search is limited to the first-dive-complete rule already in place; leftover slots do not add nodes.
- Build the result: for each slot, `current == -2` gives `PlannedSlot(slot, source_recipe, LEFTOVER, source_slot)`. `-1` gives an empty slot. Otherwise a recipe slot. `empties` counts only genuine empties.
- Add a small pure helper `leftover_portions(servings, people) -> int` and `serving_note(servings, people) -> str | None` in `domain/planner.py`. `serving_note` returns "serves S, cooking for P" when `0 < S < P`. It is used by the service so the wording lives in the domain.

**`db/repositories.py`** `PlanRepository.add`: write `kind` from `planned.kind`, and for leftovers copy the source recipe's id and name. Add the rows, flush, then set `leftover_of_slot_id` through a `(date, meal) -> row id` map. A recipe row keeps its current behaviour.

**`services/planning.py`**
- `create` passes `people=request.people` and `leftovers=request.leftovers` to `plan_meals`.
- `get` builds a `{recipe id: servings}` map from `self._library.cached()` (one DB read, no Mealie call). For `recipe` rows it sets `SlotView.note = serving_note(servings, plan.people)`. Rows whose recipe is no longer cached get no note.

**`web/templates/partials/plan_grid.html`**: as in Design. No route, form, message or CSS file change beyond an optional `.slot-note` rule in `static/app.css`.

Files touched: `domain/planner.py`, `db/repositories.py`, `services/planning.py`, `web/templates/partials/plan_grid.html`, `tests/acceptance/test_f05_leftovers.py` (marker removal only), `tests/unit/test_planner.py` (new tests), `tests/integration/test_plan_routes.py` or a new `tests/integration/test_plan_leftovers.py`.

## Slices

1. Domain: `PlannedSlot` fields, `leftover_portions`, `serving_note`, `target_of` / `has_leftover` pre-computation, the search changes and the result build. Unit tests first, with `none` mode behaving as before (T005/T006 tests green).
2. Repository: persist `kind` and `leftover_of_slot_id` for leftover slots. Integration test on a real temp SQLite.
3. Service: pass `people` and `leftovers` into the planner; `SlotView.note`.
4. Template: the leftover text and the `slot-note` element.
5. Delete the six skip markers in `test_f05_leftovers.py`, then run `factory/validate all`.

## Test Plan

| Criterion | Proof |
|---|---|
| 2 to 6 | The six acceptance tests in `tests/acceptance/test_f05_leftovers.py`, markers removed. |
| 7 | New unit tests in `tests/unit/test_planner.py` (explicit `seed`, no clock). |
| 4 | Persistence: a new integration test creates a plan through `PlanService` with a temp DB and `FakeMealie`. It asserts the stored rows have `kind="leftover"`, the source recipe id and name, and `leftover_of_slot_id` equal to the source row id. |
| 6 | An integration test that the note appears only for `0 < servings < people`, and not for servings None, 0 or equal to people. |
| 8 | Existing `tests/integration/test_plan_routes.py::test_next_day_lunch_without_lunch_is_refused` and `tests/unit/test_forms.py` stay green. |
| 9 | `factory/validate all`, including the performance test (500 recipes, mode `none`; add a second case with `same_meal` and `people=2` over a library with servings 4 to show the 10 s budget still holds). |

Unit cases for `plan_meals` (each asserts the slot kinds and the source):
- `same_meal`, dinner only, 3 days, one recipe with servings 4 and two with servings 2, `people=2`: leftover the day after the cook, and a different recipe on the next day.
- `next_day_lunch`, `meals=[lunch, dinner]`, 2 days: dinner (or lunch) on Monday feeds Tuesday lunch.
- Surplus: servings 6 gives one leftover slot, not two.
- Boundaries: servings = people + people - 1 gives none (`p < people`); servings = 2 x people gives one; servings None and 0 give none.
- Last day: the cooked slot on the final day makes no leftover.
- Meal not in plan: `same_meal` with a target meal absent cannot arise, so test `next_day_lunch` with lunch not chosen at the planner level (target -1, no leftover).
- Already decided: `next_day_lunch` with breakfast and dinner on Monday both able to feed Tuesday lunch. The earlier slot's leftover wins, and the later one makes none.
- A leftover slot is not a cook: with `no_repeat_days=0` the source recipe is not cooked again, and the leftover slot does not make the recipe unavailable on any other day beyond its single cook.
- A leftover slot makes no leftover itself (chained `same_meal` over 4 days with servings 4: cook, leftover, cook of another recipe, and so on).
- `empties` does not count leftover slots.
- Same seed gives the same outcome.

## Risks

- **Search cost.** Leftovers shorten the search tree but create more equal-cost branches. The node and time budgets already bound it. The extended performance test checks it.
- **Tie behaviour.** A leftover slot costs zero keys, so the objective tends to prefer leftover-producing recipes without any extra weight (the "unchanged objective" in the task). The acceptance tests accept any optimal placement, so the seed-dependent choice is safe.
- **Pre-existing T006 tests call `plan_meals` positionally.** New arguments are keyword-only with defaults, so they are unaffected.
- **Order of rows in `PlanRepository.add`.** The self-referencing FK needs a flush before `leftover_of_slot_id` is set. A unit-of-work error here would surface in the integration test.
- **Rendering of leftover names.** `recipe_name` is autoescaped by Jinja; no `|safe`.

## Decisions

- A leftover row stores the source recipe's id and name, plus `leftover_of_slot_id`; the text "Leftovers: " is added at render — it keeps one source of truth and the schema is unchanged (ADR-004).
- The serving note is computed at view time from the cached library, not stored — it avoids a migration; a recipe dropped from the cache simply shows no note.
- The note appears only when `0 < servings < people`; missing or 0 servings means "serves exactly the people", so no note — it matches the PRD's "assumed" reading.
- `plan_meals` takes `people` and `leftovers` as keyword arguments with neutral defaults — T005 and T006 callers and tests stay valid.
- Leftover placement happens inside the search at each assignment, so the search sees it at once (ADR-006) — no post-pass.
- The `next_day_lunch` validation needs no work, since T004 delivered it and tests it.
- The variety rule is untouched: `is_allowed` keeps the amended `x - c >= N` rule for history and in-plan alike (checkpoint carry-forward). Leftover slots never set `last_cook`, so they are not cooks.
