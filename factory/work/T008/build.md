# T008 Build — Plan editing

Run: RUN-2026-11-30-T008-BUILD

## Summary

Implemented the plan's five slices.

- Domain: `swap_allowed` and `swap_options` in `domain/variety.py`. New `domain/edits.py` with `SlotState`, `apply_swap`, `apply_clear` and `recompute_leftovers`. `leftover_target` is now public in `domain/slots.py`, and the planner's `_target_indices` uses it with no behaviour change.
- Repository: `_add_slots` extracted from `add`. New `slot`, `replace_slots`, `set_seed` and `apply_states`. Changed rows go back to `pending` with `save_error` cleared.
- Services: `history_for` lifted out of `PlanService`, `_generate` shared by `create` and the new `regenerate`. New `PlanEditService` for options, swap and clear. It never writes to Mealie. `SlotView` gained an `id` field.
- Web: four routes in `web/routes/pages.py` (options, swap, clear, regenerate). `_render_plan` takes `edit_status`, `options` and `status_code`. `plan_grid.html` has Swap/Choose, Clear, the options list, Regenerate and `edit-status`. New messages `SWAP_NOT_ALLOWED` and `NO_SWAP_OPTIONS`. Small CSS for the edit row.
- New testids, not added to the protected design standard as instructed: `swap-<date>-<meal>`, `clear-<date>-<meal>`, `slot-options`, `option-<recipe_id>`, `regenerate`, `edit-status`.

## Files Changed

- `src/mealie_manager/domain/variety.py`
- `src/mealie_manager/domain/edits.py` (new)
- `src/mealie_manager/domain/slots.py`
- `src/mealie_manager/domain/planner.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/services/planning.py`
- `src/mealie_manager/services/plan_editing.py` (new)
- `src/mealie_manager/web/deps.py`
- `src/mealie_manager/web/messages.py`
- `src/mealie_manager/web/routes/pages.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`
- `src/mealie_manager/web/static/app.css`
- `tests/unit/test_variety_swap.py` (new)
- `tests/unit/test_edits.py` (new)
- `tests/integration/test_plan_editing.py` (new)

## Validation Evidence

First run of `factory/validate all`: lint failed (unused variable in my test), typecheck failed (an `Any` return in a test helper), tests passed. Fixed both in the test file and reran. This is validate-fix round 1 of 3.

Final run:

- `factory/validate all`: PASS (3/3)
  - lint: PASS (ruff check and format check, 106 files)
  - typecheck: PASS (mypy strict, 102 source files)
  - test: PASS, 541 passed, 36 skipped, 0 failed. The skips are the pending acceptance tests of other tasks and the contract tests that need `MEALIE_TEST_URL`.

## Acceptance Tests Enabled

None. The plan and the task file say "Acceptance tests: None". No `@pytest.mark.skip` marker was removed and `factory/backlog/acceptance.toml` has no T008 entry.

## Assumptions and Follow-ups

- The existing tests read the slot element's own text (for example "No recipe — find more or leave empty"). So the `slot-<date>-<meal>` testid moved from the `<td>` to an inner `<div>` that holds the same content. The edit controls sit in a sibling `<div class="slot-actions">` in the same cell, so slot text, `data-kind` and `data-recipe-id` are unchanged.
- The slot's own recipe is excluded from options whenever the slot has a recipe id, including leftover slots (plan Decisions: "the slot's own current recipe").
- Regenerate replaces slot rows, so slot ids change and stale pages get 404 on edit, as the plan's Risks say.
- Follow-up for QA or a human: add the six new testids to `factory/standards/design-standard.md` next to `save-status` and `save-warning`.
- Re-saving an edited saved plan adds a second Mealie entry (T009 question), as the plan's Risks note. This task does not change it.
