# T008 Plan — Plan editing

Run: RUN-2026-11-30-T008-PLAN

## Goal

Let the user change a generated plan before saving: swap a slot for another library recipe the
variety rule allows, clear a slot, or regenerate with a new seed (PRD feature 10, review part;
ADR-006 "Edits"). After every edit, leftovers are recomputed in one forward pass and a leftover
slot whose source is gone becomes `empty`. The plan section re-renders as an HTMX partial with a
full-page fallback. Out of scope: web suggestions as swap targets (M2), and the save itself.

T009 (save) was delivered first. Editing must fit the existing save flow: `SaveService` writes
every `recipe` and `leftover` row that has a `mealie_recipe_id`, the plan `status` is
`draft|saved|partial`, and `plan_grid.html` already holds the Save form and the "already saved"
warning. This plan changes none of the save code.

## Acceptance Criteria

1. `GET /plans/{plan_id}/slots/{slot_id}/options` lists only library recipes that the variety rule
   allows for that slot, ordered by name, excluding the slot's current recipe. Allowed means: for
   every other cook of the recipe (Mealie history inside the window, and every other `recipe`
   slot of this plan, before or after the slot), the distance in days is at least
   `no_repeat_days` and `no_repeat_days > 0`. With `no_repeat_days = 0` a recipe already cooked in
   the plan, or cooked on the same day in another meal, is not offered. Leftover slots are not cooks.
2. `POST /plans/{plan_id}/slots/{slot_id}/swap` with an allowed `recipe_id` sets the slot to kind
   `recipe` with that recipe's id and name, and responds 200 with the plan section (partial for
   HTMX, full page otherwise). A `recipe_id` that is not in the slot's options (disallowed by
   variety, unknown, or the slot's own recipe) responds 422 with `That recipe can't be used in
   this slot` in `data-testid="edit-status"`, and changes nothing.
3. `POST /plans/{plan_id}/slots/{slot_id}/clear` sets the slot to kind `empty` (id and name
   removed), and renders "No recipe — find more or leave empty".
4. Clearing or swapping the source of a leftover slot makes the leftover slot `empty`.
   Swapping in a recipe that serves at least twice `people` gives its target slot leftovers when
   the plan's leftover mode has a target and that target is `empty`; clearing a leftover slot
   later is never undone by an unrelated edit. Leftover slots never count as cooks.
5. `POST /plans/{plan_id}/regenerate` stores a new seed different from the old one, keeps `start`,
   `days`, `people`, `meals` and `leftovers`, replaces all slots with a fresh planner result, and
   renders the plan section. An optional `seed` form field (integer, test hook as on the plan
   form) sets the new seed; an unparseable value is ignored as on `POST /plans`.
6. Every slot changed by an edit gets `save_status = pending` and `save_error = NULL`. The plan's
   `status` is not changed, so an edited `saved` or `partial` plan still shows the "already
   saved" warning and a re-save still behaves as T009 specifies. Plan status stays `draft` for
   drafts.
7. Unknown plan, unknown slot, or a slot that belongs to another plan: 404. Unauthenticated
   requests to all four routes redirect to `/login`.
8. A Mealie error while reading history or refreshing the library during options, swap or
   regenerate responds 200 with the error's `user_message` in `edit-status` and changes nothing.
   A Mealie connection that is not saved shows "Connect Mealie in Settings first" for
   regenerate; options and swap work from the cache without a connection.
9. `factory/validate all` passes.

PRD acceptance tests this task turns on: none (task file: "Acceptance tests: None"; the
editing examples are covered by F10 in T009, already delivered). No `@pytest.mark.skip` marker
is removed.

## Design

### HTTP routes (design standard routes, all guarded; added to `web/routes/pages.py`)

| Route | Form fields | Success | Failure |
|---|---|---|---|
| `GET /plans/{plan_id}/slots/{slot_id}/options` | none | 200: plan section with an options list open in that slot's cell (partial when `HX-Request`, else full page) | 404; Mealie error: 200 with `edit-status` |
| `POST /plans/{plan_id}/slots/{slot_id}/swap` | `recipe_id` | 200 plan section | 422 not allowed; 404; 200 + `edit-status` on Mealie error |
| `POST /plans/{plan_id}/slots/{slot_id}/clear` | none | 200 plan section | 404 |
| `POST /plans/{plan_id}/regenerate` | optional `seed` | 200 plan section | 404; 200 + `edit-status` on Mealie error or not connected |

All success responses use the existing `_render_plan` (template `partials/plan_grid.html` for
HTMX, `pages/plan.html` otherwise). A non-HTMX POST also returns 200 with the full page, as T009's
save does (no 303), so tests read the response directly.

`_render_plan` gains optional `edit_status` and `options` (a `SlotOptions` view: slot key plus
`tuple[Recipe, ...]`) parameters. The save warning is computed from the plan status as in
`plan_view`, so it is shown for non-draft plans after an edit.

### UI (`partials/plan_grid.html`, section `#plan-grid`)

Per slot cell, below the existing content, a small form row (hidden when the plan is rendered
read-only; there is no read-only state, so always shown):
- `data-testid="swap-<date>-<meal>"`: link/button `hx-get` to `/options`, `hx-target="#plan-grid"`,
  `hx-swap="outerHTML"`, with a plain `href` for the full-page fallback. Label "Swap".
- `data-testid="clear-<date>-<meal>"`: form posting to `/clear` (`hx-post`, same target). Label
  "Clear". Not rendered for `empty` slots.
- When options are open for this slot: `<ul data-testid="slot-options">` with one
  `<li data-testid="option-<recipe_id>">` per recipe holding a form that posts `recipe_id` to
  `/swap`, button label is the recipe name. An empty list shows "No other recipe is allowed
  here".
- Empty slots show "Swap" only (labelled "Choose").

Below the grid, next to the Save form: a Regenerate form (`data-testid="regenerate"`) posting to
`/regenerate`, label "Regenerate". `<p role="status" data-testid="edit-status">` shows edit
messages (separate from `save-status`).

New testids (add, don't rename): `swap-<date>-<meal>`, `clear-<date>-<meal>`, `slot-options`,
`option-<recipe_id>`, `regenerate`, `edit-status`. The design standard file is protected from
Build; the QA/human follow-up adds them next to `save-status`/`save-warning` (see T009 QA).

### Messages (`web/messages.py`)

- `SWAP_NOT_ALLOWED = "That recipe can't be used in this slot"`
- `NO_SWAP_OPTIONS = "No other recipe is allowed here"`
- Reuse `MEALIE_NOT_CONNECTED`.

### Data model

No schema change. Uses existing `plans.seed`, `plan_slots.kind|mealie_recipe_id|recipe_name|
leftover_of_slot_id|save_status|save_error`.

## Approach

Pure rules in `domain/`, orchestration in services, SQL only in `PlanRepository`, handlers only
parse, call one service method and render (ADR-002).

**Pure domain, `domain/variety.py` (extend):**
- `swap_allowed(cooks: Iterable[date], day: date, no_repeat_days: int) -> bool`: true when every
  cook date `c` passes the one rule in the right direction: `is_allowed(c, day, n)` if `c <= day`
  else `is_allowed(day, c, n)`. This reuses `is_allowed` so history, in-plan and swap checks
  stay one rule (`x - c >= N`, N > 0; ADR-006 "Manual swaps offer only recipes the rule allows").
- `swap_options(recipes, day, no_repeat_days, history, plan_cooks, current_id)`: returns recipes
  sorted by name where `swap_allowed(history_date + plan_cooks[id], ...)` holds and
  `id != current_id`. `history` is the existing `last_cooks` mapping; `plan_cooks` maps recipe id
  to the dates of the plan's *other* `recipe` slots.

**Pure domain, new `domain/edits.py`:**
- `SlotState` frozen dataclass: `date`, `meal` (`str`), `kind` (`SlotKind`), `recipe_id`,
  `recipe_name`, `source: tuple[date, str] | None` (the cooked slot a leftover comes from).
- `apply_swap(states, key, recipe)`, `apply_clear(states, key)`: return a new tuple with that
  slot set to `recipe` kind or `empty` (source cleared).
- `recompute_leftovers(states, *, edited: key | None, people, mode, servings) -> tuple[SlotState,
  ...]`: one forward pass over `states` in (date, meal) order.
  - A `leftover` slot is kept only if its source slot is still kind `recipe` with the same recipe
    id; otherwise it becomes `empty` (source `None`). Sources always precede their target, so one
    pass is enough.
  - At the `edited` slot only, when it is kind `recipe`, its recipe has
    `leftover_portions(servings, people) >= people`, `mode` is not `none`, the target slot
    (`date + 1`, same meal for `same_meal`, lunch for `next_day_lunch`; reuse the target rule of
    `planner._target_indices`, exposed as a small public helper `leftover_target(slot, mode)` in
    `domain/slots.py` or `planner.py`) exists and is `empty`, the target becomes a `leftover` of
    that recipe with `source` set.
  - Clearing a leftover slot then leaves it `empty` with no refill: only the edited slot may
    claim, never a general re-fill.
  - `edited` swaps in a recipe while its previous leftover target still points at it: the stale
    leftover is emptied by the validity rule (recipe id differs) and may then be re-claimed
    because the target is `empty` by the time the edited slot's claim runs. Order inside the pass:
    emptying of stale leftovers whose source is the edited slot happens first, then the claim.

**Repository (`db/repositories.py`, `PlanRepository`):**
- Extract the slot-inserting half of `add` into `_add_slots(plan_id, slots)` (including the
  `leftover_of_slot_id` back-reference pass) and keep `add` behaviour identical.
- `slot(plan_id, slot_id) -> PlanSlot | None` (filter by both ids; None means 404).
- `replace_slots(plan_id, slots: Sequence[PlannedSlot])`: delete the plan's slots, `_add_slots`.
- `set_seed(plan_id, seed)`.
- `apply_states(plan_id, states)`: update changed rows (kind, recipe id, name,
  `leftover_of_slot_id` resolved from `source`), setting `save_status = pending` and
  `save_error = NULL` for each changed row (criterion 6).

**Services:**
- `services/planning.py`: lift `_history` into module function `history_for(client, start,
  no_repeat_days)`; `PlanService._history` calls it. Extract the planner call from `create` into
  `_generate(plan params, seed)` returning the `PlanOutcome` so `create` and `regenerate` share
  it. Add `PlanService.regenerate(plan_id, seed: int | None = None) -> bool`: returns False for an
  unknown plan; loads the plan, refreshes the library (`MealieError` propagates to the route),
  draws `secrets.randbits(32)` until it differs from `plan.seed` (an explicit `seed` is stored
  as given), rebuilds slots with `build_slots` from the stored `start/days/meals`, runs the same
  planner call with the stored `people` and `leftovers`, then `set_seed` and `replace_slots`,
  commit. Plan `status` is not touched.
- New `services/plan_editing.py`: `PlanEditService(session, library, client)`.
  - `options(plan_id, slot_id) -> SlotOptions | None`: plan and slot lookup; cached library;
    `history_for`; `plan_cooks` from the plan's other `recipe` slots; `swap_options`.
  - `swap(plan_id, slot_id, recipe_id) -> SwapResult` (`NOT_FOUND`, `NOT_ALLOWED`, `DONE`): calls
    the same option computation and requires `recipe_id` to be among the allowed ids, then
    `apply_swap` + `recompute_leftovers(edited=key)` + `apply_states`, commit.
  - `clear(plan_id, slot_id) -> bool`: `apply_clear` + `recompute_leftovers(edited=None)` +
    `apply_states`, commit.
  - Servings come from `LibraryService.cached()`; `people`, `leftovers` from the plan.
  - Never writes to Mealie (design standard: only save/approve write).
- `web/deps.py`: `get_plan_edit_service` and `PlanEditServiceDep`, wired like `get_plan_service`.

**Routes:** four handlers in `web/routes/pages.py`, one service call each, `MealieError` caught
once per handler into `edit_status=exc.user_message` with status 200. The router is already
guarded by `require_login` in `main.py`; no `main.py` change. A `slot_id` path param is an int.

**Templates:** `plan_grid.html` as in Design; `pages/plan.html` unchanged (it includes the grid).
`static/app.css`: minimal styling for the edit row if needed (no new JS; HTMX attributes only).

**Files affected:** `src/mealie_manager/domain/variety.py`, `domain/edits.py` (new),
`domain/planner.py` or `domain/slots.py` (public `leftover_target`), `db/repositories.py`,
`services/planning.py`, `services/plan_editing.py` (new), `web/deps.py`,
`web/routes/pages.py`, `web/messages.py`, `web/templates/partials/plan_grid.html`,
`web/static/app.css`, and tests below.

## Slices

1. **Domain rules.** `swap_allowed`, `swap_options` in `variety.py`; `leftover_target` helper
   (refactor `_target_indices` to use it with no behaviour change; T005/T007 unit tests stay
   green); `domain/edits.py` with `apply_swap`, `apply_clear`, `recompute_leftovers`. Unit tests.
2. **Repository.** `_add_slots` extraction, `slot`, `replace_slots`, `set_seed`, `apply_states`.
   Existing plan tests must still pass.
3. **Services.** `history_for` and `_generate` extraction in `planning.py`; `regenerate`;
   `PlanEditService`; `deps.py` wiring. Integration tests at service level using the route
   fixtures.
4. **Routes, messages, templates.** Four handlers, `_render_plan` parameters, `plan_grid.html`
   controls and options list, messages. Route integration tests.
5. **Full check.** `factory/validate all`; confirm no acceptance skip markers changed and the
   T009 save tests still pass with the edited grid.

## Test Plan

Unit (`tests/unit/test_variety.py`, new `tests/unit/test_edits.py`):
- `swap_allowed`: no cooks; cook exactly N days before (allowed) and N-1 (blocked); a later cook
  at N and N-1 days after; same-day cook blocked for N > 0; N = 0 with any cook blocked;
  boundaries N = 1, 365. (AC 1)
- `swap_options`: excludes the current recipe, orders by name, mixes history and plan cooks. (AC 1)
- `recompute_leftovers`: source cleared empties the leftover; source swapped to another recipe
  empties the stale leftover and, when the new recipe is capable and mode allows, re-claims it for
  the edited slot; non-capable recipe leaves target empty; target outside the plan or already
  `recipe` is not claimed; mode `none` never claims; a user-cleared leftover is not refilled by
  an edit elsewhere; leftover slots never claim. (AC 4)
- `leftover_target` for each mode, including date+1 outside the plan. (AC 4)

Integration (`tests/integration/test_plan_editing.py`, `FakeMealie`, `FixedClock`, explicit seeds,
helpers `post_plan`, `plan_id`, `page` from `tests/acceptance/helpers.py`):
- options: only allowed recipes listed (a recipe in Mealie history inside the window is absent,
  one cooked in the plan within N days is absent, current recipe absent); works with no
  connection. (AC 1, 8)
- swap success: slot shows the new recipe, `data-kind="recipe"`, `data-recipe-id`; HTMX request
  (`HX-Request: true`) returns the partial (no `<html>`), plain request returns the full page.
  (AC 2)
- swap 422: disallowed recipe (variety), unknown recipe id, the slot's own recipe; message text
  exact in `edit-status`; DB unchanged. (AC 2)
- clear: slot `empty` with the PRD text; clearing a leftover slot keeps its source. (AC 3, 4)
- clear or swap the source of a leftover (recipe with `servings=4`, 2 people, `same_meal`):
  leftover slot becomes `empty`; swapping in another capable recipe gives it a leftover. (AC 4)
- regenerate: seed differs, `start/days/people/meals/leftovers` unchanged, slot count unchanged;
  explicit `seed` field stored; unparseable seed ignored; Mealie not connected shows
  `MEALIE_NOT_CONNECTED` and leaves the plan. (AC 5, 8)
- T009 interaction: after saving, a swap resets that slot's `save_status` to `pending` and
  leaves plan `status` `saved`, the page still shows `save-warning`, and saving again behaves as
  before; the other slots keep their `saved` results. Regenerate on a saved plan resets all
  slots to `pending`, keeps `status`. (AC 6)
- Mealie error during regenerate (FakeMealie configured to fail) shows the message, plan
  unchanged. (AC 8)
- 404 for unknown plan, unknown slot, slot of another plan, on all four routes. (AC 7)
- Unauthenticated `client` (not logged in) gets a redirect to `/login` on all four routes.
  (AC 7)
- Existing `tests/integration/test_plan_routes.py`, `test_plan_leftovers.py`,
  `test_save_plan.py` and `tests/acceptance/test_f10_save_plan.py` stay unchanged and green. (AC 6)

No new `MealieClient` method, so no new `FakeMealie` handler or contract test. No browser test
(the browser suite covers only the critical flows in the testing standard).
`factory/validate all` runs lint, mypy strict and the whole suite. (AC 9)

## Risks

- **Leftover recompute rules are underspecified.** ADR-006 gives only "recomputed in one forward
  pass; source gone becomes empty". The claim-by-edited-slot rule is my reading; it avoids both
  "no leftovers after swapping in a big recipe" and "a cleared leftover reappears". Mitigation:
  the pure function is unit-tested exhaustively and the decision is recorded.
- **Editing a saved plan.** Mealie already holds entries from the earlier save; an edited slot
  re-saved adds a second entry (the T009 QA spec question: re-save duplicates). This task only
  resets slot status and relies on the existing warning; it does not delete or update Mealie
  entries (writes only happen in save).
- **Slot ids change on regenerate** (rows are replaced). Stale pages with old slot ids then get
  404 on edit; acceptable, and the re-rendered section carries the new ids.
- **History window uses the plan start**, as in plan creation, so a swapped-in recipe is checked
  against Mealie entries before the plan start only. Entries of the plan's own dates in Mealie
  (for example from an earlier save of this plan) are ignored by design, otherwise a saved plan
  would block its own recipes.
- **Large libraries** (500 recipes) make the options list long; sorted and unpaginated for now.
  Performance is trivial (pure filtering over the cache).
- **Extracting `_generate` and `_add_slots`** touches `create` and `add`; the seeded planner
  tests and `test_plan_routes.py` guard against drift.
- `design-standard` is protected from Build, so the new testids are listed in this plan only
  until a human adds them.

## Decisions

- Options and swap read the cached library and make no library refresh; regenerate refreshes
  like create. A swap should be fast and offline-tolerant; regenerate is a new plan generation
  and must see current recipes.
- The swap rule is symmetric (also blocks a recipe whose other cook is later within N days). The
  PRD says a recipe can be cooked on a day only if N days have passed since it was cooked; with
  edits in the middle of a plan, the later cook would otherwise violate the same rule.
- The slot's own current recipe is excluded from options and a POST of it is a 422: a swap to
  itself is a no-op and the task says "another library recipe".
- Any slot kind can be swapped or cleared; swapping a leftover slot makes it a normal cooked
  slot and detaches it from its source. The user may want a different meal where a leftover was.
- Only the edited slot may claim a leftover target, and only when the target is `empty`. This
  keeps ADR-006's forward pass while never undoing a user's clear.
- Edits do not change plan `status`; changed slots return to `pending` with the error cleared.
  The persisted status already drives the "already saved" warning, and a changed slot has no
  valid save result any more.
- Regenerate on a saved plan is allowed and resets every slot to `pending`, keeping `status`
  for the same reason.
- A disallowed swap responds 422 with the message in `edit-status` and re-renders the section;
  Mealie failures respond 200 with the message, matching T003/T004's "a failed connection is a
  result" rule.
- Non-HTMX edit POSTs return 200 with the full page, not 303, like T009's save.
- Regenerate takes an optional hidden `seed` for deterministic tests, parsed like the plan
  form's; otherwise a fresh seed always differs from the previous one.
- `swap`/`clear`/`options` live in a new `PlanEditService`; `regenerate` stays in `PlanService`
  because it shares the generation code with `create`.
- No schema change and no new dependency.
