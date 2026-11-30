# T019 Plan: Allow-listed auto-import

Run: RUN-2026-12-01-T019-PLAN. Task: `factory/backlog/tasks/T019-allow-listed-auto-import.md` (Epic E6, Milestone M2, depends on T018). Base commit 0cb76db.

## Goal

During plan discovery, a suggested URL whose host matches an allow-list entry is imported into Mealie at once (`create_from_url`), stored with status `auto_imported`, and applied to its target slot exactly as an approval does (PRD feature 8, ADR-007 step 8). Unlisted hosts still go to the review queue and deny still wins before any fetch (both already in place). An import failure drops that URL with a logged reason and never fails the plan. The plan page shows `auto_imported` entries with a visible label. This also delivers the F09 example that needs allow-list import.

## Acceptance Criteria

- [ ] With `bbcgoodfood.com` allowed, a plan generation whose finder returns `https://www.bbcgoodfood.com/recipes/chicken-rice` leaves a recipe with that `org_url` in `fake_mealie.recipes` before any save, and the plan page has no suggestion with `data-status="pending"` for it.
- [ ] That suggestion is rendered with `data-status="auto_imported"` and a visible "Auto-imported" label (`data-testid="suggestion-state"`); it has no Approve or Deny forms.
- [ ] The auto-imported recipe is placed in its target slot when `placement_fits` and the no-repeat rule allow it (same code as approve). When placement is refused (slot changed, variety refusal, no target, placement `none`) the recipe stays imported, the status stays `auto_imported`, the slot is untouched, and `suggestion-status` carries the same text approve would show.
- [ ] If `create_from_url` or the follow-up `get_recipe` raises `MealieError` for an allow-listed URL, no suggestion row remains for it, a warning is logged (URL and reason, no secrets), the slot is untouched, later URLs in the same reply are still processed, and plan generation returns normally.
- [ ] Unlisted domains are stored `pending` and not imported. A denied domain is never fetched or imported, even if a subdomain/parent rule is allow elsewhere (one row per domain, so deny and allow cannot coexist).
- [ ] Approve and auto-import share one import-and-apply code path, covered by one set of unit/integration tests on that path.
- [ ] AT-012: all five tests in `tests/acceptance/test_f08_site_lists.py` pass with only their skip markers deleted. `test_f09_imported_recipe_has_its_fetched_source_url` passes with only its marker deleted.
- [ ] README documents that allow-listed recipes are imported before the plan is saved and are not rolled back.
- [ ] `factory/validate all` passes.

PRD acceptance tests turned on: AT-012 (five tests) and the remaining AT-013 test, as flagged by T018.

## Design

### UI

Only `partials/plan_grid.html` changes. The non-pending branch of each suggestion `<li>` currently prints "Approved" or "Denied"; make it a three-way label: `approved` gives "Approved", `denied` gives "Denied", `auto_imported` gives "Auto-imported (site is on your allow list)". Keep `data-testid="suggestion-state"`. The `<li>` keeps `data-status`, so `auto_imported` appears there. No new test ids. The outcome message of an auto-import that could not be placed shows in the existing `suggestion-status` paragraph via the discovery status flow (see Approach).

### HTTP routes

None added or changed.

### Data model

None. `suggestions.status` already admits `auto_imported` (ADR-004, `SuggestionStatus.AUTO_IMPORTED`). No migration.

### Service API (`services/suggestion.py`)

- New private `_import_and_apply(row, status) -> ReviewResult`: `create_from_url(row.url)`, `get_recipe`, `library.add(detail)`, `set_status(row.id, status, mealie_recipe_id=detail.id)`, then `_apply(row, detail.id)`. On `MealieError` it returns an outcome `FAILED` with the existing `SUGGESTION_IMPORT_FAILED` text and writes nothing to the row.
- `approve` becomes: guards, then `_import_and_apply(row, "approved")`, commit. Behaviour unchanged.
- `_apply` is split so the caller can tell whether the recipe was actually placed: it returns a small frozen dataclass `_Applied(placed: bool, message: str)`; `approve` uses `.message`.
- Discovery: in `_consider`, after placement is computed and the row stored `pending`, if `self._sites.rule_for(host) is SiteRuleKind.ALLOW` call `_import_and_apply(row, "auto_imported")`. On FAILED: delete the row (new `SuggestionRepository.delete(id)`), log a warning, do not call `run.extend`, do not increment `run.stored`. On success: count it in `run.stored`; call `run.extend` only when the recipe was placed.
- `DiscoveryResult` stays unchanged. Messages for unplaced auto-imports are collected on the run and joined into `DiscoveryResult.status` only when the existing status is None, so nothing new for callers.

## Approach

1. Extract the import-and-apply path from `approve` (pure refactor; T018 tests must stay green).
2. Add `SuggestionRepository.delete`.
3. Wire allow-list handling into `_consider`. A failed Mealie auth/outage error during auto-import is treated like any `MealieError` here: drop and continue (the later `test_scrape` of the next URL will surface a real outage and stop the run as it does today).
4. Update the template label, README, and enable the tests.

Files: `src/mealie_manager/services/suggestion.py`, `src/mealie_manager/db/repositories.py`, `src/mealie_manager/web/templates/partials/plan_grid.html`, `README.md`, `tests/acceptance/test_f08_site_lists.py`, `tests/acceptance/test_f09_never_invent_web.py`, `factory/backlog/acceptance.toml` (AT-012 `enabled = true`), `tests/integration/test_suggestion_service.py`, `tests/integration/test_suggestion_routes.py`.

Layering holds: web calls the service; only the repository builds queries; Mealie reached only through `MealieClient`. Mealie writes remain in `suggestion_service` as the design standard requires.

## Slices

1. Refactor `approve` onto `_import_and_apply` and `_Applied`; run existing suggestion tests.
2. `SuggestionRepository.delete` plus a repository test.
3. Auto-import in `_consider` with failure drop and logging.
4. Template label and a route test for it.
5. Delete the skip markers (five in F08, one in F09), set AT-012 `enabled = true`.
6. Integration tests, README note, `factory/validate all`.

## Test Plan

- Acceptance (AT-012, F09 test one): cover criteria 1, 5 and 7 with unchanged assertions.
- Integration `tests/integration/test_suggestion_service.py` (FakeMealie, FakeUrlFinder, FixedClock):
  - allow plus subdomain: entry `bbcgoodfood.com`, URL on `www.bbcgoodfood.com`, imported, status `auto_imported`, `mealie_recipe_id` set, slot placed.
  - allow plus variety refusal: recipe imported and in `fake_mealie.recipes`, status `auto_imported`, slot untouched, no claim on the slot.
  - import failure: FakeMealie raising on `create_from_url` for one URL; no row, warning logged (`caplog`), a second URL in the same reply is still stored, discover returns without raising.
  - unlisted URL stays `pending` with no `create_from_url` request in `fake_mealie.writes`.
  - deny and allow for the same domain: posting both rules leaves one row (service level), and the URL is not fetched.
  - shared path: one parametrised set of tests for `_import_and_apply` through both `approve` and discovery (same result text for placed, repeat, slot-changed, failed).
- Integration route test: plan page for an auto-imported suggestion shows `data-status="auto_imported"`, the "Auto-imported" label and no approve/deny forms.
- Repository test for `delete`.
- Existing T018 approve/deny tests are the regression guard for the refactor.

## Risks

- Refactoring `approve` could change T018 behaviour; mitigated by slice 1 landing with the existing tests unchanged.
- The auto-import happens inside discovery before the plan is saved and is not rolled back (ADR-007); a re-run or abandoned plan leaves imported recipes. Documented in README.
- `PlanEditService.swap` inside discovery works on the same session before the final commit; the import status must be flushed before apply so a swap failure cannot lose the import record. Commit order follows approve's (status first).
- Run state (`states`, `recipe_keys`) uses a fake id for the extended slot, which is fine for later variety checks within the run but is not the real recipe id.

## Decisions

- D1: Auto-import stores the row `pending` first, then imports, so the same `_apply` code and row fields are used. A failed import deletes the row (the task says drop, not queue).
- D2: Any `MealieError` during an allow-listed import drops only that URL; a genuine outage still stops the run at the next `test_scrape`.
- D3: The remaining F09 test (`test_f09_imported_recipe_has_its_fetched_source_url`) is enabled here, as T018 deferred it to this task, and AT-012 is set `enabled = true` in `acceptance.toml`.
- D4: An auto-imported recipe that cannot be placed keeps `auto_imported` status and its message surfaces through the discovery status text, rather than adding a new status value.
- D5: Label wording "Auto-imported (site is on your allow list)" is new text, since the PRD gives none; no `data-testid` is renamed.
- D6: No new dependency, migration or route.
