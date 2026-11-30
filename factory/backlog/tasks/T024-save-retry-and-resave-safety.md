# T024 — Save retry and re-save safety
Epic: E4
Milestone: M2
Depends on: T010
Size: M
Priority: 35
Acceptance tests: None

## Summary

Saving a plan twice, or after a partial failure, must not duplicate Mealie entries (T008 and T009
follow-ups). Today a re-save writes every slot again.

## Scope

In scope:
- Record per slot whether its Mealie entry was written (`saved` flag or the Mealie entry id), and on
  re-save write only slots that failed or were edited since; an edited slot replaces the old entry
  only if Mealie's API allows deleting it, otherwise the result says it was left in place. Decide in
  Plan using the pinned Mealie API and record it in an ADR-005 note.
- A double-submit guard on Save (disable the button on submit and ignore a repeat while a save is
  running).
- Skip creating a shopping list when the plan has no recipes to shop for; show the existing
  per-slot result for the rest.
- Make leftover rows go through the same `_writable` check as other slots, and remove the unused
  `clock` argument from `SaveService`.
- Add `save-status` and `save-warning` to the design standard's `data-testid` vocabulary is
  protected; do not edit it, list it in the notes for a human.
- Integration tests: save, fail one slot, re-save writes only that slot; re-save of an unchanged
  plan writes nothing; an all-leftover plan creates no list.

Out of scope: the product question of editing a plan after a save in Mealie itself.

## Acceptance Criteria

- [ ] After a partial failure, a second save writes exactly the failed slots (counted on
      `fake_mealie.writes`) and reports them.
- [ ] Saving an unchanged saved plan twice produces no additional Mealie writes.
- [ ] The AT-005 and AT-006 acceptance tests pass unchanged.
- [ ] `factory/validate all` passes.

## Notes

If Mealie offers no way to remove an entry, say so in the save result for edited slots instead of
silently leaving a stale one. That is the safest reading of "never lose data in Mealie".
