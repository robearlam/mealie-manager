# T017 Plan: Web discovery in plan generation

Run: RUN-2026-11-30-T017-PLAN. Task: `factory/backlog/tasks/T017-discovery-in-plan-generation.md` (Epic E6, Milestone M2, depends on T013, T014, T015, T016).

## Goal

When an AI provider is active, plan generation also asks it for recipe URLs. Mealie checks each URL with `test_scrape`. The survivors are stored as `pending` suggestions and listed on the plan page, and nothing is written to Mealie. With no provider, or a failing one, the library plan is unchanged. The plan page shows "Link an AI provider to find recipes on the web" when no provider is active. This turns on AT-009 and AT-010.

## Acceptance Criteria

PRD acceptance tests turned on: AT-009 (`tests/acceptance/test_f02_llm_providers.py`, six tests) and AT-010 (`tests/acceptance/test_f06_web_suggestions.py`, six tests). The only edit to them is deleting the `@pytest.mark.skip` lines. The assertions stay as they are.

- [ ] All 12 tests of AT-009 and AT-010 pass with no assertion changed.
- [ ] A URL on a denied domain is dropped before any fetch: `requests_mentioning(fake_mealie, <domain>) == []`, and no `test-scrape-url` request carries that URL.
- [ ] `fake_mealie.writes` is empty after `POST /plans` for a plan that has suggestions, including when a domain is allow-listed (allow-list import is T019).
- [ ] No provider active: `POST /plans` answers with the library plan, `ai-disabled-notice` reads "Link an AI provider to find recipes on the web", and `fake_finder.calls == []`.
- [ ] A provider that raises `LlmUnavailableError` or `LlmAuthError` leaves the library plan as generated. The plan page renders with a `discovery-status` message naming the provider ("Anthropic is unavailable" or "Anthropic rejected the API key"), and no suggestion rows are stored.
- [ ] The finder is called at most once per plan generation, with `count == suggestion_count + empty_slots`. It is not called when that sum is 0, and not when `suggestion_count == 0` and there are no empty slots.
- [ ] Per-URL drops happen in the task's order and each has an integration test: not http(s), deny domain, in `denied_urls`, duplicate on this plan, equals a cached `org_url`, scrape error or no title/ingredients, no shared non-staple key and no empty slot.
- [ ] Each stored suggestion shows `suggestion-<id>` with `data-status="pending"` and `data-placement`, plus `suggestion-title`, `suggestion-site` (the URL host, `www.` kept) and `suggestion-ingredients`. No approve or deny button is rendered.
- [ ] `services/` imports nothing from `web/`, and `factory/validate all` passes.

## Design

### UI

`partials/plan_grid.html` gains, inside `<section id="plan-grid">` after the grid, so that every HTMX re-render keeps it in step:

- `ai-disabled-notice` (`<p role="status">`): shown when no provider is active, with the exact text "Link an AI provider to find recipes on the web".
- `discovery-status` (`<p role="status">`): shown only when discovery failed, with the exception's `user_message`.
- A `<section data-testid="suggestions">` with an `<ul>` of `<li data-testid="suggestion-<id>" data-status="pending" data-placement="<value>" data-placement-kind="fill|swap|none">`. The testid and placement contract is in `tests/acceptance/helpers.py`. `data-placement` is `<YYYY-MM-DD>-<meal>` of the target slot for `fill` and `swap`, and the literal `none` for `none`. A `none` suggestion has `target_slot_id` null and is labelled "extra option".
- Inside each item: `suggestion-title` (the Mealie page title), `suggestion-site` (host), `suggestion-ingredients` (comma-joined keys), and a link to the URL (`rel="noopener noreferrer"`).
- With zero suggestions the `<ul>` is omitted. Nothing mentions dropped URLs: test 2 asserts `example.com/about` is absent from the page.

All values are autoescaped, with no `|safe`. The `suggestion-*` testids are already in the design standard vocabulary, and `discovery-status` is new (add, don't rename).

### HTTP routes

No new routes. `POST /plans` still answers 303 to `/plans/{id}`, or 422 or a form re-render on validation or Mealie errors. After `service.create`, the handler calls `SuggestionService.discover(plan_id)`. A failure message is stored as `request.session["discovery_status"] = {"plan_id": id, "message": text}` and popped by the next `GET /plans/{id}` for that plan. `POST /plans/{id}/regenerate` also runs discovery. It clears the plan's old suggestions first and passes the message straight to the HTMX re-render, because slot rows are recreated and old targets would dangle. The same templates serve both.

### Data model

None. `suggestions` (migration 0004) already holds everything. `ingredients` stores the sorted non-empty ingredient keys of the scraped page. `domain` stores the URL host, lower-case, `www.` kept. `placement` is `fill|swap|none`. `target_slot_id` points at the slot row, or is null for `none`. `status` is `pending`.

### Domain API

`domain/suggestions.place` gets one backward-compatible keyword-only parameter, `locked: Collection[SlotKey] = ()`. Locked slots are never chosen as a fill or swap target, but they still count toward the distinct-ingredient union. Without it, a second suggestion would claim the slot the first one took.

## Approach

New module `src/mealie_manager/services/suggestion.py`, plus small edits elsewhere. Imports point down only.

```python
@dataclass(frozen=True, slots=True)
class DiscoveryResult:
    asked: int            # count passed to the finder (0 = not called)
    stored: int
    status: str | None    # user-facing failure text, else None

class SuggestionService:
    def __init__(self, session: Session, client: MealieClient, providers: ProviderService,
                 library: LibraryService, sites: SiteRulesService) -> None: ...
    def discover(self, plan_id: int) -> DiscoveryResult: ...
```

`discover(plan_id)` does the following:

1. Load the plan, its slots, the settings (`suggestion_count`, `staples`, `no_repeat_days`) and the cached library. Return `DiscoveryResult(0, 0, None)` when the plan is missing or `providers.active_finder()` is `None`.
2. Build `SlotState`s from the slot rows (`SlotKind`, recipe id, `(date, meal)` key). `recipe_keys` maps each cached recipe id to its keys. `plan_keys` is the union of the non-staple keys of the RECIPE slots, via `staple_set`.
3. `empty = count of EMPTY slots`. `asked = suggestion_count + empty`. If `asked == 0`, return `DiscoveryResult(0, 0, None)` without calling the finder.
4. `exclude = sorted deny-rule domains` from `SiteRulesService.list()`. Call `finder.find_recipe_urls(sorted(plan_keys), asked, exclude)` once. On `LlmAuthError` or `LlmUnavailableError`, return `DiscoveryResult(asked, 0, exc.user_message)`. The plan was already committed, so nothing is rolled back. Nothing from the reply is kept except URLs.
5. Run the pipeline per URL, dropping at the first failure, using small private helpers of 40 lines or fewer:
   - `normalise_url`, `None` drops.
   - `sites.rule_for(url_host(url)) is DENY` drops, before any Mealie call. ALLOW is treated like no rule (T019).
   - The URL is in `DeniedUrlRepository.is_denied`, or already used on this plan (stored rows, plus URLs accepted earlier in this run).
   - The URL equals a normalised `org_url` of a cached recipe. It is that library recipe, not a suggestion, so it is dropped here. The planner already applied the variety rule to it.
   - `client.test_scrape(url)`. A `MealieApiError` drops that URL. Any other `MealieError` (auth or unreachable) stops the run: keep what is stored and return its `user_message` as `status`.
   - `keys = ingredient_keys(preview.ingredients)`. `place(keys, states, recipe_keys, staples, cooks=(), no_repeat_days, locked=claimed)`. If `keys - staples` shares nothing with `plan_keys` and the choice is not `FILL`, drop.
   - `SuggestionRepository.add(...)` with `status="pending"`, the placement kind, and `target_slot_id` mapped from the `SlotKey` to the slot row id. For `fill` and `swap`, add the target to `claimed`, replace that slot's state with a RECIPE state under a synthetic id `web:<n>`, and register its keys in `recipe_keys`. Later suggestions then see the plan as it would be.
6. Commit once at the end, and also before returning on a Mealie stop.

Other edits:

- `services/planning.py`: `PlanView` gains `suggestions: tuple[SuggestionView, ...] = ()`, where `SuggestionView(id, url, title, site, ingredients, status, placement, target_key: tuple[date, str] | None)` is a frozen dataclass. `PlanService.get` fills it from `SuggestionRepository.for_plan` and the slot rows. `PlanService.regenerate` calls `SuggestionRepository.delete_for_plan` before replacing slots. The constructor is unchanged, so `test_plan_service_signature` still holds.
- `web/deps.py`: add `get_suggestion_service` (needs `ProviderService`, `LibraryService`, `SiteRulesService`, and a Mealie client). It yields `None` when Mealie is not connected, and the route then skips discovery. Also add a dependency that sets `request.state.ai_enabled = ProviderService.active_name() is not None`, attached to the plans router.
- `web/routes/pages.py`: `create_plan` and `regenerate_plan` call `discover` (see Design). `plan_view` pops the flash. `_render_plan` takes `discovery_status` and reads `request.state.ai_enabled`. A constant for the notice text is added to `messages.py` (`AI_DISABLED_NOTICE`).
- `domain/suggestions.py`: the `locked` parameter.
- `repositories.py`: no new queries are needed for the pipeline. Add `DeniedUrlRepository.is_denied` use as it is. Add `RecipeCacheRepository`-free access by using `LibraryService.cached()` (its `org_url` is already there).
- Tests: delete skip markers in the two acceptance files. Flip `enabled = true` for AT-009 and AT-010 in `factory/backlog/acceptance.toml`. `fake_finder.api_key` is already set by the `finder_factory` in `tests/conftest.py`, so no fake changes are needed.

Files: `services/suggestion.py` (new), `services/planning.py`, `domain/suggestions.py`, `messages.py`, `web/deps.py`, `web/routes/pages.py`, `web/templates/partials/plan_grid.html`, `static/app.css` (small), the two acceptance test files, `acceptance.toml`.

## Slices

1. Domain: add `locked` to `place` and unit tests in `tests/unit/test_suggestions.py`.
2. `services/planning.py`: `SuggestionView`, `PlanView.suggestions`, regenerate clears suggestions. Add integration tests.
3. `services/suggestion.py`: `DiscoveryResult` and `SuggestionService.discover` with the whole pipeline. Add integration tests for every drop reason, claim behaviour and outages. This is the largest slice.
4. Web: deps, `create_plan` and `regenerate_plan` wiring, flash, the template partial, the notice and CSS. Add route integration tests.
5. Turn on AT-009 and AT-010 (delete markers, flip the manifest). Run `factory/validate all`.

## Test Plan

Unit (`tests/unit/test_suggestions.py`):
- `place(..., locked=...)`: a locked empty slot is skipped for the next empty slot. A locked cooked slot is not swapped. Locked slots still count in the union. The default `()` keeps the existing tests green.

Integration (`tests/integration/test_suggestion_service.py`, a real temp SQLite with `FakeMealie` and `FakeUrlFinder`):
- Each drop reason, one test each: non-http, deny domain (no `fake_mealie.requests` entry for it), denied URL, a duplicate within the reply and a duplicate stored on the plan, library `org_url` match (also with a trailing slash), scrape failure, no shared key, and a non-staple-only overlap (staples are ignored).
- Placement: fill takes the first empty slot, a second suggestion takes the next one, swap then none for a one-slot plan (3 URLs are all shown), and `target_slot_id` is null for `none`.
- Finder call count and arguments: once, `count == suggestion_count + empties`, ingredients are non-staple keys, `exclude_domains` is the deny list. Not called when no provider, when `suggestion_count == 0` with no empties, or when the plan is missing.
- `LlmUnavailableError` and `LlmAuthError` give a status naming the provider and no rows. `MealieAuthError` or unreachable on scrape keeps earlier rows and returns the status.
- An allow-listed domain is stored as `pending` and `fake_mealie.writes == []`.
- Only URLs are stored: with a `reply_text` carrying a title and prose, no such text is in any column.

Integration (`tests/integration/test_plan_routes.py` additions): the notice appears with no provider and is absent with one. A provider failure still returns 200 with `discovery-status` after the redirect, and a second `GET` has no flash. Regenerate clears and re-runs discovery. An unauthenticated `POST /plans` still redirects to `/login`. The existing `Mealie not connected` path is unchanged. `tests/unit/test_import_direction.py` covers the layering.

Acceptance: AT-009 and AT-010 (12 tests) with the markers removed. The mapping to the criteria is: tests 1 to 3 and 6 of F06 cover queueing and drops, test 4 the empty slots, test 5 the count zero, F02 test 4 the model, F02 test 5 the active provider, and F02 test 6 the no-provider notice. `fake_mealie.writes == []` is asserted in the service tests.

Final: `factory/validate all`.

## Risks

- A suggestion's target can go stale when the user edits or regenerates slots. Regenerate clears suggestions and re-runs discovery. Edits that clear a target are T018's concern, which re-checks the target on approve.
- Many scrapes can be slow: up to 10 + 42 URLs at up to 30 s each, run inline in the request. The spec asks for no cap. If it proves a problem, add a cap or concurrency in a follow-on task.
- `data-placement` carries a slot key where the design standard text says `fill|swap|none`. I followed the acceptance helper contract and added `data-placement-kind` for the kind. The design standard should be updated at the next doc pass.
- `ingredient_keys` of a scraped page comes from Mealie's parsed lines. A page whose lines all reduce to empty keys is dropped by Mealie's own no-ingredients error.
- When the plan has no recipe slots, the finder gets an empty ingredient list, which is a weak prompt. It only happens when empties exist, and a fill is then the only way a suggestion survives.
- The PRD's `none` suggestions may not improve the plan. ADR-007 already records this.
- The task is flagged as the riskiest of M2. If outage-message handling overruns, move the session flash into a follow-on task. The service-level status return stays either way.

## Decisions

- Pipeline in `services/suggestion.py` with `discover(plan_id)` called by the routes, not inside `PlanService.create` — keeps `PlanService`'s constructor and tests unchanged and keeps the plan committed even if discovery fails.
- Failure message travels by a session flash on the 303 redirect, not a database column — avoids a migration for a transient message.
- Status text is the exception's own `user_message` ("Anthropic rejected the API key", "Anthropic is unavailable") — it already names the provider and matches the F02 wording.
- A URL matching a cached `org_url` is simply dropped from suggestions — the planner already treated that library recipe under the variety rule, as step 4 requires.
- Added `locked` to `domain.place` instead of copying logic in the service — one backward-compatible parameter so suggestions never share a target slot.
- After a fill or swap the service substitutes a synthetic `web:<n>` recipe into the working slot states — later suggestions are placed and counted against the plan as it would be.
- `data-placement` is `<date>-<meal>` or `none`, with `data-placement-kind` for the kind — AT-010 test 4 requires the slot form.
- Suggestion `ingredients` stores sorted ingredient keys, and `domain` stores the host with `www.` — AT-010 expects `www.` hosts and keys feed the overlap rule.
- A `MealieApiError` from `test_scrape` drops the URL, while other Mealie errors stop discovery and keep what is stored — an auth or outage problem is not a bad URL.
- Regenerate clears and re-runs discovery, and the suggestions section lives inside `#plan-grid` — slot rows are recreated, so old suggestions would dangle and HTMX re-renders must show the queue.
- Flip `enabled = true` for AT-009 and AT-010 in `acceptance.toml` — the manifest tracks which acceptance tests are on.
- No cap on `asked` beyond the spec's `suggestion_count + empty_slots` — the PRD and the task define it.
