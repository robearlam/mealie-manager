# T021 Build: Approve and deny browser flow

Run: RUN-2026-12-01-T021-BUILD

## Summary

Added one Playwright test, `tests/browser/test_suggestions.py`, that drives the whole flow through the UI against `live_server`. It does first-run setup, saves the Mealie connection, links the Anthropic provider and makes it active, then generates a plan with the form defaults. The plan has exactly two pending suggestions, and `fake_mealie.writes` is empty at that point. The test approves the first and checks that its placement slot has `data-kind="recipe"` and a `data-recipe-id` equal to the imported recipe's id, and that the recipe's `org_url` is the suggested URL. It denies the second and checks `data-status="denied"`, that no Approve or Deny form remains, and that no recipe in `fake_mealie.recipes` has its URL.

All locators use `data-testid` through `tid()`. The only exceptions are the field `#id` selectors and button names the existing browser tests already use. There is no `time.sleep` and no `networkidle` (grep confirmed). The test's call time was 0.61 s. No template defect appeared, so no template change and no integration test were needed. The plan's heading structure was fine, and `factory-verify headings build.md` worked.

## Files Changed

- `tests/browser/test_suggestions.py` (new)
- `factory/work/T021/build.md` (this record)

No CI changes.

## Validation Evidence

- `uv run pytest tests/browser/test_suggestions.py --durations=3`: 1 passed in 1.58 s.
- `factory/validate all`: PASS (3/3).
  - lint: pass (ruff check and format check).
  - typecheck: pass (mypy strict, 155 source files).
  - test: pass, 1034 passed, 17 skipped, 3 deselected. The contract tests skipped because `MEALIE_TEST_URL` is unset.

## Acceptance Tests Enabled

None. T021 lists no PRD acceptance tests. The F06 and F07 acceptance tests already cover this behaviour over HTTP.

Assumptions and follow-ups:
- The test approves the first suggestion in DOM order and asserts that its `data-placement` is not `none`. This is deterministic with the default form and the four-recipe library.
- No follow-ups.
