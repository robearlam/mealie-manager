# Task Plan — T086: Steady the browser plan waits and tighten the level tests

Task: T086
Run: RUN-2026-12-29-T086-PLAN
Date: 2026-12-29

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

The browser tests stop failing by chance when the full suite loads the machine, because every wait
for the plan after a run goes through one helper with a long timeout. Three weak spots in the M17
tests are closed: the regenerate level test, missing swap, approve and preference-line cases, and
the recipe prompt's level keys. Only files under `tests/` change.

## Acceptance Criteria <!-- required -->

1. `tests/browser/conftest.py` has one helper, `wait_for_plan(page)`, with a 30 s timeout. Every
   browser-test wait for the plan after Make plan or Regenerate uses it (every row of the table
   under Approach). No URL, overlay or in-grid assertion with the 5 s default runs before it while
   the run may still be going.
2. No assertion is removed or loosened. Each replaced wait is still asserted, by the helper or by
   the same line moved after it.
3. `test_regenerate_keeps_the_level_figure_in_step_with_the_chips`, both `full-page` and `htmx`:
   holds the run with `app.state.run_launcher` (HTMX case), runs the job before any read of the
   plan, posts `seed`, and asserts two `High calorie` chips and `0 of 2 meals low calorie`. The
   plan before regenerate is asserted as `2 of 2 meals low calorie`.
4. An HTMX swap test asserts the swapped slot's chip, the other slot's chip and the figure.
5. The approve chips-and-figure test runs both full-page and HTMX.
6. A test asserts `plan-preferences` still reads `Lower calorie` after an HTMX swap and after an
   HTMX clear.
7. The recipe classification prompt test asserts the reply shape with `calorie`, `protein` and
   `cost`.
8. `uv run pytest tests/browser` passes three times in a row and `factory/validate all` passes.
9. No change under `src/`, no new dependency, no retry plugin, no skipped test.

PRD acceptance tests turned on: none.

## Design <!-- required -->

No UI, route, data model or CLI change. The only new interface is in
`tests/browser/conftest.py`:

```python
PLAN_TIMEOUT_MS = 30_000


def wait_for_plan(page: Page) -> None:
    """Wait for a run to end on the plan: no overlay, and the plan grid showing."""
    expect(page.locator(tid("run-overlay"))).to_have_count(0, timeout=PLAN_TIMEOUT_MS)
    expect(page.locator(tid("plan-grid"))).to_be_visible(timeout=PLAN_TIMEOUT_MS)
```

Precondition: call it either when the page has no plan grid yet (Make plan) or after the overlay has
been seen (Regenerate). On a plan page straight after clicking Regenerate, before the overlay
arrives, it would return at once. Both Regenerate sites already see the overlay first; keep that.

## Approach <!-- required -->

Add the helper and use it at these places. Line numbers are as on the current branch.

| File | Now | Change |
|---|---|---|
| `tests/browser/test_plan_layout.py:36` | grid visible | `wait_for_plan(page)` |
| `tests/browser/test_plan_layout.py:65` | grid visible | `wait_for_plan(page)` |
| `tests/browser/test_plan_and_save.py:29` | grid visible | `wait_for_plan(page)` |
| `tests/browser/test_restyle.py:29` | grid visible | `wait_for_plan(page)`. Line 61 follows it on a loaded plan and stays. |
| `tests/browser/test_suggestions.py:52`, `:131` | grid visible | `wait_for_plan(page)` |
| `tests/browser/test_suggestions.py:202-204` | second Make plan, then waits for the Find more button (inside the grid) | `wait_for_plan(page)` right after the click; keep the button and `suggestions` assertions |
| `tests/browser/test_run_flows.py:64-67` `_expect_finished_plan` | URL (5 s), grid, overlay gone | `wait_for_plan(page)` first, then the URL assertion |
| `tests/browser/test_run_flows.py:102-103` `_regenerate_held` | overlay gone, grid | `wait_for_plan(page)`; URL assertion stays after it |
| `tests/browser/test_run_overlay.py:51-52` | URL (5 s), then grid | `wait_for_plan(page)` first, then the URL assertion |
| `tests/browser/test_run_overlay.py:139`, `:161` | grid after `job()` | `wait_for_plan(page)` |
| `tests/browser/test_run_overlay.py:174` | overlay gone after regenerate `job()` | `wait_for_plan(page)`; URL assertion stays after it |

`test_run_overlay.py:168` (`plan-grid` count 1 while the run is held) is not a wait for a finished
run; leave it. Import the helper from `tests.browser.conftest`. Drop `expect` or `tid` imports only
if they become unused.

Level tests, in `tests/integration/test_plan_insights.py`:

- Regenerate test: keep the library (Chicken salad and Lentil soup low, Cheese toastie and Ham roll
  800 kcal) and the parametrisation. After `make_plan`, assert `2 of 2 meals low calorie`. For HTMX,
  set `jobs: list[Callable[[], None]] = []` and `app.state.run_launcher = jobs.append` after the
  plan is made (needs the `app` fixture), post with `data={"seed": "7"}`, assert `run-overlay` is in
  the response, call `jobs.pop()()`, then `GET /plans/{pid}`. The full-page case posts the same seed
  and reads the response. Assert `[found["calorie"] for found in chips(response).values()] ==
  ["High calorie"] * 2` and the figure `0 of 2 meals low calorie`. Keep the existing
  chips-and-figure agreement assertions too (criterion 2).
- Why the result holds: ADR-029 ranks fewest empties, then fewest avoided recipes, then points.
  Regenerate avoids the two recipes in the plan, and two others fit, so it must take both.
- New `test_swapping_over_htmx_refreshes_the_level_chip_and_figure`: `_level_library` plus Cheese
  toastie at `800 kcal`; `make_plan(days=2, preferences=[LOWER_CALORIE])`; swap the
  `2026-12-02-dinner` slot to the toastie with `headers=HX` (swap URL as in
  `test_swap_updates_the_chips`, lines 157-159). Assert the response is a partial (no `<html`),
  `slot-2026-12-02-dinner` chips `{"calorie": "High calorie"}`, `slot-2026-12-01-dinner` chips
  `{"calorie": "Low calorie"}`, figure `1 of 2 meals low calorie`.
- Approve test: parametrise `test_approving_a_suggestion_adds_its_chip_and_counts_it` with
  `headers` `[{}, HX]`, ids `full-page` and `htmx`; assertions unchanged.
- New `test_the_preference_line_stays_after_a_swap_and_a_clear_over_htmx`: same library and plan;
  swap over HTMX, assert `page(response).text("plan-preferences") == "Lower calorie"`; then post the
  `clear-2026-12-01-dinner` action from that response with `headers=HX` and assert the same.

Prompt test: in `tests/unit/test_llm_classification_parser.py`,
`test_prompts_carry_the_items_and_ask_for_json_only`, add an assertion that `recipe_prompt`
contains exactly
`{"recipes": [{"id": "...", "meals": ["dinner"], "calorie": "medium", "protein": "high", "cost": "low"}]}`
(split the literal to stay within 100 columns), as the dish prompt test does.

## Slices <!-- required -->

1. Add `PLAN_TIMEOUT_MS` and `wait_for_plan` to `tests/browser/conftest.py`; replace the waits in
   the table.
2. Tighten the regenerate test; add the swap and preference-line tests; parametrise approve.
3. Add the prompt reply-shape assertion.
4. Run `factory/validate all`, then `uv run pytest tests/browser` three times in a row, and record
   each result in the build record.

## Test Plan <!-- required -->

| Criterion | Proof |
|---|---|
| 1, 2 | Browser suite; review of the diff. Search `tests/browser` for `plan-grid`: the only direct assertions left are in the helper, `test_restyle.py:61` and `test_run_overlay.py:168`. |
| 3 | The two cases of the regenerate test. If regenerate changed nothing, the figure would stay `2 of 2`. |
| 4 | The new HTMX swap test. |
| 5 | The `full-page` and `htmx` cases of the approve test. |
| 6 | The new preference-line test. |
| 7 | The extended prompt test. |
| 8 | Three consecutive browser runs and `factory/validate all`. |
| 9 | The diff touches only `tests/` (plus factory work records). |

## Risks

- A browser failure may be an app fault rather than a slow wait. If the helper times out at 30 s,
  or another assertion fails, record it in the build record; do not raise the timeout further.
- Other 5 s waits (run step states, settings cards, the 10 s search release in `test_run_flows.py`)
  could also fail under load. They are out of scope; record any that do in the build record.
- Three clean runs show the flake is less likely, not that it is gone.

## Decisions

Each is also in the decision log.

- One helper, `wait_for_plan`, waits for the overlay to go and the grid to show, 30 s each, and runs
  before any URL or Find more assertion that follows a run. A longer grid wait is no use if a 5 s
  wait in front of it fails first.
- The regenerate test posts seed 7 and expects two `High calorie` chips and `0 of 2`. Avoiding old
  recipes ranks above preference points, so an unchanged plan fails.
- Waits for held-run step states and the 10 s release wait stay as they are. The task scopes the
  longer timeout to the plan appearing after a run.
