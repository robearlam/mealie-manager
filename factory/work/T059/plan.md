# T059 Plan — Card highlighting by canonical name

Task: T059
Run: RUN-2026-12-03-T059-PLAN
Date: 2026-12-03

## Goal

A suggestion card highlights every ingredient the plan already uses, compared by canonical name the
same way the plan's reuse is worked out (PRD 006 C10, ADR-012). The card keeps each ingredient's own
text, staples are never highlighted, and highlighting is visible to tests through
`data-shared="true"`.

Cause today: `PlanService._suggestion_views` sets `shared_keys = names_in & plan_keys`, which holds
resolved names, while `plan_grid.html` tests each raw key (`name in item.shared_keys`). A key whose
canonical name differs from its text is therefore never highlighted.

## Acceptance Criteria

1. With a provider, a plan cooking `chicken breast` and a suggestion listing
   `chicken breasts, diced` (labelled `chicken breast`) and `lentils`: only the chicken span has
   `data-shared="true"`; its text is the card's own ingredient key, not the canonical name.
2. Without a provider (removed after the plan is made), highlighting is by name: `rice` is shared,
   `lentils` is not.
3. A staple is never highlighted, including a staple key whose label's canonical name matches a
   name in the plan.
4. A shared span has `class="chip"` and `data-shared="true"`. Every other span has
   `class="pill-plain"` and no `data-shared` attribute at all (not `"false"`).
5. `suggestion-saving`, placement and the ingredient text and order are unchanged.
6. Cards match `factory/design/screens/web-suggestions.png` for ingredient pills (saffron chip with
   dot for shared, outlined pill for the rest), wrapping at desktop and phone width.
7. `factory/validate all` passes.

PRD acceptance tests: AT-050 (`tests/acceptance/test_f49_card_highlighting.py`, enabled by this
task); AT-018 (`tests/acceptance/test_f17_suggestion_saving.py`, unchanged and passing).

## Design

**UI.** In `partials/plan_grid.html`, the span inside `suggestion-ingredients` gains
`data-shared="true"` when `name in item.shared_keys`, under the same condition that picks `chip`.
Keep one `<span>` per ingredient, the trailing space between spans, and no `data-testid` on them
(AT-050 and the existing text assertions rely on this). No CSS change: `.chip`, `.pill-plain` and
`.suggestions .ingredients` already provide the mockup's look and wrapping.

**View model.** `SuggestionView.shared_keys` keeps its type (`frozenset[str]`) and now means: the
card's raw ingredient keys whose resolved name is in the plan.

**Domain.** New pure function in `domain/suggestions.py`:

```python
def shared_ingredients(
    keys: Iterable[str],
    labels: Mapping[str, IngredientLabel],
    staples: frozenset[str],
    plan_names: Collection[str],
) -> frozenset[str]:
    """The raw keys whose resolved name the plan already uses; staples never (C10)."""
```

It calls `resolve((key,), labels, staples)` for each key and keeps the key when the resulting name
is in `plan_names`. `resolve` already drops a key when the key or its canonical name is a staple, so
no separate staple rule is written. `staples` must already be normalised (`staple_set`).

No route, data model or integration contract changes.

## Approach

- `src/mealie_manager/domain/suggestions.py`: add `shared_ingredients`, importing `IngredientLabel`
  and `resolve` from `domain/ingredients.py` (which imports only `domain.models`, so no cycle).
- `src/mealie_manager/services/planning.py`, `_suggestion_views`: pass
  `shared_ingredients(row.ingredients, labels, ignore, plan_keys)` where `names_in & plan_keys` is
  passed now. Keep `names_in`; `suggestion_saving` still needs it. `labels`, `ignore` and
  `plan_keys` are already there. Without a provider `labels` is empty, so comparison is by name.
- `src/mealie_manager/web/templates/partials/plan_grid.html`: add the attribute.

Labels for suggestion keys are already stored by `ClassificationService.classify_suggestion` during
discovery, so viewing a plan needs no new request and no change to classification.

## Slices

1. `shared_ingredients` with unit tests.
2. Use it in `_suggestion_views`; add `data-shared="true"` in the template; add the integration
   staple test.
3. Delete both `@pytest.mark.skip(reason="pending: F49 card highlighting")` lines in
   `tests/acceptance/test_f49_card_highlighting.py` (nothing else; remove `import pytest` only if
   ruff reports it unused). Run `factory/validate all`.

## Test Plan

Unit, `tests/unit/test_suggestions.py`:

- raw key kept when its canonical name is in `plan_names` (returns the raw key) (criterion 1);
- unlabelled key matched by its own text, unmatched key left out (criterion 2);
- staple by raw key, with a label whose canonical name is in `plan_names`, left out (criterion 3);
- key whose canonical name is a staple, left out (criterion 3);
- empty keys and empty `plan_names` give an empty set.

Integration, `tests/integration/test_suggestion_saving_routes.py`:

- Staple with a matching label (criterion 3): set staples to `chicken stock` with `set_planning`;
  `fake_classifier.label("chicken stock", "chicken", perishable=False)`; library recipe
  `["chicken", "rice"]`; suggestion lines `["chicken stock", "rice"]`; one day. Assert the
  `chicken stock` span has `pill-plain` and no `data-shared`, and the `rice` span has `chip` and
  `data-shared="true"` (criteria 3, 4).
- The existing `test_chips_for_names_the_plan_uses_and_pills_for_the_rest` stays unchanged and
  covers the classes and card text (criteria 4, 5).

Acceptance: AT-050's two tests (criteria 1, 2); AT-018 unchanged (criterion 5).

Criterion 6: no layout or style change; check the card's pills against the mockup by inspection or a
browser screenshot at desktop and 390 px width. No new browser test.

## Risks

- A card for an approved or auto-imported suggestion that is now in the plan highlights all its
  non-staple ingredients, because they are in the plan. This is today's behaviour and is left as is.
- Two card keys with the same canonical name are both highlighted. This is intended: each is an
  ingredient the plan uses.
- The mockup shows a separate suggestions page with header and notice text the app does not have
  (suggestions are a section of the plan page). Those differences predate this task; only the
  ingredient pills are in scope.
- `data-shared` is not added to the design standard's vocabulary: the task's scope allows a note
  instead. Build should note it in its report for a later standards update: `data-shared="true"`
  on a highlighted ingredient span inside `suggestion-ingredients`.

## Decisions

- The raw-key matching lives in `domain/suggestions.py` as `shared_ingredients`, built on the shared
  resolver — it is unit-testable and keeps reuse logic out of the service and template.
- Non-shared spans omit `data-shared` rather than carry `"false"` — the task says others do not
  carry it.
- The design standard is not edited; the attribute is noted instead — the task's scope does not
  clearly permit editing standards.
- Highlighting on reviewed (approved, denied, auto-imported) cards keeps the current rule — how
  reuse is worked out is out of scope.
- The staple case is tested at unit and integration level, not by adding to the acceptance file —
  the delivering task only removes skip markers there.
