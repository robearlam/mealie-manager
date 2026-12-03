# T056 Plan — Auto-import slots and Find more

Task: T056
Run: RUN-2026-12-03-T056-PLAN
Base commit: c9dd3cb43234bc27000b27c1143991eaab4f09dc

## Goal

Within one discovery run, each auto-import is aimed using the slots as they really are after the
previous one, so it never targets a slot that leftovers have taken. **Find more** and the suggestion
status line show on every plan while AI is on, even when the plan has no suggestions (PRD 006 C3,
C4; ADR-019 "Discovery state").

## Acceptance Criteria

1. AT-043 (`tests/acceptance/test_f42_auto_import_slots.py`) is enabled and passes. 12-01 is the
   first import, 12-02 is a leftover, 12-03 is the second import, and no "has changed" text appears.
2. AT-044 (both tests in `tests/acceptance/test_f43_find_more.py`) is enabled and passes.
3. After a placed auto-import, later URLs in the same run are placed against slot states read from
   the database, with the imported recipe's resolved names counted under its Mealie id.
4. Virtual placements of this run's pending suggestions are re-applied after that reload, except on
   a slot that is now a leftover.
5. Claimed slots (including pre-existing pending targets) stay claimed. The search target is not
   recomputed.
6. A rendered plan has exactly one `find-more` element while AI is on, with and without
   suggestions, and none when no provider with a model is linked.
7. With no suggestions there is no `suggestions` element. A `suggestion_status` message still shows
   once as `suggestion-status`.
8. Find more with nothing to search for (suggestion count 0, no empty slot) makes no finder call
   and no test-scrape, answers 200, and shows no `discovery-status`.
9. At desktop and phone width, suggestion cards are unchanged from today. The Find more button sits
   below the cards (or below the notices when there are none), above the plan actions on phones,
   is at least 44px high on phones and causes no horizontal scroll.
10. `factory/validate all` passes.

## Design

### UI (`web/templates/partials/plan_grid.html`)

Order after `discovery-status`:

```
{% if plan.suggestions %}
<section id="suggestions" data-testid="suggestions"> h3 + ul (unchanged) </section>
{% endif %}
{% if suggestion_status %}<p role="status" data-testid="suggestion-status">…</p>{% endif %}
{% if ai_enabled %}<form … data-testid="find-more"> button "Find more" </form>{% endif %}
```

- The status line and the form move out of the section. Each appears once in the template, and the
  old `{% elif suggestion_status %}` branch goes.
- Keep every form attribute (`action`, `hx-post`, `hx-target="#plan-grid"`, `hx-swap`,
  `hx-disabled-elt`) and the button class `btn btn-secondary`.
- No route change: `ai_enabled` (`web/deps.py` `set_ai_enabled`) is already true only for a
  provider with a model.
- No CSS change expected. `#plan-grid > *` already gives full width, zero margin and the grid gap,
  and the phone media query already sets 44px on buttons.
- `design/screens/web-suggestions.png` shows the cards but no Find more control, and draws a
  separate page the app does not have. Do not build that page, its header or footer.

No data model, route surface or integration contract change.

## Approach

All service work is in `src/mealie_manager/services/suggestion.py`.

1. `_Run` gets `virtual: dict[SlotKey, tuple[str, str]]` (key to fake id and title), default empty.
   It holds only this run's pending suggestions.
2. Split the current `_Run.extend` so that setting a slot state to `RECIPE` with an id and title is
   a small helper (`_put`). `extend(names, title, key)` keeps today's behaviour (claim, fake id
   `web:<stored>`, names into `resolved`, `_put`) and also records `virtual[key]`.
3. New `_Run.reload(states, key, recipe_id, names)`:
   - `claimed.add(key)` (the auto-import's own target stays claimed, as today)
   - `resolved[recipe_id] = names`
   - `states = states` (the fresh dict)
   - for each `virtual` entry, `_put` it unless the fresh state at that key is `SlotKind.LEFTOVER`.
     `virtual` itself is not pruned.
4. `_import_and_apply` returns `tuple[ReviewResult, str | None]`: the imported recipe id when it
   was placed, else `None` (also on failure). `approve` still uses only element 0.
5. `_consider`:
   - Auto-import path: on failure, unchanged. If not placed, add the note as today. Count
     `stored += 1`. If placed (recipe id returned and `choice.slot` not None), call
     `run.reload(self._states(run.plan_id), choice.slot, recipe_id, names)`. Never call `extend`
     for an auto-import.
   - Pending path: `stored += 1`, then `extend` as today.
   - Keep functions near 40 lines by extracting the auto-import branch into its own method.
6. New private `SuggestionService._states(plan_id) -> dict[SlotKey, SlotState]` built from
   `self._plans.slots(plan_id)` with the existing `_state`; `_start` uses it for its `states` too.
   `slot_ids` is not rebuilt (an edit keeps slot rows).

`names` is the suggestion's `fit.names` (what placement already used), not a re-resolve of the
imported detail. `plan_keys`, `seen`, `slot_ids` and the target are untouched. The reload happens
after `editor.swap` has committed, so it only reads and holds no write transaction over a network
call. `domain/` does not change.

## Slices

1. Service: items 1 to 6 above, with the new tests in `tests/integration/test_suggestion_service.py`.
   Remove the skip marker in `test_f42_auto_import_slots.py`.
2. Template: move the status line and the form. Add the route tests. Remove both skip markers in
   `test_f43_find_more.py`.
3. Check the plan page at desktop and phone width, with and without suggestions. Run
   `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1 | AT-043: remove only the skip marker |
| 2, 6, 7 | AT-044: remove only the skip markers |
| 3 | AT-043; integration (service): two allow-listed pages with leftovers "same meal next day", asserting the second row's `target_slot_id` is day 3 and its placement `fill` |
| 4, 5 | integration (service), new: a pending (unlisted) suggestion followed in the same reply by a placed allow-listed import, then another pending one. The third never takes the first's slot or the import's slot |
| 4 (leftover exception) | integration (service), new: leftovers "same meal next day", 3 empty days. Reply order is pending (takes day 1), allow-listed (takes day 2, makes day 3 a leftover), then a third URL. The third gets no `fill` target |
| 4 (leftover over a virtual slot) | integration (service), new: unit-style test of `_Run.reload` with a `virtual` key whose fresh state is `LEFTOVER` (stays leftover) and one whose fresh state is `EMPTY` (becomes the fake recipe again). An end-to-end order where leftovers land on a claimed slot is not needed |
| 5 (target) | existing tests of counts and shortfall in `test_suggestion_service.py` stay green |
| 6, 7 | integration (`test_suggestion_routes.py`): `len(find-more) == 1` with suggestions; with none, one `find-more` and no `suggestions`; Deny/approve messages still show once as `suggestion-status` |
| 8 | integration (`test_suggestion_routes.py`): set suggestion count 0, plan one day filled from the library, post find (plain and HX). `fake_finder.calls == []`, no test-scrape request, 200, no `discovery-status`, `find-more` present |
| 9 | manual check in Build/QA; existing browser tests stay green |

Existing coverage for the new route cases required by the testing standard (404, unauthenticated)
is already in `test_suggestion_routes.py`; no route is added. `test_find_more_is_hidden_without_a_provider`
stays unchanged.

## Risks

- `_import_and_apply` is also changed by T057 (which depends on this task). Keep the signature
  change small.
- A placed auto-import that swaps a leftover source empties its leftovers. The reload picks this up,
  and a later URL may then fill those slots. This is intended.
- A pending suggestion whose target became a leftover keeps its stored target, and approving it later
  shows the existing "has changed" message. Re-targeting stored rows is out of scope.
- The session factory uses `expire_on_commit=False`. The reload sees the swap because it ran in the
  same session; edits made by another request during a run are not a goal here.

## Decisions

- Reload only after a placed auto-import — ADR-019 says "after an auto-import is placed", and an
  unplaced one changes no slot.
- The imported recipe's `resolved` entry uses the suggestion's `fit.names` — it is what placement
  and classification already worked out; the new Mealie ingredient keys have no labels yet.
- "The run's pending suggestions" means those stored by this run; earlier pending ones stay claimed
  only, as today — they never had a virtual placement.
- The status line and the `find-more` form sit after the `suggestions` section in all cases — one
  copy of each in the template.
- The mockup check covers the existing cards and the placement of Find more only — the mockup has no
  Find more control, and its separate page is outside this task.
