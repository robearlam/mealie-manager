# T018 — Approve and deny suggestions
Epic: E6
Milestone: M2
Depends on: T017
Size: M
Priority: 50
Acceptance tests: AT-011, AT-013

## Summary

The user reviews the queue: approving imports the recipe into Mealie and fills its slot, denying
remembers the URL for good (PRD features 7 and 9).

## Scope

In scope:
- `POST /suggestions/{id}/approve`: `create_from_url`, fetch the new recipe, add it to the recipe
  cache, set status `approved` and `mealie_recipe_id`, and apply it to `target_slot_id` if the
  variety rule still allows it; otherwise it stays available as an option and a status message says
  why. A Mealie failure leaves the suggestion `pending` with the error shown.
- `POST /suggestions/{id}/deny`: add the normalised URL to `denied_urls`, set `denied`, leave the
  slot untouched. `POST /plans/{plan_id}/suggestions/find` runs discovery again for a plan (skipping
  URLs already suggested or denied).
- `POST /settings/denied-urls/clear` with a settings section showing the count; cleared URLs may
  be proposed again.
- A second approve of an already approved suggestion, or an unknown id, does not import twice
  (404 for unknown, no write for repeat).
- Enable AT-011 (`test_f07_import_approval.py`) and AT-013 (`test_f09_never_invent_web.py`) by
  deleting their skip markers, nothing else. Integration tests for each route: success,
  unknown id, unauthenticated redirect, Mealie failure, repeat approve.

Out of scope: allow-listed auto-import (T019), the browser flow (T021).

## Acceptance Criteria

- [ ] An approved recipe exists in `fake_mealie.recipes` with `org_url` equal to the suggested
      URL, and the slot then shows it.
- [ ] A denied URL never reappears as `pending` on any later plan until cleared.
- [ ] While pending, `fake_mealie.writes` contains nothing about the suggestion.
- [ ] No text from the finder other than the URL is stored (a test whose reply contains a full
      recipe checks the `suggestions` table and Mealie).
- [ ] The AT-011 and AT-013 tests pass with unchanged assertions; `factory/validate all` passes.

## Notes

Approval is the only user-initiated Mealie write besides saving a plan. Keep it in
`services/suggestion.py` so the design standard's list of writers stays true.
