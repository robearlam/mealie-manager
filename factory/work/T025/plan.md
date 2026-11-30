# T025 Plan: Planner cut-off surfacing

Run: RUN-2026-11-30-T025-PLAN. Task: `factory/backlog/tasks/T025-planner-cutoff-surfacing.md` (Epic E3, Milestone M2, depends on T010).

## Goal

Tell the user when the planner stopped searching early (`PlanOutcome.exhaustive` is false) by showing "Approximate plan: the search was cut short" on the plan page, and keep that flag across reloads. Also close the planner gaps T005 and T007 left: `plan_meals` normalises staples itself, the leftover-empties test becomes exact, a new unit test covers empties and distinct count pulling in different directions, and the `staple_set` tests move to `test_ingredients.py`. The search speed does not change.

## Acceptance Criteria

1. A plan generated with a tiny search budget (node budget 1 on a library that cannot be searched in one node) is stored with `exhaustive = false`. Its plan page, on first view and on reload, has an element with `data-testid="plan-approximate"`, `role="status"` and the exact text `Approximate plan: the search was cut short`.
2. A plan the planner finished exhaustively has no `plan-approximate` element, on first view and on reload.
3. `POST /plans/{id}/regenerate` re-evaluates the flag from the new result: an approximate plan regenerated exhaustively loses the message, and the reverse gains it.
4. The flag is stored in `plans.exhaustive` through a new Alembic revision `0002`. Plans that exist before the migration read as exhaustive, so no old plan shows the message.
5. `plan_meals` returns the same `PlanOutcome` whether `staples` arrives raw (`[" Salt ", "Black  Pepper"]`) or already normalised (`{"salt", "black pepper"}`). `PlanService` no longer calls `staple_set`.
6. `test_empties_do_not_count_leftover_slots` asserts the exact slot kinds for a fixed seed, with no `or`.
7. A new unit test builds a library where the fewest-distinct-ingredient plan has an empty slot and the zero-empties plan costs more ingredients, and asserts that the planner picks the zero-empties plan with the expected `(empties, distinct)`.
8. The `staple_set` test lives in `tests/unit/test_ingredients.py`, and `tests/unit/test_planner.py` no longer holds it.
9. The 500-recipe performance tests in `tests/integration/test_planner_performance.py` still pass under 10 s, unedited.
10. AT-003, AT-004 and AT-008 pass unchanged; `factory/validate all` passes.

PRD acceptance tests this task touches: AT-003 (F04), AT-004 (F05) and AT-008 (F12). All three are already enabled and must pass unchanged. No pending acceptance test is turned on.

## Design

### UI

`partials/plan_grid.html` gains one paragraph inside `<section id="plan-grid">`, before the `save_warning` line, so the full page and the HTMX swap render the same markup:

```
{% if not plan.exhaustive %}<p role="status" data-testid="plan-approximate">{{ approximate_text }}</p>{% endif %}
```

The text comes from a new constant in `web/messages.py`, passed by `_render_plan` as `approximate_text`, like `no_recipe_text`. The element is absent when `plan.exhaustive` is true. `plan-approximate` is a new testid, so the design standard's vocabulary needs it added. That file is protected, so this is recorded for a human.

### HTTP routes

No new route. `GET /plans/{id}`, `POST /plans/{id}/regenerate`, the edit routes and the save route all render through `_render_plan`, so they all show or omit the message from the stored flag.

### Data model

`plans.exhaustive`: `Boolean`, `NOT NULL`, `server_default` true. New revision `src/mealie_manager/db/migrations/versions/0002_plan_exhaustive.py` (`down_revision = "0001"`) calls `op.add_column("plans", sa.Column("exhaustive", sa.Boolean(), server_default=sa.true(), nullable=False))`. SQLite accepts an `ADD COLUMN` with a constant default, so no batch mode is needed. `downgrade` drops it with `op.batch_alter_table` (SQLite). `db/models.py`: `Plan.exhaustive: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())`.

### Integration contracts

None. No Mealie or LLM change.

### Planner API

`plan_meals(recipes, slots, staples: Collection[str], seed, ...)` keeps its signature and its `Collection[str]` type. The first step of its body is `staples = staple_set(staples)`, imported from `domain.ingredients`. This is a domain-to-domain import, so the layer rule holds. `staple_set` is idempotent, so callers that pass normalised sets give the same result.

## Approach

- `domain/planner.py`: normalise staples at the top of `plan_meals`; the docstring says raw or normalised input is accepted.
- `services/planning.py`:
  - Drop the `staple_set` import and pass `settings.staples` straight to `plan_meals`.
  - Import `MAX_NODES` from `domain.planner` and pass `max_nodes=MAX_NODES` explicitly in `_generate`. The service reads the module constant on each call, so an integration test can lower the budget with `monkeypatch.setattr("mealie_manager.services.planning.MAX_NODES", 1)`. No constructor change.
  - `create` passes `exhaustive=outcome.exhaustive` to `PlanRepository.add`.
  - `regenerate` calls a new `PlanRepository.set_exhaustive(plan_id, outcome.exhaustive)` next to `set_seed`.
  - `PlanView` gains `exhaustive: bool = True` after `slots`, and `get` fills it from `plan.exhaustive`.
- `db/models.py`, `db/repositories.py`, the new migration: as in Data model. `add` gets a keyword-only `exhaustive: bool = True`.
- `web/messages.py`: `PLAN_APPROXIMATE = "Approximate plan: the search was cut short"`, in a "Planner cut-off (F04)" group. The wording is not in the PRD.
- `web/routes/pages.py`: `_render_plan` passes `approximate_text=PLAN_APPROXIMATE`.
- Manual edits (swap, clear) keep the stored flag. The flag describes how the generator finished, and edits do not rerun it.
- Tests: see the Test Plan.

Files touched: `src/mealie_manager/domain/planner.py`, `services/planning.py`, `db/models.py`, `db/repositories.py`, `db/migrations/versions/0002_plan_exhaustive.py` (new), `web/messages.py`, `web/routes/pages.py`, `web/templates/partials/plan_grid.html`, `tests/unit/test_planner.py`, `tests/unit/test_ingredients.py`, `tests/unit/test_planner_leftovers.py`, `tests/integration/test_plan_routes.py`, `tests/integration/test_migrations.py`.

## Slices

1. Domain: normalise staples inside `plan_meals`. Move the `staple_set` test to `test_ingredients.py`. Add a raw-vs-normalised staples unit test. Add the empties-versus-distinct test and tighten `test_empties_do_not_count_leftover_slots`. Remove `staple_set` from the service call.
2. Persistence: `Plan.exhaustive`, migration `0002`, `PlanRepository.add` and `set_exhaustive`, `PlanView.exhaustive`. Add the migration test.
3. Web: message constant, `_render_plan` argument, template paragraph. Add the integration route tests (approximate shown, absent, reload, regenerate).
4. Run `factory/validate all`, with the performance test and AT-003, AT-004 and AT-008 included; fix lint and types.

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | Integration (`test_plan_routes.py`): monkeypatch `mealie_manager.services.planning.MAX_NODES` to 1 and create a plan over four recipes for three slots (the same shape as `test_node_budget_stops_after_first_dive`). The `POST /plans` response page and a following `GET /plans/{id}` both contain `plan-approximate` with the exact text. The stored `Plan.exhaustive` is false. |
| 2 | Integration: the same request without the monkeypatch (tiny library, exhaustive) has no `plan-approximate` element on create or reload. |
| 3 | Integration: regenerate an approximate plan with the budget restored and assert the element is gone. The reverse case, a normal plan regenerated under `MAX_NODES=1`, asserts it appears. |
| 4 | Integration (`test_migrations.py`): upgrade to `0001`, insert a plan row, upgrade to head, and assert the row's `exhaustive` is true and a fresh `add` default is true. Also assert head is `0002`. If the existing migration test already walks to head, extend it rather than duplicate it. |
| 5 | Unit: `plan_meals(salted, slots, [" Salt "], 1) == plan_meals(salted, slots, {"salt"}, 1)` as whole `PlanOutcome`s, and a multi-word case (`"Black  Pepper"` against `"black pepper"`). The existing `test_multiword_staple_is_ignored` is changed to pass the raw string. |
| 6 | Unit: `test_empties_do_not_count_leftover_slots` becomes `assert _kinds(outcome) == [SlotKind.RECIPE, SlotKind.LEFTOVER, SlotKind.EMPTY]` with `assert outcome.empties == 1`, seed 1. With one recipe (servings 4, people 2, `same_meal`) the only reachable best plan cooks Big first (an empty is chosen only when no recipe is free, and later equal-cost leaves are pruned). So the result does not depend on the seed. Build confirms by running it for seeds 0-5 and records the result. |
| 7 | Unit: people 2, `same_meal`, three dinners, no repeat window. Library: `Big` (servings 4, keys p, q, r, s), `Small1` (servings 2, key x), `Small2` (servings 2, key y). The fewest-ingredients plan is `Small1`, `Small2` and one empty (empties 1, distinct 2). The zero-empties plan is Big, its leftover and one small recipe (empties 0, distinct 5). Assert `(empties, distinct) == (0, 5)`, kinds are one of `[RECIPE, LEFTOVER, RECIPE]` or `[RECIPE, RECIPE, LEFTOVER]`, and the cooked set contains `Big`. Parametrised over seeds 0-4. |
| 8 | `tests/unit/test_ingredients.py` has `test_staple_set_normalises`; `test_planner.py` has no `staple_set` test and imports `staple_set` only if another test still needs it. |
| 9 | `tests/integration/test_planner_performance.py` runs unchanged and passes. The extra normalisation is one `frozenset` build per call. |
| 10 | `factory/validate all`, with `tests/acceptance/test_f04_*`, `test_f05_*` and `test_f12_*` unedited. |

## Risks

- A leftover test that is "exact for a fixed seed" would be brittle if tie-breaking changed. The chosen scenario has one recipe, so the result does not depend on the rng. The empties-versus-distinct test accepts the two valid orders.
- If the real search finishes exhaustively on the integration library even at `max_nodes=1`, the test would fail to show the message. The first dive is exempt from the budget, and the unit test with four recipes and three slots already returns `exhaustive=False` at `max_nodes=1`. Reuse that shape.
- Patching `services.planning.MAX_NODES` works only because `_generate` reads the name at call time. Moving the constant to a default argument would silently break the seam, so a comment names it as the test hook.
- `ADD COLUMN ... NOT NULL` needs a server default on SQLite, and the default is `sa.true()`. Without it the migration would fail on a database with existing plans, so the migration test inserts a row first.
- The design standard's `data-testid` vocabulary does not list `plan-approximate`. Protected file; a human must add it. No test reads the standard.

## Decisions

- The flag is stored on `plans` as `exhaustive` (default true) instead of being recomputed on view, because the planner is time-budgeted and a reload cannot reproduce its result.
- Pre-existing plans read as exhaustive: there is no record of how they finished and a false warning on old plans is worse than none.
- Manual swap and clear keep the stored flag. It describes the generation, and edits do not change how the search ended. Regenerate resets it.
- The test hook is the module constant `services.planning.MAX_NODES`, passed to `plan_meals` on each call, rather than a new constructor argument on `PlanService`, which keeps `deps.py` and the app factory unchanged.
- `plan_meals` keeps `Collection[str]` as the staples type and normalises internally, so existing callers and tests keep working.
- The message sits in `messages.py` and is passed to the template like `no_recipe_text`, as the task notes ask, and it is a `role="status"` element so assistive tech announces it.
- The new empties-versus-distinct test uses leftovers, because that is the case T007's QA noted as untested (a leftover slot lowers empties without adding ingredients).
- Out of scope, as the task states: per-node search speed, and recording `distinct` or `nodes`.
