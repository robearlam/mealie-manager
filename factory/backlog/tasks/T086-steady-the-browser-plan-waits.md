# T086 — Steady the browser plan waits and tighten the level tests
Epic: E34
Milestone: M18
Depends on: T084, T085
Size: S
Priority: 10
Acceptance tests: None

## Summary

The browser tests stop failing by chance under full-suite load, and three weak spots in the M17
tests are closed. `main` was red once after T085 and the factory stalled for eight hours; a later
run at the same commit passed.

## Scope

In scope:
- Every browser-test wait for the plan grid after Make plan or Regenerate goes through one helper in
  `tests/browser/conftest.py` with a longer timeout than Playwright's 5 s default.
  `tests/browser/test_plan_layout.py:36` failed this way in the T085 QA run.
- `test_regenerate_keeps_the_level_figure_in_step_with_the_chips[htmx]`: hold the run with
  `app.state.run_launcher`, finish it before reading the plan, post a seed, and assert the resulting
  chips and figure (T084 QA issues 1 and 2).
- Add the HTMX swap and full-page approve cases for chips and figures, and one test that
  `plan-preferences` is still shown after a swap or clear over HTMX (T083 and T084 QA).
- The recipe classification prompt tests assert the `calorie`, `protein` and `cost` keys of the
  reply shape (T085 QA).

Out of scope: any change under `src/`, retries or re-run plugins, new dependencies, skipping a test.

## Acceptance Criteria

- [ ] No browser test waits for the plan grid after a run with the default timeout.
- [ ] No assertion is removed or loosened.
- [ ] The regenerate test never reads a plan while its run is unfinished, and fails if regenerate
      changes nothing for the seed used.
- [ ] `uv run pytest tests/browser` passes three times in a row, and `factory/validate all` passes.

## Notes

If a failure turns out to be a fault in the app rather than a slow wait, record it in the build
record and do not hide it with a longer timeout.
