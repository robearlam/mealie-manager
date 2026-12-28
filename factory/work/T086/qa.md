# QA Review — T086: Steady the browser plan waits and tighten the level tests

Task: T086
Run: RUN-2026-12-29-T086-QA
Date: 2026-12-29
Base: b852ac137b843666b0e7cf77ac0aef63a98b7cdf (head d1776de)

## Verdict

Pass With Minor Issues

All criteria are met. Three Low findings, none blocking.

## Acceptance Criteria Review

Criteria are numbered as in the plan, which covers the task's four.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | One `wait_for_plan` helper (30 s), used by every wait for the plan after a run | Met | `tests/browser/conftest.py:50-60`. Searched `tests/browser` for Make plan, Regenerate, `plan-grid`, `to_have_url` and `run-overlay`: every row of the plan's table uses the helper, and URL and Find more assertions follow it. The only other `plan-grid` assertions are `test_restyle.py:61` (plan already loaded) and `test_run_overlay.py:168` (run held). Regenerate sites see the overlay before calling the helper (`test_run_flows.py:96`, `test_run_overlay.py:165`). The 5 s held-run state waits are issue 1. |
| 2 | No assertion removed or loosened | Met | The diff removes only grid-visible and overlay-gone lines that the helper asserts. URL assertions are moved, not dropped. The existing chips-and-figure agreement assertion stays. |
| 3 | Regenerate test, both cases, holds the run, posts `seed`, asserts the result | Met | `test_plan_insights.py:104-131`. `2 of 2` before; the HTMX job runs before the only plan read; two `High calorie` chips and `0 of 2` after. An unchanged plan would fail. |
| 4 | HTMX swap test asserts both chips and the figure | Met | `test_plan_insights.py:144-152`, also asserts the reply is a partial. |
| 5 | Approve chips-and-figure test runs full-page and HTMX | Met | `test_plan_insights.py:168-185`. |
| 6 | `plan-preferences` still shown after an HTMX swap and clear | Met | `test_plan_insights.py:155-165`. |
| 7 | Recipe prompt test asserts the reply shape | Met | `test_llm_classification_parser.py:237-240`; passes against the real prompt. |
| 8 | Browser tests pass three times in a row; `factory/validate all` passes | Met | I ran `factory/validate all` once (PASS 3/3) and then `factory/validate test` twice: three consecutive full-suite runs, browser tests included, each 2220 passed, 61 skipped. I could not run `uv run pytest tests/browser` on its own; the three isolated runs (35 passed each) rest on the build record. |
| 9 | No `src/` change, dependency, retry plugin or skip | Met | `git diff --stat` lists only nine files under `tests/`; no skip marker added. |

No mockup is named by the task, so no screen comparison applies. `.github/` and acceptance test files are unchanged.

## Correctness Pass Findings

| Finding | Resolution |
|---|---|
| 1. `test_run_flows.py:62`, `_expect_states` waits use the 5 s default while the real worker runs | Spec question, non-blocking (issue 1). The code is as described. The plan and decision log deliberately leave held-run step waits alone. No timeout occurred in any run. |
| 2. `test_run_flows.py:53`, the held search gives up after 10 s | Spec question, non-blocking (issue 2). Same recorded decision. It needs step waits, overflow check and screenshot to exceed 10 s together. |
| 3. `test_plan_insights.py:165`, preference-line test would pass if swap or clear changed nothing | Confirmed, Low (issue 3). |

## Issues

| # | Severity | Blocking | Issue | Why it does not block |
|---|---|---|---|---|
| 1 | Low | No | `tests/browser/test_run_flows.py:62`: run-step waits keep the 5 s default, so `run-step-search` = `running` could time out on a loaded machine. Criterion 1's wording names "overlay" assertions, but these check a held run's steps and are not waits for the plan. | Pre-existing and left out of scope by a recorded decision. |
| 2 | Low | No | `tests/browser/test_run_flows.py:53`: the held search fails the run if not released within 10 s. | Pre-existing, same decision; needs an unusually slow machine. |
| 3 | Low | No | `tests/integration/test_plan_insights.py:155-165`: only `plan-preferences` is checked, so a clear that did nothing would still pass this test. | The criterion asks only that the line stays. The swap's effect is asserted by the test sharing its helper, and clearing over HTMX by `test_clearing_a_slot_refreshes_the_level_figure[htmx]`. |

The decision for issues 1 and 2 is in the decision log (stage QA).

### Follow-ups

One candidate task, "Harden the held-run browser waits": give `_expect_states` and the search release in `test_run_flows.py` longer timeouts (release longer than the step waits combined), and have the preference-line test also assert that the cleared slot is empty. Worth doing with the next change to these tests, or if either browser wait ever times out.

## Test Coverage Review

- Browser waits (criteria 1 and 2): covered by the browser suite and review of the diff. The longer timeout cannot be proved by a test; three clean runs make the flake less likely, not impossible.
- Regenerate (criterion 3): both cases would fail if regenerate left the plan unchanged.
- Swap, approve and preference line (criteria 4 to 6): each has a test through the routes, using the shared fakes. No new subclass or stand-in of an internal interface; `run_launcher` is replaced as the testing standard allows.
- Prompt keys (criterion 7): the exact reply shape is asserted, so dropping any of the three keys fails.
- These are test-only changes, so "fails without the change" does not apply to product code.
