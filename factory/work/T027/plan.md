# T027 Plan: Plan insights, summary bar, shared chips and servings line

Run: RUN-2026-12-01-T027-PLAN. Task: `factory/backlog/tasks/T027-plan-insights-summary-chips-and-servings.md` (Epic E8, Milestone M3, depends on T026). Binding: ADR-010 (plan insights), ADR-002 (layers), ADR-006 (keys and staples), the design standard.

## Goal

Add the pure `domain/insights.py` (`plan_insights`, `suggestion_saving`, `format_saving`) and three read-only plan displays that use it: a summary bar (to buy, shared, from leftovers) above the grid, shared-ingredient chips with `×N` inside each recipe slot, and a `serves S · cooking for P` line inside each recipe slot. Nothing about planning, saving, suggestions, routes, schema or stored data changes. Visual design belongs to T028, so only minimal classes are added.

## Acceptance Criteria

- [ ] AT-015 (`test_f14_plan_summary.py`), AT-016 (`test_f15_shared_chips.py`) and AT-017 (`test_f16_servings_line.py`) have their `@pytest.mark.skip` lines removed and nothing else changed, and pass.
- [ ] Summary: `summary-to-buy`, `summary-shared`, `summary-leftovers` each hold only a number. For the A + D library, 2 dinners, `leftovers=none`: `5`, `3`, `0`. Adding `salt` to both recipes changes nothing. A leftover slot raises `summary-leftovers` and adds no to-buy and no shared. The same figures show on `GET /plans/{id}` after create.
- [ ] `summary-review` is an `<a href="#suggestions">` shown only when the plan has suggestions; the suggestions `<section>` has `id="suggestions"` (the existing `data-testid="suggestions"` stays).
- [ ] Chips: each recipe slot shows one `shared-<key>` element per non-staple key of its recipe that two or more cooked meals use, text `<key> ×N` (U+00D7, no stray whitespace). No chip on leftover or empty slots, none for staples, none when nothing is shared.
- [ ] Servings line: every recipe slot contains `serves S · cooking for P` (U+00B7), or `cooking for P` when the recipe has no servings. `slot-note` keeps its test id and text. Leftover slots keep the literal `Leftovers: <name>`.
- [ ] The figures refresh after create, reload, swap, clear, regenerate, approve and deny (all renders go through `PlanService.get`); an integration test covers clear and regenerate.
- [ ] `domain/insights.py` imports nothing from `services`, `web`, `clients` or `db` (a unit test checks the module's imports).
- [ ] `to_buy` equals the planner's own `distinct` for a generated plan (unit or integration test).
- [ ] AT-001 to AT-013 pass unchanged (AT-004 and AT-006 match slot text with `in`); `factory/validate all` passes.

PRD acceptance tests this task turns on: AT-015, AT-016, AT-017. `suggestion_saving` and `format_saving` are built and unit-tested here, but AT-018 (T030) stays pending.

## Design

### UI

Markup only; no new CSS beyond what keeps it readable (T028 styles it). Use class names from the design standard vocabulary (`summary`, `chip`, `slot`) so T028 can style without touching templates.

`plan_grid.html`, inside `<section id="plan-grid">`, between `<h2 data-testid="plan-heading">` and the table:

```
<div class="summary" data-testid="plan-summary">
  <p><span data-testid="summary-to-buy">{{ plan.insights.to_buy }}</span> ingredients to buy</p>
  <p><span data-testid="summary-shared">{{ plan.insights.shared | length }}</span> shared</p>
  <p><span data-testid="summary-leftovers">{{ plan.insights.leftovers }}</span> from leftovers</p>
  {% if plan.suggestions %}<a href="#suggestions" data-testid="summary-review">Review</a>{% endif %}
</div>
```

Labels sit outside the numbered span. Label wording follows `factory/design/design.md` and the plan mockup if it differs (Build checks `factory/design/screens/plan*.html`); tests only read the numbers. Singular/plural of the label ("1 ingredient to buy") is a template `if` on the count.

Inside each recipe slot `<div data-testid="slot-...">`, after the recipe name and the existing `slot-note`:

```
<small class="slot-servings">{% if slot.servings %}serves {{ slot.servings }} · {% endif %}cooking for {{ plan.people }}</small>
{% if slot.shared %}<ul class="chips">{% for key, count in slot.shared %}<li class="chip" data-testid="shared-{{ key }}">{{ key }} ×{{ count }}</li>{% endfor %}</ul>{% endif %}
```

Chip text is written on one line with no inner whitespace so `Element.text` equals `peppers ×2`. The recipe-name branch is only the `elif slot.recipe_name` branch with `kind == "recipe"`; the leftover branch is untouched. The multiplication sign and middle dot are written as literal characters in the template (UTF-8) or `&times;`/`&middot;` entities; both render the same. The suggestions section becomes `<section id="suggestions" data-testid="suggestions">`.

### HTTP routes

None added or changed. Every plan render already goes through `PlanService.get`, so the new context (`plan.insights`, `slot.shared`, `slot.servings`) is available to `pages/plan.html`, the HTMX partial, and all edit, save, regenerate and suggestion responses.

### Data model

None. Figures are derived on every render (ADR-010); no migration.

### Integration contracts

None. No Mealie or LLM change, so no `FakeMealie` or contract change.

### Domain API (`domain/insights.py`)

```
@dataclass(frozen=True, slots=True)
class PlanInsights:
    to_buy: int
    shared: frozenset[str]
    shared_counts: Mapping[str, int]   # stored as a sorted tuple[tuple[str, int], ...] to stay frozen
    leftovers: int

def plan_insights(slots, recipe_keys, staples) -> PlanInsights
def suggestion_saving(slots, recipe_keys, staples, suggestion_keys, placement, target) -> int
def format_saving(delta: int) -> str
```

- `slots: Sequence[SlotState]` (from `domain/edits.py`), `recipe_keys: Mapping[str, Collection[str]]` (recipe id to ingredient keys, same shape `domain/suggestions.place` uses), `staples: Collection[str]` normalised with `staple_set`.
- `shared_counts` is a `tuple[tuple[str, int], ...]` sorted by key, with a `count_for(key)` helper or a `dict` view property, because frozen dataclasses with `slots=True` should not hold a mutable dict; `shared` is the frozenset of keys with count >= 2.
- Counting: recipe slots only, a recipe in two slots counts twice, staples dropped from every figure, a recipe id missing from `recipe_keys` contributes no keys. `leftovers` counts `SlotKind.LEFTOVER`.
- `suggestion_saving`: `placement` is `Placement`, `target` is `SlotKey | None`. `NONE` or `target is None` returns 0. `FILL` adds the suggestion's non-staple keys to the union of cooked slots. `SWAP` removes the target slot from the cooked slots, then adds the keys. Result is `new_to_buy - current_to_buy`.
- `format_saving(delta)`: `+N ingredient(s) to buy` with `ingredient` singular for N=1, then `−N ...` with `chr(0x2212)`, and `no change to the shopping list` for 0.

## Approach

1. `domain/suggestions.py`: promote the private `_union` to a public `union_keys` (rename plus its two callers in the same file) so insights reuses the one definition of "distinct non-staple keys over cooked slots" instead of duplicating it. No behaviour change.
2. `domain/insights.py`: the module above, importing only `domain.edits`, `domain.ingredients`, `domain.models`, `domain.suggestions` and the standard library.
3. `services/planning.py`: in `PlanService.get`, build `recipe_keys = {r.id: r.ingredient_keys for r in self._library.cached()}` (the same cache already read for servings), the slot `SlotState`s from the rows (leftover `source` is not needed for counting, so `None`), and `staples = self._settings.get().staples`; call `plan_insights`. Extend `SlotView` with `servings: int | None = None` and `shared: tuple[tuple[str, int], ...] = ()` (defaulted, so other constructors are unaffected); extend `PlanView` with `insights: PlanInsights | None = None`... made non-optional with a default empty `PlanInsights` so the template can read it unconditionally. Per-slot `shared` is `sorted((key, counts[key]) for key in recipe_keys[id] if key in shared)` for recipe slots only. A swap or clear changes stored rows only, and `get` recomputes, so no edit-service change.
4. `templates/partials/plan_grid.html`: the summary block, servings line, chips and `id="suggestions"` above.
5. Remove the 12 `skip` markers in the three acceptance files (`test_f14_plan_summary.py`: 5; `test_f15_shared_chips.py`: 4; `test_f16_servings_line.py`: 4; the helper `pytest` import stays used or is removed only if it becomes unused, which ruff will flag; removing an unused import is not a test change).

Files: `src/mealie_manager/domain/insights.py` (new), `src/mealie_manager/domain/suggestions.py`, `src/mealie_manager/services/planning.py`, `src/mealie_manager/web/templates/partials/plan_grid.html`, `tests/unit/test_insights.py` (new), `tests/integration/test_plan_insights.py` (new), the three acceptance files. Optionally a few lines in `app.css` for `.chips` (list reset, inline) only if the unstyled list is unreadable; colours and sizes from tokens only.

## Slices

1. `union_keys` rename in `domain/suggestions.py`; run the existing suggestion unit tests.
2. `domain/insights.py` plus `tests/unit/test_insights.py` (red then green).
3. Wire `PlanService.get` (view model fields) with a quick integration assertion on `PlanView`.
4. Template: summary bar, `id="suggestions"`, servings line, chips.
5. Enable AT-015, AT-016, AT-017; fix until green; run AT-004 and AT-006 and the plan/edit integration tests to check slot text matching.
6. Integration test for clear and regenerate; planner agreement test.
7. `factory/validate all`.

## Test Plan

Unit (`tests/unit/test_insights.py`, no DB or app):
- PRD example: A + D in two recipe slots gives to_buy 5, shared {peppers, rice, soy sauce}, counts all 2, leftovers 0.
- Staples (`salt`, `olive oil` in both recipes) change no figure and never appear in `shared`.
- A recipe in two slots: its keys count 2 and are shared; to_buy counts it once.
- Leftover and empty slots add nothing to to_buy or shared; leftovers counts them.
- Empty plan and plan of only empty slots: all zero. Recipe id unknown to the mapping: no keys, no crash.
- `suggestion_saving`: FILL adds only new keys (+N); SWAP removing a recipe whose keys only it needed gives a negative delta; SWAP where the suggestion shares everything gives 0 or negative; NONE returns 0; staples in the suggestion do not count.
- `format_saving`: `+1 ingredient to buy`, `+3 ingredients to buy`, `−1 ingredient to buy`, `−2 ingredients to buy` (U+2212), and `no change to the shopping list`.
- Import purity: the module source (via `ast`) imports nothing from `services`, `web`, `clients`, `db`.
- Agreement: build recipes, run `plan_meals` with a fixed seed, convert `outcome.slots` to `SlotState`, and assert `plan_insights(...).to_buy == outcome.distinct`.

Integration (`tests/integration/test_plan_insights.py`, real SQLite, `FakeMealie`):
- Create, then clear one of two recipe slots through the route (with `HX-Request` and without): `summary-to-buy`, `summary-shared` and chips match the remaining recipe (shared 0, no chips). Regenerate with a seed keeps summary equal to what the stored slots imply (recompute from the page's slot recipe ids).
- Swap to a recipe with shared ingredients updates chips.

Acceptance: AT-015, AT-016, AT-017 enabled and passing; AT-001 to AT-013 (notably AT-004 and AT-006) unchanged and passing. Browser tests are not added (T031).

Final: `factory/validate all`.

## Risks

- Slot text matching in AT-004 and AT-006 (`in` on slot text) could break when the servings line and chips add text; Build runs them after slice 4. The existing text stays in place and the new text is added after it.
- Whitespace inside chips and summary spans would fail exact text asserts; keep the templates compact and check the helper's `Element.text` stripping.
- `shared-<key>` test ids contain spaces (`shared-soy sauce`); Jinja autoescape handles quotes, and keys come from Mealie so never `|safe`.
- Test seeds with leftovers (`seed=3`, `same_meal`) assume the planner picks the stew for the first dinner; those tests already exist and encode that, so a mismatch is a test-data question for Build to report, not to rewrite.
- Renaming `_union` touches `domain/suggestions.py`; limit to the rename, covered by the existing suggestion tests.

## Decisions

- `plan_insights` takes a `recipe_keys` mapping in addition to slots and staples (task text shows `(slots, staples)`) — `SlotState` carries no ingredient keys, and the mapping matches `place()` in `domain/suggestions.py`.
- `suggestion_saving` takes `suggestion_keys`, `placement` and `target` instead of a suggestion object — the domain has no suggestion model, and passing primitives keeps `domain/` free of the service view type.
- Promote `_union` to public `union_keys` in `domain/suggestions.py` rather than reimplementing it — one definition of the distinct-keys rule, as ADR-010 requires reuse of the placement logic.
- Compute figures in `PlanService.get`, not in the routes or edit service — every render path already uses `get`, so all refresh cases are covered with one change.
- Frozen result holds `shared_counts` as a sorted tuple of pairs — keeps the dataclass immutable and deterministic.
- Servings line is shown when `servings` is truthy (0 treated as missing) — matches `leftover_portions` and `serving_note`, which treat 0 and None as unknown.
- Servings line is formatted in the template from `slot.servings` and `plan.people`, per ADR-010 — no domain helper needed.
- Summary label wording follows the design mockup; tests only assert the numbers — the task fixes test ids and number-only elements, not the labels.
