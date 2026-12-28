# QA Review — T084: Show level chips and preference figures on the plan

Task: T084
Run: RUN-2026-12-28-T084-QA
Date: 2026-12-28
Base: a92c2340355e2efae9530db7bb97c0d5797d2e2e (Build commit bdceb4f)

## Verdict

Pass With Minor Issues

No blocking issue. The production code meets the acceptance criteria. The three non-blocking
issues are all about how strong the new tests are.

`factory/validate all` reproduced: PASS (3/3). Lint clean, mypy clean (287 source files), tests
2185 passed, 73 skipped, 12 deselected. Contract tests skipped because `MEALIE_TEST_URL` is not set.
No criterion depends on them.

## Acceptance Criteria Review

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | AT-078 and AT-079 pass; only skip markers removed | Met | Both enabled in `acceptance.toml` and passing. The F77 diff is marker deletions only. The F78 diff also drops `import pytest`, which the markers alone used (recorded Build decision; no assertion changed). No other acceptance file was touched. |
| 2 | Recipe slot chips, order, text and `(est.)` | Met | `domain/insights.py` `level_chips` iterates `Preference` in enum order; `plan_grid.html:38` renders inside the `slot-...` element. Unit tests cover every measure, level and source. |
| 3 | No chip for an unknown level, leftover or empty slot | Met | `services/planning.py:428-430` fills chips only for recipe rows with an id; unknown measures are skipped. F78 leftover test and F77 not-known test. |
| 4 | One figure per ticked preference, `N of M meals ...` | Met | `preference_figures` counts recipe slots for M and the wanted level for N; `plan_grid.html:13`. Unit tests cover `0 of 0`, repeats, a missing recipe and AI levels. |
| 5 | No preferences: no chip, no figure | Met | Both functions return `()`. F78 no-preference test. |
| 6 | Refresh after swap, clear, regenerate, approve, with and without HTMX | Met | Chips and figures are derived in `PlanService.get` at every render and drawn by the one partial. Clear is tested both ways, regenerate without HTMX, approve with HTMX, swap by F78. See issues 1 and 3 for the gaps in the tests. |
| 7 | Neutral chips, token colours and radii, light and dark | Met | `app.css:702-719` uses `--line`, `--surface-sunk`, `--ink`, `--radius-pill`; no saffron, beet or dot. All three colour tokens have dark values. Padding and type sizes match the existing `.chip` literals. Checked from the CSS; the colours were not compared visually. |
| 8 | No sideways scroll at 375 px with all three ticked | Met | `tests/browser/test_plan_layout.py::test_level_chips_and_figures_fit_a_phone_in_light_and_dark` passes. |
| 9 | `factory/validate all` passes | Met | Reproduced, see Verdict. |

The task names no mockup (the screens predate these chips and figures), so `factory/validate screens`
was not run. The diff changes nothing under `.github/`.

## Correctness Pass Findings

1. `tests/integration/test_plan_insights.py` regenerate test, HTMX case: **confirmed** (test defect,
   issue 1). `pages.py:432-436` starts the run through `launch_in_thread`, which the `app` fixture
   does not replace, and the test GETs the plan without waiting. The case can read the old plan, so
   it does not prove a refresh after an HTMX regenerate. The intermittent error it predicts did not
   occur in this validation run. Classed non-blocking, not a production defect.
2. Same test, no seed posted: **confirmed** (issue 2). The route accepts `seed` and none is sent, so
   `planning.py:254` draws a random one. The only assertion, figure agrees with chips, also holds
   for an unchanged plan. The suggested expected result of two High calorie chips was not verified.

## Issues

All non-blocking.

1. **Medium** — `tests/integration/test_plan_insights.py`,
   `test_regenerate_keeps_the_level_figure_in_step_with_the_chips[htmx]`: leaves a background run
   unfinished and reads the plan while it may still be running, against the testing standard's rule
   for background plan runs. Does not block: the behaviour is right (the same render serves both
   paths), the full-page case exercises it, and the assertion holds for either the old or new plan,
   so it is not expected to fail at random. Fix: set `app.state.run_launcher` to a list and run the
   held job before the GET.
2. **Low** — same test: no explicit seed, and it would pass if regenerate changed nothing. Does not
   block: no criterion depends on which recipes are chosen. Fix: post a seed and assert the expected
   chips and figure.
3. **Low** — no test covers an HTMX swap or a full-page approve for chips and figures. Does not
   block: both go through the same `PlanService.get` and `plan_grid.html` as the tested paths.

## Test Coverage Review

- Criteria 2 to 5: unit tests in `tests/unit/test_insights.py` plus AT-078 and AT-079. They would
  fail without the change, since the functions and test ids did not exist.
- Criterion 6: clear (full page and HTMX), regenerate (full page; the HTMX case is weak, issue 1),
  approve (HTMX), swap (F78). Gaps in issue 3.
- Criteria 7 and 8: the browser test checks visibility and overflow in light and dark. Neutrality
  and token use rest on review of the CSS.
- The new tests use the shared fakes and define no subclass or stand-in of an internal interface.
  `FakeMealie`'s `ScrapeResult` gained `calories` and `protein` under the names the testing standard
  fixes.

## Follow-ups

One candidate task, "Tighten the level chip refresh tests":

- Hold the HTMX regenerate run and finish it before reading the plan (issue 1).
- Post a seed to regenerate and assert the resulting chips and figure (issue 2).
- Add the HTMX swap and full-page approve cases (issue 3).
