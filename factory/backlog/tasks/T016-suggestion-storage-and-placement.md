# T016 — Suggestion storage and placement
Epic: E6
Milestone: M2
Depends on: T010
Size: M
Priority: 65
Acceptance tests: None

## Summary

Where a web suggestion lives in the database and the pure rule that decides which plan slot it
would fill or replace (PRD feature 6, ADR-007 steps 7).

## Scope

In scope:
- Alembic revision adding `suggestions` (`id`, `plan_id` FK cascade, `url`, `domain`, `status`
  pending|approved|denied|auto_imported, `title`, `servings`, `ingredients` JSON, `target_slot_id`
  FK nullable, `placement` fill|swap|none, `mealie_recipe_id`) and `denied_urls` (`url` PK,
  `denied_at`) per ADR-004. Use the `UtcDateTime` type already in place for timestamps.
- Repository functions: add, list for a plan, get, set status, delete for a plan, add, check and
  clear denied URLs.
- `domain/suggestions.py`: `place(suggestion_ingredients, plan slots, variety rule inputs)` returns
  `fill` with the slot (an empty slot variety allows), else `swap` with the slot whose replacement
  gives the lowest distinct-ingredient count if strictly lower than now, else `none`. Ties break by
  slot order. Staples are ignored as everywhere else.
- Unit tests: empty slot wins over swap; swap only when strictly better; `none` when equal or
  worse; a fill blocked by the no-repeat window or in-plan spacing falls through; leftover slots
  are never targets; `no_repeat_days=0`.
- Integration test: suggestions are deleted with their plan; denied URLs round-trip and clear.

Out of scope: calling the LLM, scraping and queue rendering (T017), approve and deny (T018).

## Acceptance Criteria

- [ ] `place` is pure, in `domain/`, and imports nothing from `db`, `services` or `web`.
- [ ] Every row of the placement truth table above has a unit test.
- [ ] The migration upgrades a database holding M1 data and `alembic check` reports no drift.
- [ ] `factory/validate all` passes.

## Notes

Reuse the variety checks from `domain/variety.py` rather than copying them; if they are private to
the planner, expose a small function and test it. The `denied_urls` rule normalises URLs with
`domain/domains.normalise_url` (T014) at the call site in T018, so this task stores whatever it is
given.
