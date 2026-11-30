# T017 Build: Web discovery in plan generation

Run: RUN-2026-11-30-T017-BUILD. Base: 98bb5bb. Commit: "T017: Web discovery in plan generation".

## Summary

Implemented the plan's five slices in order.

- `domain/suggestions.place` gained a keyword-only `locked` parameter. Locked slots are never a target but still count in the distinct-ingredient union.
- `services/planning.py` gained `SuggestionView` and `PlanView.suggestions`. `PlanService.regenerate` now deletes the plan's old suggestions before replacing slots. The constructor is unchanged.
- New `services/suggestion.py` holds `DiscoveryResult` and `SuggestionService.discover(plan_id)`. The pipeline drops a URL in this order:
  1. not http(s);
  2. deny-listed domain, before any Mealie call;
  3. in `denied_urls`, or already used on this plan;
  4. equal to a cached `org_url`;
  5. `test_scrape` API error, or no title or ingredients;
  6. no shared non-staple key and the placement is not `fill`.

  Placement uses `place(..., locked=claimed)`. After a fill or swap the working slot state gets a synthetic `web:<n>` recipe. The finder is called at most once with `count == suggestion_count + empty_slots`, and not when that sum is 0. A `LlmError` returns the exception's `user_message` as `status` and stores nothing. A Mealie error other than `MealieApiError` stops the run, keeps the stored rows and returns its message. Only URLs are kept from the reply, and nothing is written to Mealie.
- Web:
  - `deps.py` gained `get_suggestion_service` (None when Mealie is not connected) and `set_ai_enabled`, attached to the pages router.
  - `create_plan` and `regenerate_plan` call `discover`. The `create_plan` failure message goes through a session flash (`discovery_status`) that `GET /plans/{id}` pops. Regenerate passes the message straight to the HTMX render.
  - `plan_grid.html` renders `ai-disabled-notice`, `discovery-status` and the `suggestions` section with `suggestion-<id>` items (`data-status`, `data-placement`, `data-placement-kind`, title, site, ingredients, link, "extra option" label for `none`). There are no approve or deny buttons.
  - Added `AI_DISABLED_NOTICE` to `messages.py` and a small CSS rule.
- AT-009 and AT-010 are on: skip markers removed (and the then-unused `import pytest` lines), `acceptance.toml` flipped to `enabled = true`. No assertion changed.

Deviations and notes:

- **Plan headings.** The plan's headings differ from the build template, which is not an issue because only the build record is checked.
- **Design standard not updated.** `factory/standards/design-standard.md` needs a doc pass. The factory guard blocks edits to `factory/standards/` from this agent, so I could not do it. The `data-testid` list should say `data-placement` is `<YYYY-MM-DD>-<meal>` of the target slot or `none`, and add `data-placement-kind="fill|swap|none"`, `discovery-status` and `suggestions`. This follows the acceptance helper contract (`tests/acceptance/helpers.py`).
- **Swap without overlap is dropped.** A swap or none placement with no shared non-staple key is dropped, as the plan's step 5 says. Only a `fill` survives with no overlap.
- **SQLite id reuse.** SQLite reuses rowids after `delete_for_plan`, so a regenerated plan's first suggestion can have the same id as before. Tests count rows instead of comparing ids.
- **No dependency or CI changes.** No migration, dependency or workflow change was made.

## Files Changed

- `src/mealie_manager/domain/suggestions.py`: `locked` parameter.
- `src/mealie_manager/services/suggestion.py` (new): discovery pipeline.
- `src/mealie_manager/services/planning.py`: `SuggestionView`, `PlanView.suggestions`, regenerate clears suggestions.
- `src/mealie_manager/web/deps.py`: `get_suggestion_service`, `SuggestionServiceDep`, `set_ai_enabled`.
- `src/mealie_manager/web/routes/pages.py`: discovery wiring, flash, template context.
- `src/mealie_manager/web/templates/partials/plan_grid.html`: notice, status, suggestions section.
- `src/mealie_manager/web/static/app.css`: suggestion list layout.
- `src/mealie_manager/messages.py`: `AI_DISABLED_NOTICE`.
- `tests/unit/test_suggestions.py`: three `locked` tests.
- `tests/integration/test_suggestion_service.py` (new, 24 tests): every drop reason, placement, claim behaviour, finder calls, outages, allow-list with no writes, URL-only storage.
- `tests/integration/test_plan_discovery_routes.py` (new, 8 tests): notice, row contract, provider failure flash, regenerate, unauthenticated redirect, Mealie not connected.
- `tests/acceptance/test_f02_llm_providers.py` and `tests/acceptance/test_f06_web_suggestions.py`: skip markers removed.
- `factory/backlog/acceptance.toml`: AT-009 and AT-010 `enabled = true`.

## Validation Evidence

- `uv run pytest tests/acceptance/test_f06_web_suggestions.py tests/acceptance/test_f02_llm_providers.py tests/unit/test_suggestions.py -q`: 37 passed.
- `uv run pytest tests/integration/test_suggestion_service.py -q`: 24 passed.
- `uv run pytest tests/integration/test_plan_discovery_routes.py -q`: 8 passed, after fixing two test mistakes of my own.
- `uv run ruff format .`: 2 files reformatted.
- `factory/validate all`: PASS (3/3).
  - lint: PASS.
  - typecheck: PASS, 151 source files.
  - test: PASS, 970 passed, 29 skipped, 3 deselected. The skips are contract tests without `MEALIE_TEST_URL`.
- Validate-fix rounds used: 0 of 3.

## Acceptance Tests Enabled

- AT-009 (`tests/acceptance/test_f02_llm_providers.py`, 6 tests): enabled in `factory/backlog/acceptance.toml`, passing.
- AT-010 (`tests/acceptance/test_f06_web_suggestions.py`, 6 tests): enabled in `factory/backlog/acceptance.toml`, passing.
