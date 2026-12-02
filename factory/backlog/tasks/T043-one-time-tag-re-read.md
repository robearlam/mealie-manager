# T043 — One-time tag re-read
Epic: E14
Milestone: M5
Depends on: None
Size: M
Priority: 15
Acceptance tests: AT-033

## Summary

Recipes cached before the meal-fit upgrade have no tags until edited in Mealie, because the refresh
only re-reads recipes whose `dateUpdated` changed. The first plan generation after this release
re-reads every recipe's tags and categories once, then the app goes back to re-reading only changed
recipes. (ADR-014; PRD N2.)

## Scope

In scope:
- Alembic revision `0008_tags_reread_flag.py` (batch mode for SQLite): `app_settings.tags_reread_done`
  boolean, default false. Model and repository follow. A migration test upgrades a 0007 database and
  checks the no-autogenerate-diff check.
- `LibraryService.refresh(full_detail: bool = False)` re-reads every recipe's detail (tags and
  categories) when true, regardless of `date_updated`, and reports whether any per-recipe fetch
  failed. Planning passes `full_detail = not tags_reread_done`. The flag is set only after a
  refresh with no failures. A failed or partial refresh leaves it unset (tried again on the next
  plan) and never blocks the plan.
- Test support: fixture `reset_tags_reread` in `tests/conftest.py` that sets the flag to false and
  empties the saved copies' tags and categories (the state the previous release left). Unit and
  integration tests for `refresh(full_detail=True)`, the flag and the failure path.

Out of scope: any change to what counts as a changed recipe in normal refreshes; reading tags from
the list endpoint.

## Acceptance Criteria

- [ ] AT-033 is enabled (`skip` markers removed, nothing else changed) and passes.
- [ ] The migration test passes and a fresh database matches the models.
- [ ] After the first plan the flag is true. The second plan makes no recipe-detail requests for
      unchanged recipes.
- [ ] A detail failure during the re-read still gives a plan, leaves the flag false, and the next
      plan tries again.
- [ ] `factory/validate all` passes.

## Notes

A fresh install runs the full read once on an empty cache, which is harmless.
