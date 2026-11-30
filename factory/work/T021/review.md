# T021 QA Review: Approve and deny browser flow

Run: RUN-2026-12-01-T021-QA. Base commit d739c79. Branch `task/T021-approve-deny-browser-flow`.

## Verdict

Pass With Minor Issues

`factory/validate all` was reproduced in this run and passed: lint (160 files), typecheck (155 source files), test (1034 passed, 17 skipped, 3 deselected; the skips are the contract tests with no `MEALIE_TEST_URL`). The task adds one test file and the build record. It changes no source, template, migration, dependency or `.github/` file (`git diff --stat` shows only `tests/browser/test_suggestions.py` and `factory/work/T021/build.md`; I did not diff `.github/` because the shell guard denies it, and the stat shows no path there). No blocking issue was found. The issues below are non-blocking.

## Acceptance Criteria Review

Task file criteria:

1. **Passes headless under `factory/validate test`, under 30 s.** Met. It is part of the 1034 passed. The build record gives 1.58 s for the file alone. `tests/browser/conftest.py` adds the `browser` marker to everything under `tests/browser`.
2. **No `time.sleep`, no `networkidle`.** Met. I read the whole file (70 lines). Every wait is an `expect(...)`.
3. **Browser assertions use `data-testid` only.** Met, with one small exception. Locators go through `tid()`, apart from the field `#id` selectors and button names the existing browser tests use, which the plan allows. One raw attribute selector, `[data-testid^="suggestion-"][data-status]`, is used to list the suggestion rows. It is still `data-testid`-based. See Issues.
4. **`factory/validate all` passes.** Met, reproduced.

Plan criteria:

- **UI-only setup, provider active.** Met (lines 23 to 37): `setup_and_login`, Mealie form, then `expect(mealie-status)` "Connected", provider key save, "Make active", `expect(active-provider)` "Anthropic".
- **Two pending suggestions.** Met (lines 43 to 45): count 2, then count 2 with `data-status="pending"`.
- **No writes before review.** Met (line 46): `fake_mealie.writes == []`.
- **Approve.** Met (lines 58 to 64): `data-status="approved"`, exactly one recipe in `fake_mealie.recipes` with `org_url` equal to the displayed URL, and the target slot has `data-kind="recipe"` and `data-recipe-id` equal to that recipe's id.
- **Deny.** Met (lines 66 to 70): `data-status="denied"`, Approve and Deny forms both gone, and no recipe with the denied URL.
- **Template fix with integration test.** Not needed. No defect was exposed and no template changed. I confirmed that `suggestion-url`, `data-placement` and `data-placement-kind` already exist in `partials/plan_grid.html:63-66`.
- **Plan decisions** are recorded in `factory/decisions.md` (4 T021 lines in the working-tree diff). Nothing in the build contradicts them.

## Correctness Pass Findings

1. **Line 49: the test assumes the first suggestion has a slot, and setup does not pin it.** Rejected as a defect. Lines 55 and 56 assert `data-placement` is not `none` and `data-placement-kind` is not `none`. A change to ordering or placement therefore fails the test loudly at that line and cannot flake. The plan's Risks section describes the same approach (read `data-placement` from the DOM, assert it is a slot). The form defaults give a fixed outcome, and the test has passed in two full runs. At most Low: a pinned target would be sturdier.
2. **Line 58: the slot's before-state is not recorded, so updated and untouched cannot be told apart.** Rejected. The assertion at line 64 compares `data-recipe-id` to the id of a recipe that was created by this approve (`imported[0].id`, found by its `org_url`, with exactly one match). The slot cannot have held that id before the click, so the assertion fails if the slot was untouched. A before-state would add nothing.
3. **Line 66: after deny, nothing checks for extra Mealie writes or that the approved slot is unchanged.** Confirmed as a gap, Low and non-blocking. The plan's deny criterion asks only for no import of the denied URL, which the test checks (line 70). No acceptance criterion needs the stronger check. See Issues.
4. **Line 61: `fake_mealie.recipes` is read from the test thread right after the UI `expect`, with no polling.** Rejected. The `expect` on `data-status="approved"` can pass only after the server has finished the synchronous approve handler and returned the swapped fragment. The import is therefore complete before the read. It would race only if approval became asynchronous, which is hypothetical and would break the UI contract too. Recorded as a note for that case only.

None of these contradicts an acceptance criterion or a recorded decision, so no entry was added to `factory/decisions.md`.

## Issues

No blocking issues.

Non-blocking:

- **Low.** After deny, the test does not assert that `fake_mealie.writes` is unchanged apart from the approve's writes, or that the approved slot is unchanged (finding 3). It does not block: no criterion asks for it, and the no-import check on the denied URL is the stated requirement.
- **Low.** The suggestion rows are found with a raw selector (`[data-testid^="suggestion-"][data-status]`) instead of `tid()`, and the first two rows are taken as `items.nth(0)` and `items.nth(1)`. The plan said all locators go through `tid()`. The selector is still `data-testid`-based, and a prefix match is needed because the ids are not known in advance, so this does not break the criterion.
- **Low.** The test reads `data-placement` right after the count `expect`s but before any approve, and `target` is only captured for the first suggestion. If the second suggestion were `none`, the deny path would not care. No effect today.

### Follow-ups

Candidate follow-up task (one, optional): "Harden the suggestions browser test". After the deny, assert that `fake_mealie.writes` has no entry for the denied URL and that the approved slot still holds the imported recipe; wrap the prefix selector in a small helper next to `tid()`.

## Test Coverage Review

- Every plan criterion (setup, provider, two pending, no writes before review, approve with slot and `org_url`, deny with buttons gone and no import) has an assertion that would fail if the behaviour were missing: the status attributes come from the server's re-rendered `#plan-grid`, and the slot id comparison needs a real import.
- The F06, F07 and F09 acceptance tests, plus the T018 and T019 route and service tests, already cover the same behaviour over HTTP. This test adds the browser-level check of the HTMX swap that refreshes the slots and the queue together.
- Runtime is far below the 30 s limit.
- Contract tests are skipped without `MEALIE_TEST_URL`. T021 adds no `MealieClient` method, so no new contract test is needed.
- No earlier acceptance test file was touched, so there is no contract regression to check.
