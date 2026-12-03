# T056 QA — Auto-import slots and Find more

Task: T056
Run: RUN-2026-12-03-T056-QA-2
Date: 2026-12-03
Base: c9dd3cb43234bc27000b27c1143991eaab4f09dc
Head: 8e00e94

This is a full re-review. The earlier QA round's verdict is not carried over.

## Verdict

**Pass With Minor Issues**

The code is the same as in the previous round. Since 86ac198, the commits 28df6a4 and 8e00e94 change
only task records. Every acceptance criterion is met. QA's own `factory/validate all` passes (3/3,
1664 passed, 46 skipped, 12 deselected). There are no blocking issues.

Ship's earlier `test` failure is still unexplained, and it did not reproduce in QA. Nothing ties it
to this task's code, so it is recorded as a non-blocking Medium risk, not as a pass.

## Acceptance Criteria Review

| # (plan) | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | AT-043 enabled and passes | Met | The diff removes only the skip marker and the now-unused `import pytest`, and no assertion changes. Passes in QA's run. |
| 2 | AT-044 (both tests) enabled and passes | Met | Only the two skip markers and the import are removed. `acceptance.toml` sets AT-043 and AT-044 to `enabled = true`. Passes. |
| 3 | After a placed auto-import, later URLs are placed against stored states, with the imported names under the Mealie id | Met | `_auto_import` (`services/suggestion.py:430-448`) calls `run.reload(self._states(run.plan_id), key, recipe_id, names)` only when `_import_and_apply` returned a recipe id, which happens after `editor.swap` has committed. `reload` sets `resolved[recipe_id]`. Test: `test_second_auto_import_targets_the_slot_leftovers_did_not_take`. |
| 4 | Virtual placements re-applied, except on a leftover | Met | `_Run.reload` (`:123-137`) puts back every `virtual` entry unless the fresh state is `LEFTOVER`. Tests: `test_reload_keeps_virtual_placements_except_over_leftovers` and `test_no_fill_target_on_a_slot_that_became_a_leftover`. |
| 5 | Claimed slots stay claimed, target not recomputed | Met | `reload` only adds to `claimed`. `target` is computed once in `_prepare`, before the run changes any states. The existing count and shortfall tests pass. |
| 6 | Exactly one `find-more` while AI is on, none without a provider | Met | `plan_grid.html` has a single form, behind `ai_enabled`. Route tests cover the page with and without suggestions and after a review. AT-044 covers the no-provider case. |
| 7 | No `suggestions` element without suggestions, and the status line shows once | Met | The section is wrapped in `{% if plan.suggestions %}`. The status line is one copy outside it, and the old `elif` copy is gone. |
| 8 | Nothing to search for: no finder call, no test-scrape, 200, no `discovery-status` | Met | `_prepare` returns None when the target is 0. Test: `test_find_more_with_nothing_to_search_for_does_nothing`, run both as a plain POST and with HX headers. |
| 9 | Cards unchanged, and Find more placed correctly, at least 44px high and with no horizontal scroll on phones | Met (visual check) | `factory/validate screens` reports "not configured in factory.toml". QA read the screenshots its own run saved (`test-results/suggestion-cards-{1280,390}.png`, `find-more-no-suggestions-390.png`) beside `factory/design/screens/web-suggestions.png`. The cards have the same components as the mockup: site, title, the "Would fill" line, shared chips in saffron, the serves and saving line, and Approve and import / Deny. Find more sits below the cards, or below the status line when there are none. The browser test asserts a height of at least 44px and no horizontal scroll at 390px. The mockup's separate page and its header are out of scope (plan decision). The phone screenshots show the sticky plan-actions bar part way down the page. That is how a full-page capture draws the existing sticky bar, and this task did not cause it. |
| 10 | `factory/validate all` passes | Met in QA | lint PASS (234 files), typecheck PASS (229 files), test PASS (1664 passed, 46 skipped, 12 deselected, 119s). See the Issues section for Ship's unexplained failure. |

The task file's criteria are covered by plan criteria 1, 2, 6, 8, 9 and 10.

Design and standards: the code follows the plan and ADR-019 "Discovery state". `domain/`, the
routes, the schema, the CSS and `.github/` are unchanged; the diff stat lists no `.github/` file.
The reload only reads, after the swap has committed, so no write transaction is held across a
network call (`test_no_write_transaction_is_open_during_network_calls` passes). No assertion of an
earlier active acceptance test changed.

## Correctness Pass Findings

1. **`services/suggestion.py:136`: a pending card keeps "Would fill <slot> (empty)" after a later
   auto-import's leftovers take that slot.** This is real, traced by reading the code (not run).
   The stored row is never re-targeted. On approval, `_apply` finds that `placement_fits(FILL,
   LEFTOVER)` is false and shows the "has changed" message. The behaviour predates this task. It
   also matches ADR-019, which changes only the run's working state ("except on a slot that is now
   a leftover"), and the plan's Risks section, which keeps stored targets and puts re-targeting out
   of scope. **Spec question, non-blocking.** Resolution: the decision stands. It is already
   recorded in `factory/decisions.md` as "T056 (RUN-2026-12-03-T056-QA): A pending suggestion keeps
   its stored placement and target…".
2. **`partials/plan_grid.html:111`: Find more shows nothing when the suggestion count is 0 and no
   slot is empty.** Confirmed: `discover` returns `asked=0` and no status. The task requires the
   button on every plan while AI is on, puts "changing what Find more does" out of scope, and plan
   criterion 8 requires no `discovery-status` in this case. **Spec question, non-blocking.**
   Resolution: the decision stands. It is already recorded in `factory/decisions.md` as "T056
   (RUN-2026-12-03-T056-QA): Find more stays visible and shows no message…".

## Issues

No blocking issues.

Non-blocking:

| Sev | Issue | Why it doesn't block |
|---|---|---|
| Medium | Ship's `factory/validate all` failed in `test` with no output kept. The failure did not reproduce in QA's run or in Build's repeated runs, and its cause is unknown. QA read the new browser test for timing hazards and found none: it waits on the plan page, which loads only after the run ends. | Nothing links it to this task's code. A blocking finding needs a failure that this task caused, and QA has no evidence of one. It may recur at Ship. If it does, capture the failing test's name and output before another Build pass. |
| Low | Spec question: a stale "Would fill … (empty)" card after later leftovers (finding 1). | It follows ADR-019 and a recorded decision, it predates this task, and approval reports the change. |
| Low | Spec question: Find more gives no feedback when there is nothing to search for (finding 2). | The task and plan criterion 8 specify this behaviour. |
| Low | No route test shows `suggestion-status` on a plan with no suggestions (the second half of plan criterion 7). | The template has a single copy of the line outside the section, and the test with suggestions asserts that it appears once. |
| Low | `factory/validate screens` is not configured. | The mockup check was done by eye on screenshots from QA's own test run. |

Both spec questions were already resolved in `factory/decisions.md` by the previous QA round, with
the same resolutions. This round reaches the same conclusions, so it adds no duplicate entries.

### Follow-ups

Candidate follow-up task, "Stale suggestion cards, idle Find more and Ship diagnostics":

- Show a pending card whose target no longer fits its placement as an extra, or re-target it.
- Show a short message when Find more has nothing to search for. This needs PRD wording.
- Make Ship keep the pytest output of a failed `factory/validate all`.

## Test Coverage Review

- Criteria 1 and 3: AT-043 and the new second-auto-import service test would fail without the
  reload, because the second import would aim at the leftover slot.
- Criterion 4: the leftover service test and the unit-style `_Run.reload` test cover both branches.
  `test_pending_slots_and_the_imported_slot_stay_taken_after_a_reload` relies on `claimed`. It
  guards against regressions but does not by itself prove the re-apply; the unit-style test does.
- Criterion 5: the existing count and shortfall tests.
- Criteria 2, 6 and 7: AT-044 and the new route tests. The gap in criterion 7 is listed above.
- Criterion 8: the new route test, plain and with HX. It pins behaviour the service already had, so
  it would not fail without this change. That is acceptable, because the criterion asks for
  coverage, not new behaviour.
- Criterion 9: the browser test (height, no horizontal scroll) and QA's visual check.
- Not run: the contract tests (`MEALIE_TEST_URL` is unset). No criterion depends on them, because no
  Mealie client code changed. `factory/validate screens` is not configured, which affects
  criterion 9; that criterion was checked by eye instead.
