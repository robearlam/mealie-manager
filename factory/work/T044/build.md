# T044 Build — Model picker browser flow and smoke tests

Run: RUN-2026-12-02-T044-BUILD

## Summary

- Added `test_model_picker_flow[1280]` and `[375]`: check, choose and save, Change model then
  Cancel (with reload), Change model then Save (with reload), same-origin requests.
- `_check_fits` now also measures `main select` and `#ai-providers input` at 375 px, and asserts
  that no card status line spills out of its card.
- The smoke tests use the recommended model only (`_recommended_model`), with no fallback.
- Fixed a phone layout defect in `app.css`. In the column layout, the flex bases of
  `.summary-main`, `.confirm-prompt p` and `.summary-card [role="status"]` became heights. The
  status line overflowed the card over the Planning section, and the card and remove prompt had
  large blank gaps. They are now `flex: none` below 640 px. This also fixes the Mealie card, which
  shares these classes.

**Not verified: criterion 10's "reports 9 skipped".** The plan's
`env -u ANTHROPIC_API_KEY -u OPENAI_API_KEY -u GEMINI_API_KEY uv run pytest tests/smoke -m smoke`
was denied by the session's permissions. Without it there was no guarantee that the shell holds no
provider key, so the smoke tests were not executed. Only collection was checked (9 collected). The
env-var skip code (`_key`) is unchanged. A human, or a session allowed to run that command, should
confirm the 9 skips.

Observed and not fixed (outside the plan's layout-defect list of overflow, overlap, clipping and
targets under 44 px), for QA to judge against criterion 11:

- In the add form (and the Mealie form), fields and buttons have no vertical gap: "API key" label,
  input and "Check key" touch.
- At 1280 px, inputs and selects stop short of the panel's full width.
- At 1280 px in the Change model state, Save and Cancel are top-aligned with the "Model" label,
  not with the select.
- The remove prompt's confirm button uses the primary (green) style.

Screenshots of the states at both widths were reviewed against the plan's Design list. The
temporary screenshot lines were removed before the commit. The images remain in
`/tmp/t044-shots/`, outside the repository.

## Files Changed

- `tests/browser/test_settings_cards.py`
- `tests/smoke/test_llm_providers.py`
- `src/mealie_manager/web/static/app.css`

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (203 source files); test pass,
  1523 passed, 18 skipped, 9 deselected.
- `uv run pytest tests/browser/test_settings_cards.py -q`: 7 passed. The spill assertion failed
  on 2 tests at 375 px before the CSS fix.
- `uv run pytest tests/unit/test_smoke_layout.py -q`: 2 passed (file unchanged).
- `uv run pytest tests/smoke -m smoke --collect-only -q`: 9 tests collected, none executed.
- Keyless smoke run: not run (command denied, see Summary).

## Acceptance Tests Enabled

None (the task lists none).

## Assumptions and Follow-ups

- Live proof that each recommended model completes classification and web search is the human smoke
  run with real keys. A failure is reported for a decision.
- The layout observations above are candidates for a follow-up task.

## Standards Additions

None.
