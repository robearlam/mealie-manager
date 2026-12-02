# T041 — Change model on the provider card
Epic: E13
Milestone: M5
Depends on: T040
Size: M
Priority: 20
Acceptance tests: AT-031

## Summary

The provider card gets **Change model** (**Choose model** when none is stored). It fetches the key's
list again with the stored key and shows the same dropdown with the current model selected. Save
stores the choice, Cancel changes nothing, and a rejected stored key leaves the card unchanged.
(ADR-014; PRD C2.)

Design: factory/design/screens/settings.png

## Scope

In scope:
- `GET /settings/providers/{provider}/model`: `choices_for_stored` fetches with the stored key and
  renders `provider-model-select` with the stored model selected (if still listed, else the default
  selection), `provider-model-save` and `provider-model-cancel`. A rejected stored key re-renders
  the card unchanged with "<Provider> rejected the API key" in `provider-<name>-status`.
- `POST /settings/providers/{provider}/model`: `change_model` revalidates the model against a fresh
  list (422 with `error-model` if not listed), updates `chosen_model` only, and returns the card.
  `GET /settings/providers` is Cancel.
- `provider-change-model` on a card with a model, `provider-choose-model` on one without. The
  HTMX swap target and the Remove confirm step are unchanged.
- Service and route integration tests, including the rejected key and the unlisted model.

Out of scope: the error messages for a model that fails during search (T042).

## Acceptance Criteria

- [ ] AT-031 is enabled (`skip` markers removed, nothing else changed) and passes.
- [ ] After Change model and Save, the next web search and classification use the new model.
- [ ] Cancel and a rejected stored key leave the stored model and the card unchanged.
- [ ] A provider with no model can pick one through Choose model, which removes the plan page's
      `model-notice`.
- [ ] The key is never shown or echoed (`••••` plus last 4 only).
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes

Reuse the dropdown partial from T040.
