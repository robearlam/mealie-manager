# T017 QA Review: Web discovery in plan generation

Run: RUN-2026-11-30-T017-QA. Base: 98bb5bb.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test pass (970 passed, 29 skipped, 3 deselected). The 29 skips are contract tests without `MEALIE_TEST_URL`. Those depend on a real Mealie, and no T017 criterion depends on them. No blocking issue found.

## Acceptance Criteria Review

- All 12 AT-009 and AT-010 tests pass with no assertion changed: met. The acceptance diff only deletes `@pytest.mark.skip` lines and the then-unused `import pytest`. `acceptance.toml` is flipped to `enabled = true`.
- A denied domain is dropped before any fetch: met. `_acceptable` checks `rule_for(host) is DENY` before `_scrape`. Test `test_f06_denied_domain_is_dropped_before_fetching` and the service tests cover it.
- No writes to Mealie, including allow-listed domains: met. `SuggestionService` calls only `test_scrape`. The service tests assert `fake_mealie.writes == []`.
- No provider active: met. `discover` returns early on `finder is None` and the finder is not called. `ai-disabled-notice` renders from `AI_DISABLED_NOTICE`, and `test_f02_no_provider_disables_discovery_but_not_planning` passes.
- Provider failure (`LlmError`): met. `discover` returns `exc.user_message` as `status`, stores nothing and leaves the plan committed. `create_plan` flashes it, `GET /plans/{id}` pops it into `discovery-status`, and the route tests cover the flash.
- Finder called at most once, with `count == suggestion_count + empty_slots`, and not when the sum is 0: met (`discover` lines 95-100).
- Drop order and one test per drop: met. `_acceptable` and `_consider` follow the order: not http(s), deny domain, denied or already-used URL, library `org_url`, scrape error or no title or keys, then no shared key unless `fill`. `test_suggestion_service.py` has 24 tests.
- `suggestion-<id>` markup: met. The template renders `data-status`, `data-placement` (`<date>-<meal>` or `none`), `data-placement-kind`, `suggestion-title`, `suggestion-site` and `suggestion-ingredients`. It has no approve or deny button, and values are autoescaped.
- Layering and validation: met. `services/` does not import `web/`, and `factory/validate all` passes.

Plan design against code: the `locked` parameter, the synthetic `web:<n>` recipes, the regenerate-clears-suggestions step and the session flash all match the plan. No migration, dependency or `.github/` change was made, so the CI check is not applicable.

## Correctness Pass Findings

1. `pages.py:162`, discovery errors other than a returned status give 500 after the plan is committed. **Partly rejected, partly confirmed as Low.**
   - `LibraryService.cached()` reads the local DB cache only, so it makes no Mealie call and cannot raise `MealieError`.
   - `_process` catches every `MealieError` from `test_scrape`, and `_ask` catches `LlmError`.
   - What remains is an unexpected DB or non-`LlmError` provider exception, which would also break the rest of the app.
   - Logged as Low, non-blocking: wrapping `_discover` defensively is cheap hardening, and the plan stays valid.
2. `suggestion.py:190`, `_scrape` swallows every `MealieApiError`. **Confirmed as a design trade-off, Medium, non-blocking, and also a spec question.**
   - It follows the recorded plan decision: "`MealieApiError` from `test_scrape` drops the URL; any other `MealieError` stops discovery."
   - `_check_status` maps every non-2xx other than 401, 403 and 3xx to `MealieApiError`, so a 5xx from Mealie is treated as a bad URL.
   - Transport failures and timeouts map to `MealieUnreachableError`, which does stop the run, so the "N x 30 s on timeouts" claim is wrong.
   - The docstring "outage stops the run" is slightly misleading for 5xx. The inline cost is a plan-recorded risk with no cap in the spec.
   - Resolution is appended to `factory/decisions.md`. Follow-up: only drop 400, 404 and 422, and stop on 5xx.
3. `suggestion.py:148`, `cooks=()` means the no-repeat window never applies to swap targets. **Rejected.**
   - The plan sets `cooks=()` explicitly (step 5).
   - A web recipe is new and has no cook history, so the in-plan and history window concerns the library recipe being replaced, not the suggestion.
   - The planner already applied it when the plan was built.
4. `suggestion.py:142`, `plan_keys` is not updated by `extend`. **Confirmed, Low, non-blocking.**
   - The plan defines `plan_keys` as the union at plan creation.
   - Overlap against earlier accepted suggestions is not required by ADR-007 step 6 or the PRD, and AT-010 test 1 passes.
5. `pages.py:54`, the router dependency `set_ai_enabled` runs on every plan route. **Rejected as a defect.**
   - `active_name()` is two local DB reads and makes no provider call, so it cannot fail because of a provider.
   - The plan prescribes this dependency. It is a small per-request cost.
6. `pages.py:330`, regenerate where `discover` raises after the slots are replaced. **Same as finding 1.**
   - `_process` and `_ask` handle the expected failures, so only unexpected exceptions remain.
   - Low, non-blocking, same follow-up.
7. `plan_grid.html:62`, "Recipes from the web" and "extra option" are hard-coded. **Confirmed, Low, non-blocking.**
   - The PRD gives no wording for either. AGENTS.md says tests assert PRD wording from `messages.py`, and nothing asserts these two.

## Issues

All non-blocking.

- Medium: `_scrape` drops 5xx (finding 2), so a Mealie outage ends as "no suggestions" with no status. Not blocking because it follows the recorded plan decision, and `MealieUnreachableError` and auth errors already stop the run.
- Low: no catch-all around discovery in `create_plan` and `regenerate_plan` (findings 1 and 6). Not blocking because the expected failures are handled and the plan is committed first.
- Low: `plan_keys` is not extended by accepted suggestions (finding 4). Not blocking because the spec does not require it.
- Low: two display strings are not in `messages.py` (finding 7). Not blocking because nothing asserts them.
- Low: `factory/standards/design-standard.md` is not updated. It needs `data-placement` as `<YYYY-MM-DD>-<meal>` or `none`, `data-placement-kind="fill|swap|none"`, `discovery-status` and `suggestions`. The guard blocked Build. Not blocking because it is documentation and the acceptance helper contract is the working source.
- Spec question: `cooks=()` and the 5xx handling are plan decisions, not defects (see `factory/decisions.md`).

## Test Coverage Review

- Every criterion has a test that fails without the change: the 12 acceptance tests, 24 service tests (each drop reason, placement and claiming, finder call count and arguments, LLM and Mealie outages, allow-list with no writes, URL-only storage), 8 route tests (notice, row contract, provider-failure flash, regenerate, unauthenticated redirect, Mealie not connected) and 3 `locked` unit tests.
- Earlier acceptance tests: none was touched except removing skips from the two pending files, and no active assertion changed.
- Gaps (Low): there is no test for a 5xx from `test_scrape`, and none for an unexpected exception in discovery. Both belong with the follow-up.

## Follow-ups

Candidate follow-up task: harden discovery.
- Drop a URL only on 400, 404 and 422 from `test_scrape`, and stop on 5xx with a status.
- Wrap `_discover` so unexpected errors become a `discovery-status`.
- Move "Recipes from the web" and "extra option" into `messages.py`.
- Update `factory/standards/design-standard.md` (`data-placement`, `data-placement-kind`, `discovery-status`, `suggestions`).
- Optionally let `extend` update `plan_keys`.
