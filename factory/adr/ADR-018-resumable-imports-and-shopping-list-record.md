# ADR-018: Resumable imports and a record of recipes on the shopping list

Date: 2026-12-03

## Status

Accepted (RUN-2026-12-03-PROJECT-ARCHREV). Amended by ADR-021: ingredients are parsed after the
read-back.

Amends ADR-004 (`suggestions` and `plans` columns), ADR-005 (Save and Re-save: which recipes are
added to the list) and ADR-007 (Approve, Deny and allow-list import).

## Context

PRD 006 C8 and C9. An import and its read-back were one step, so a failed read-back lost the fact
that Mealie now holds the recipe. A save kept no record of which recipes reached the plan's list, so
a failed addition was never retried.

## Decision

**Import in two steps** (`services/suggestion.py`, still the one path for approve and auto-import).

- Revision `0010` adds nullable `suggestions.imported_slug` and `suggestions.readback_error`.
- If `imported_slug` is empty, call `create_from_url`. A failure behaves as today. On success store
  the slug and commit, before any other call.
- Then `get_recipe(imported_slug)`. A `MealieError` stores its `user_message` in `readback_error`
  and commits. The status stays `pending`; there is no new status value.
- With a stored slug, **Approve** only reads back and places. `create_from_url` is never called
  again. On success set `approved`, store `mealie_recipe_id` and clear `readback_error`. The usual
  placement rules apply.
- **Deny** on a pending suggestion with a slug answers "Already imported, so it can't be denied" and
  changes nothing.
- An auto-import whose read-back fails is not deleted. It counts towards the run's suggestions and
  claims its target like any pending suggestion. It adds no run note.
- The card shows "Imported <title>, but couldn't read it back from Mealie: <error>. Approve again to
  finish" while `readback_error` is set (`data-testid="suggestion-readback"`, inside the card, with
  `role="status"`). The message is not repeated in `suggestion-status`. **Approve and import** and
  **Deny** stay on the card.
- Regenerate deletes suggestions as today, slug included. The recipe is then an ordinary library
  recipe.

**Shopping-list record** (`services/save.py`).

- Revision `0011` adds `plans.listed_recipe_ids` (JSON list, not null, default `[]`). It backfills
  each plan that has a `mealie_list_id` with the distinct `mealie_recipe_id`s of its `recipe` slots
  whose `save_status` is `saved`. Other plans stay empty.
- The recipes to add are the distinct recipe ids of `recipe` slots with `save_status = saved`, in
  slot order, that are not in `listed_recipe_ids`. This replaces the rule based on rows written in
  this save.
- Each successful `add_recipe_to_list` appends the id and commits at once. A failure appends
  nothing.
- "Nothing new to save" requires no pending slot, no stale entry and no recipe to add.
- The record is per plan. Slot edits and Regenerate never remove ids from it.
- A plan is `saved` only when every entry is saved, no stale entry remains and no recipe is left to
  add.

## Consequences

- If the recipe is deleted in Mealie before the read-back succeeds, that suggestion never finishes.
  It stays until Regenerate.
- An addition that times out after Mealie applied it is sent again on the next save. Mealie merges
  the items, so quantities may double. This cannot be told apart from a failure.
- An import request that times out after Mealie created the recipe stays as today (out of scope).
- Old plans may still be partial because of a list failure before the upgrade. Their saved recipes
  are treated as on the list.

## Alternatives Considered

- **A new `imported` suggestion status:** every place that treats `pending` (claims, Deny, cards)
  would need the second value for the same behaviour.
- **Reuse `suggestions.mealie_recipe_id` for the slug:** it holds a recipe id, not a slug.
- **Find the recipe by `orgURL` on the second Approve:** the PRD asks for the stored slug, and a
  library scan is slower and can match an older copy.
- **A flag per slot:** slot rows are recreated by Regenerate, which would forget what is on the list.
- **A nullable column meaning "old plan, old rules":** keeps two save paths for good.
