# T027 QA Review

Run: RUN-2026-12-01-T027-QA. Base commit: 6b7ad2801a9f4dbdc37f961b2586fbcfe68e1de7.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint PASS, typecheck PASS, test PASS (1091 passed, 21 skipped, 3 deselected). There are no blocking issues. Three non-blocking issues and one spec question are recorded below.

## Acceptance Criteria Review

- AT-015, AT-016 and AT-017: the skip markers are removed and nothing else in the assertions changed. The diff only removes the now-unused `pytest` import. The tests pass and are enabled in `acceptance.toml`. Met.
- Summary: `plan_grid.html` renders `summary-to-buy`, `summary-shared` and `summary-leftovers` as bare numbers inside spans, with the labels outside. The A + D library gives 5, 3, 0. Staples are removed by `staple_set`, and leftover slots only raise `leftovers`. `get()` is the single render path, and the reload test passes. Met.
- `summary-review` is an `<a href="#suggestions">` inside `{% if plan.suggestions %}`, and the section has `id="suggestions"` with its test id kept. Met.
- Chips: they are built from recipe slots only, from non-staple keys with a count of at least 2. The text is `key ×N` on one line. Leftover and empty slots get none. Met.
- Servings line: `<small class="slot-servings">` renders `serves S · cooking for P`, or `cooking for P` when servings are falsy, on recipe slots only. `slot-note` is untouched, and the leftover branch is untouched. Met.
- Refresh on clear, regenerate and swap: `tests/integration/test_plan_insights.py` covers these, with and without HTMX. Met.
- `domain/insights.py` imports only domain modules. A unit test checks this through `ast`. Met.
- `to_buy` equals the planner's `distinct`: the agreement test is in `tests/unit/test_insights.py`. Met.
- AT-001 to AT-013 pass unchanged, and `factory/validate all` passes. Met. The only edit to earlier tests is the `_name` helper in `tests/integration/test_plan_routes.py`. It is an integration test, not an acceptance test. It strips the servings line from slot text, so it does not weaken any assertion. AT-004 and AT-006 are unchanged.
- No workflow files changed. No mockup screenshot comparison was done: the task changes markup only, and styling belongs to T028. Labels were checked against the mockup text in the build record.

## Correctness Pass Findings

1. `plan_grid.html:29`, servings line shown beside an existing `slot-note`. Rejected as a defect. AT-016 (`test_f16_existing_slot_note_is_kept_beside_the_new_line`) and PRD feature 4 require both to appear. The wording duplication is the specified behaviour.
2. `plan_grid.html:30`, chip test id uses the raw key (`shared-soy sauce`). This is a spec question, not a defect. See Issues item 1. The implementation matches ADR-010 line 40 and what AT-016 asserts (`shared-soy sauce`, `shared-olive oil`). It conflicts with the Intake Review approval of a kebab-case slug. Autoescape is on, so there is no injection risk.
3. `insights.py:25`, `count_for` and `shared` rebuild collections on each call. Confirmed as a nit and non-blocking. `count_for` is unused in `src`, and the template reads `shared | length` once. See Issues item 2.
4. `planning.py:244`, a planned recipe missing from the library cache contributes 0 to "to buy". Confirmed as an edge case, and non-blocking. See Issues item 3. Planning draws from the same cache, so this only happens when a recipe has since left the cache. The plan documents that a missing id contributes no keys, and a unit test covers it.

## Issues

1. Spec question, non-blocking. The Intake Review (2026-12-01) approved "chip test ids use a kebab-case slug (shared-soy-sauce)". ADR-010, the T027 task text ("shared-<normalised key>") and AT-016 all use the unchanged key with spaces. The code follows the ADR and the tests. A slug rule would need an ADR-010 amendment and a change to AT-016. Neither is for QA to make, so it is left for the human to settle. It is never a reason to send the task back to Build. Proposed `decisions.md` entry (not appended, because QA has no append tool for that 469-line file): "T027 (RUN-2026-12-01-T027-QA): chip test ids keep the raw normalised key (`shared-soy sauce`) per ADR-010 and AT-016; the Intake Review's kebab-case slug is unresolved, and the human decides whether to amend ADR-010 and AT-016 together."
2. Low, non-blocking. `PlanInsights.count_for` builds a dict per call, and `shared` builds a frozenset per access. The sizes are tiny and the cost is negligible. `count_for` is currently dead code outside tests.
3. Low, non-blocking. A planned recipe absent from the library cache silently understates "to buy" and the shared figures. The edge case is outside normal use.
4. Low, non-blocking. The slot text no longer equals the recipe name, so tests had to strip the servings line with a regex helper. This is already noted in the build record. A dedicated name element and test id would be cleaner.

## Test Coverage Review

- Each criterion has a test that would fail without the change: 13 acceptance tests across AT-015 to AT-017, plus unit tests for `plan_insights`, `suggestion_saving`, `format_saving`, import purity and planner agreement, plus integration tests for clear, regenerate and swap.
- AT-018 stays pending for T030. `suggestion_saving` and `format_saving` are unit-tested only, as planned.
- Not run: the contract tests, which need `MEALIE_TEST_URL`. No T027 criterion depends on them.

## Follow-ups

Candidate follow-up task, which can be folded into T028 or T030: remove the unused `count_for` (or cache the dict), add a dedicated recipe-name element with a test id so tests do not parse slot text, and decide the chip test-id format (spaces or slug) by amending ADR-010 and AT-016 together if the human wants the slug.
