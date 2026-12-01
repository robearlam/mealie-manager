# T031 Build record

Run: RUN-2026-12-01-T031-BUILD

## Summary

Added `tests/browser/test_restyle.py` with four Playwright tests (all `@pytest.mark.browser`, using `live_server`, `setup_and_login`, `commit_plan_field`, `tid`):

- focus: Tab reaches `nav-logout` and `nav-plan` (bounded to 15 presses); computed outline is `solid` and `2px`.
- phone: at 375px the plan page has no horizontal scroll and the slot cells of day 1 and day 2 share a left edge with the second below the first.
- dark: `body` background differs between emulated light and dark.
- origins: every request on `/settings` and the plan page is from the live server origin (`data:` and `blob:` ignored), and at least one `.woff2` was requested.

All four passed first time (2.9 s for the file), so no restyle defect was found and no CSS or template changed. No sleeps, `networkidle` or `wait_for_timeout`. Selectors are `data-testid` plus the existing form field ids. Slot test ids were checked against `partials/plan_grid.html`, `nav-*` against `base.html`.

Not done: the manual visual pass against the five mockups (slice 4). It needs a throwaway screenshot script and visual comparison, which I did not run in this session. No differences are recorded, and this is not evidence that none exist. It needs a reviewer or a follow-up pass.

## Files Changed

- `tests/browser/test_restyle.py` (new)
- `factory/work/T031/build.md`

## Validation Evidence

- `uv run pytest tests/browser/test_restyle.py --durations=5`: 4 passed in 2.87 s.
- `factory/validate all` (first run): lint FAIL (PT018 on a combined assert in the new file); typecheck pass; test pass, 1110 passed, 17 skipped, 3 deselected. Fixed by splitting the assert.
- `factory/validate all` (final): lint PASS, typecheck PASS (166 source files), test PASS (1110 passed, 17 skipped, 3 deselected). RESULT: PASS (3/3).

## Acceptance Tests Enabled

None. The task turns on no PRD acceptance tests; AT-001 to AT-018 pass unchanged as regression guards.

Assumptions and follow-ups: the visual pass above is outstanding. Plan decisions not in `factory/decisions.md` (dark-mode test checks body background only; throwaway screenshot script outside the repo) are carried forward as noted by the orchestrator. No CI changes, no standards additions.
