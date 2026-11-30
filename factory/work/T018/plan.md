# T018 Plan: Approve and deny suggestions

Run: RUN-2026-11-30-T018-PLAN. Task: `factory/backlog/tasks/T018-approve-and-deny-suggestions.md` (Epic E6, Milestone M2, depends on T017).

## Goal

Let the user review the web-suggestion queue that T017 fills. Approving a pending suggestion has Mealie import the page (`create_from_url`), adds the new recipe to the local recipe cache, marks the suggestion `approved` with its `mealie_recipe_id`, and puts the recipe into the slot it was proposed for when that is still valid. Denying remembers the normalised URL in `denied_urls` for good and leaves the plan alone. The user can also re-run discovery for a plan and clear the denied URLs in settings. PRD features 7 and 9. Approval stays the only user-initiated Mealie write besides save, and lives in `services/suggestion.py`.

## Acceptance Criteria

- [ ] `POST /suggestions/{id}/approve` on a pending suggestion calls Mealie `create_from_url` once. `fake_mealie.recipes` then holds a recipe whose `org_url` equals the suggested URL, the suggestion shows `data-status="approved"`, and the stored `mealie_recipe_id` is that recipe's id.
- [ ] When the placement is still valid (see Design), the plan page shows that recipe in the target slot: `data-kind="recipe"`, `data-recipe-id` equal to the imported id. A `fill` target must still be empty. A `swap` target must still hold a cooked recipe.
- [ ] When the recipe is imported but cannot be applied (slot changed, variety rule refuses, no target, placement `none`, or the follow-up Mealie read fails), the suggestion is still `approved`, the slot is untouched, the recipe is available in swap options, and `data-testid="suggestion-status"` says why.
- [ ] A Mealie failure during `create_from_url` or the follow-up `get_recipe` leaves the suggestion `pending`, changes no slot, and shows the error text (`exc.user_message`) in `suggestion-status`.
- [ ] A second approve of an already approved suggestion makes no Mealie request and changes nothing. It answers 200 with the "Already imported" status. An unknown id answers 404 for approve, deny and find (unknown plan).
- [ ] `POST /suggestions/{id}/deny` on a pending suggestion stores the normalised URL in `denied_urls`, sets `denied`, leaves every slot as it was, and makes no Mealie request. Deny on a non-pending suggestion changes nothing and shows a status.
- [ ] A denied URL is never stored as `pending` again, on this plan or any later plan, until the denied URLs are cleared.
- [ ] `POST /plans/{plan_id}/suggestions/find` runs discovery again for that plan and re-renders the plan section. URLs already suggested on the plan (any status), denied, or already in the library are skipped. A slot that already has a pending suggestion is not targeted by a new one.
- [ ] Settings has a "Denied URLs" section showing the count (`data-testid="denied-urls-count"`). `POST /settings/denied-urls/clear` empties the table, shows a status (`denied-urls-status`), and a cleared URL can be proposed again.
- [ ] While a suggestion is pending, `fake_mealie.writes` holds nothing about it. After the finder's reply contains a full recipe, the `suggestions` table and Mealie contain the URL only, never the reply text.
- [ ] Every new route redirects an unauthenticated client to `/login`.
- [ ] AT-011: the four tests in `tests/acceptance/test_f07_import_approval.py` pass with their skip markers deleted and nothing else changed. AT-013: see Decisions (D1). `test_f09_reply_text_without_a_url_adds_nothing` and `test_f09_failed_preview_drops_the_url` pass with their markers deleted. `test_f09_imported_recipe_has_its_fetched_source_url` needs allow-list auto-import (T019), so it keeps its marker and is not edited.
- [ ] `factory/validate all` passes.

PRD acceptance tests turned on: AT-011 (all four tests) and, in part, AT-013 (two of three tests, D1).

## Design

### UI

Plan page, suggestion section (`partials/plan_grid.html`, inside `#plan-grid`):

- Each `<li data-testid="suggestion-<id>">` keeps its `data-status`, `data-placement`, `data-placement-kind` and the existing child testids.
- When `item.status == "pending"`, the item gets two forms: Approve (`action="/suggestions/<id>/approve"`) and Deny (`action="/suggestions/<id>/deny"`). Each has `method="post"`, `hx-post` to the same path, `hx-target="#plan-grid"`, `hx-swap="outerHTML"`, `hx-disabled-elt="find button"`. Testids: `approve-<id>` and `deny-<id>` on the forms.
- Non-pending items show no buttons. A visible label shows the status text (Approved or Denied).
- One `<p role="status" data-testid="suggestion-status">` after the list, rendered only when the handler passes `suggestion_status`.
- A "Find more" form below the list posts to `/plans/<plan_id>/suggestions/find` (`data-testid="find-more"`). It is rendered only when `ai_enabled` (AI is linked). It targets `#plan-grid`.
- The suggestion section is shown whenever `plan.suggestions` exists, as now.

Settings page: new partial `partials/denied_urls.html`, included in `pages/settings.html` after the sites section.

- `<section id="denied-urls">` with `<h2>Denied URLs</h2>`.
- `<p data-testid="denied-urls-count">` reads "No denied URLs", "1 denied URL" or "N denied URLs".
- A form posting to `/settings/denied-urls/clear` (`hx-post`, `hx-target="#denied-urls"`, `hx-swap="outerHTML"`), with the Clear button disabled when the count is 0.
- `<p role="status" data-testid="denied-urls-status">`.

Messages (new, in `messages.py`; the PRD names no wording, these follow its style):

- `SUGGESTION_IMPORTED_PLACED = "Imported {title} and added it to {slot}"`
- `SUGGESTION_IMPORTED_SLOT_CHANGED = "Imported {title}, but {slot} has changed. Pick it from the slot's options"`
- `SUGGESTION_IMPORTED_REPEAT = "Imported {title}, but it can't go in {slot} without breaking the no-repeat rule. Pick it from another slot's options"`
- `SUGGESTION_IMPORTED_UNPLACED = "Imported {title}. Pick it from a slot's options"`
- `SUGGESTION_IMPORTED_NOT_PLACED = "Imported {title}, but it could not be placed: {error}"`
- `SUGGESTION_IMPORT_FAILED = "Could not import {title}: {error}"`
- `SUGGESTION_ALREADY_APPROVED = "Already imported"`
- `SUGGESTION_ALREADY_DENIED = "Already denied"`
- `SUGGESTION_DENIED = "Denied {title}. It will not be suggested again"`
- `SUGGESTION_DENY_AFTER_IMPORT = "Already imported, so it can't be denied"`
- `DISCOVERY_NOTHING_NEW = "No new recipes found"`
- `DENIED_URLS_NONE = "No denied URLs"`, `DENIED_URLS_COUNT = "{count} denied {noun}"`, `DENIED_URLS_CLEARED = "Cleared {count} denied {noun}"`

`{slot}` is `<YYYY-MM-DD> <meal>`.

### HTTP routes

All guarded (they live in routers already in `GUARDED_ROUTERS`). Responses follow the existing plan edit routes: 200, a partial when `HX-Request` is true and the full page otherwise.

| Route | Success | Other |
|---|---|---|
| `POST /suggestions/{id}/approve` | 200, plan section with `suggestion-status` | 404 unknown id. 409 with `MEALIE_NOT_CONNECTED` if no Mealie connection. Mealie failure is 200 with the failure text (like the swap route). |
| `POST /suggestions/{id}/deny` | 200, plan section with `suggestion-status` | 404 unknown id. |
| `POST /plans/{plan_id}/suggestions/find` | 200, plan section; `discovery-status` shows an LLM or Mealie failure, or `DISCOVERY_NOTHING_NEW` when something was asked and nothing stored | 404 unknown plan. With no Mealie connection, the plan section shows `MEALIE_NOT_CONNECTED` in `edit-status`. With no active provider, nothing is asked and the grid's existing `ai-disabled-notice` shows. |
| `POST /settings/denied-urls/clear` | 200, `denied_urls.html` partial (full settings page without HX) | none |

The approve/deny/find routes sit in `web/routes/pages.py` next to the other plan edit routes so they reuse `_render_plan` and `_edited`. Both gain a `suggestion_status: str | None = None` parameter that is passed to the template.

### Data model

No schema change and no migration. `suggestions.status` takes `approved` and `denied` (alongside `pending`); `mealie_recipe_id` is set on approval. `denied_urls` rows are inserted on deny and deleted on clear. A suggestion whose `target_slot_id` is NULL (slot deleted, `ON DELETE SET NULL`) is treated as unplaced (T016 QA carry-over recorded in `factory/decisions.md`).

### Domain API

`domain/suggestions.py` gains one pure function:

```python
def placement_fits(placement: Placement, slot_kind: SlotKind | None) -> bool:
    """Fill needs an empty slot; swap needs a cooked recipe; none or no slot never fits."""
```

### Service API

```python
class ReviewOutcome(StrEnum):  # in services/suggestion.py
    IMPORTED = "imported"; FAILED = "failed"; UNCHANGED = "unchanged"

@dataclass(frozen=True, slots=True)
class ReviewResult:
    plan_id: int
    outcome: ReviewOutcome
    message: str
```

- `SuggestionService.approve(suggestion_id: int) -> ReviewResult | None` (None = unknown id).
- `SuggestionService.deny(suggestion_id: int) -> ReviewResult | None`.
- `SuggestionService.__init__` gains `clock: Clock` as the last parameter. `deps.get_suggestion_service` and the one test helper pass it.
- `LibraryService.add(detail: RecipeDetail) -> None`: upsert one recipe into `recipe_cache` (ingredient keys through `ingredient_keys`), no commit.
- `DeniedUrlRepository.count() -> int`.
- New `services/denied_urls.py`: `DeniedUrlsService(session)` with `count()` and `clear() -> int` (commits).

## Approach

Approve (`SuggestionService.approve`):

1. Load the row. Unknown gives None. A non-pending row returns `UNCHANGED` with `SUGGESTION_ALREADY_APPROVED` or `SUGGESTION_ALREADY_DENIED`, and makes no Mealie call.
2. `slug = client.create_from_url(row.url)`, then `detail = client.get_recipe(slug)`. Any `MealieError` returns `FAILED` with `SUGGESTION_IMPORT_FAILED` using `exc.user_message`. The row stays `pending` and nothing is committed.
3. On success: `library.add(detail)`; `suggestions.set_status(id, "approved", mealie_recipe_id=detail.id)`; `session.commit()`. From here the import is final, whatever happens next.
4. Apply: look up the target slot with `PlanRepository.slot(plan_id, target_slot_id)`. If the id is NULL, the slot is gone, or `placement_fits(Placement(row.placement), SlotKind(slot.kind))` is false, return `IMPORTED` with the unplaced or slot-changed message. Otherwise call `PlanEditService(session, library, client).swap(plan_id, slot_id, detail.id)`, which already enforces the variety rule against Mealie history and plan cooks, replaces the slot, recomputes leftovers and commits. `SwapResult.DONE` gives the placed message; `NOT_ALLOWED` gives the repeat message; `NOT_FOUND` gives the slot-changed message. A `MealieError` from the history read gives `SUGGESTION_IMPORTED_NOT_PLACED`.

Why reuse `PlanEditService.swap`: it is the existing, tested way to put a library recipe in a slot (`apply_swap`, `recompute_leftovers`, `apply_states`, which also resets the slot's save status to pending). It is not a Mealie write, so the design standard's writer list stays true. A swap onto a slot that is the source of a leftover is handled by its leftover recompute (T016 QA note).

Deny (`SuggestionService.deny`): unknown gives None. `approved` returns `UNCHANGED` with `SUGGESTION_DENY_AFTER_IMPORT`. `denied` returns `UNCHANGED` with `SUGGESTION_ALREADY_DENIED`. Pending: `DeniedUrlRepository.add(normalise_url(row.url) or row.url, clock.now())`, `set_status("denied")`, commit. Slots are not touched.

Discovery re-run: the route calls the existing `discover(plan_id)`. One change in `_start`: slots targeted by `pending` suggestions with a target are pre-added to `run.claimed`, so a second run does not propose a second recipe for the same slot. `seen` already holds every stored URL for the plan, so repeats and denied URLs are skipped. `DiscoveryResult` with `asked > 0`, `stored == 0` and no status gives `DISCOVERY_NOTHING_NEW`.

Denied URLs settings: a `DeniedUrlsService` and a `DeniedUrlsDep` in `web/deps.py`. To avoid threading a new service argument through every `_settings_context` call site, a router-level dependency `set_denied_count` (same pattern as `set_ai_enabled`) stores the count on `request.state.denied_count` before each settings request. `_settings_context` takes the count through a small `denied_context(request)` helper that all renders go through; the clear handler sets `request.state.denied_count = 0` after clearing. The `settings_page` and `_render_section` calls add `denied={"count": ..., "status": ...}` to the render context.

Files touched:

- `src/mealie_manager/domain/suggestions.py` (add `placement_fits`)
- `src/mealie_manager/services/suggestion.py` (approve, deny, clock, claimed pre-seed)
- `src/mealie_manager/services/library.py` (`add`)
- `src/mealie_manager/services/denied_urls.py` (new)
- `src/mealie_manager/db/repositories.py` (`DeniedUrlRepository.count`)
- `src/mealie_manager/messages.py`
- `src/mealie_manager/web/deps.py` (clock into the suggestion service; denied-URLs deps)
- `src/mealie_manager/web/routes/pages.py`, `src/mealie_manager/web/routes/settings.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`, `partials/denied_urls.html` (new), `pages/settings.html`
- `src/mealie_manager/web/static/app.css` (minor spacing for the buttons, optional)
- `tests/acceptance/test_f07_import_approval.py`, `tests/acceptance/test_f09_never_invent_web.py` (marker deletions only)
- `factory/backlog/acceptance.toml` (AT-011 `enabled = true`; AT-013 per D1)
- the tests listed in the Test Plan

Imports stay downward only: `web -> services -> (domain, clients, db)`. `SuggestionService` depends on `PlanEditService` and `LibraryService`, both services, as it already does on `LibraryService`.

## Slices

1. Domain and repository. `placement_fits` with unit tests. `DeniedUrlRepository.count`. `LibraryService.add` with a test that the added recipe appears in `cached()` and survives a `refresh()` that lists it.
2. Service. Messages, `clock` injection (update `deps` and the `Env.service` helper in `tests/integration/test_suggestion_service.py`), `approve`, `deny`, the `_start` claimed pre-seed. Integration tests for the service.
3. Plan routes and template. `approve`, `deny`, `find`, the `suggestion_status` plumbing, the buttons and "Find more" form. Update `test_suggestion_row_shows_its_contract_and_no_buttons` in `tests/integration/test_plan_discovery_routes.py`: its "no buttons" assertions (`"approve" not in html`, `"deny" not in html`) become assertions that a pending row has `approve-<id>` and `deny-<id>` forms and a non-pending row has none. Rename it to match. Route integration tests.
4. Denied-URL settings. `DeniedUrlsService`, `set_denied_count`, partial, `POST /settings/denied-urls/clear`. Route and service tests.
5. Acceptance. Delete the skip markers in AT-011 (four tests) and the two F09 tests named in D1. Flip `enabled` in `acceptance.toml`. Run `factory/validate all`.

## Test Plan

Unit (`tests/unit/test_suggestions.py`, extended): `placement_fits` for fill on empty (true), fill on recipe or leftover (false), swap on recipe (true), swap on empty or leftover (false), `none` or a missing slot (false).

Integration, service (`tests/integration/test_suggestion_service.py`, extended; real SQLite, `FakeMealie`, `FakeUrlFinder`, `FixedClock`):

- approve fill: recipe in `fake_mealie.recipes` with `org_url == URL`, row `approved` with `mealie_recipe_id`, recipe in `recipe_cache`, slot is `recipe` with that id, exactly one `create/url` request.
- approve swap: the slot's old recipe is replaced.
- approve when the slot was filled by the user meanwhile: approved, slot untouched, "slot has changed" message, recipe in cache.
- approve refused by the variety rule (plan has a conflicting cook): approved, slot untouched, repeat message.
- approve with a NULL `target_slot_id` and with placement `none`: approved, unplaced message, no slot change.
- approve repeat: no new request in `fake_mealie.requests`; message `SUGGESTION_ALREADY_APPROVED`.
- approve with Mealie failing (page removed from `fake_mealie.pages` gives 400; `mark_local` gives 500; a `MealieAuthError` stub): row stays `pending`, no cache row, no slot change, message carries the error text.
- approve where `get_recipe` fails after the import: row stays `pending`, message shown.
- approve where the history read fails after the import: approved, `IMPORTED_NOT_PLACED` message.
- deny: row `denied`, normalised URL in `denied_urls`, `fake_mealie.writes == []`, slots unchanged; deny of approved and denied rows change nothing; unknown id gives None.
- never reappears: after deny, `discover` on the same plan and on a new plan stores no `pending` row for the URL; after `DeniedUrlsService.clear()` it can be stored again.
- discovery re-run: second `discover` skips stored URLs, does not target a slot that has a pending suggestion, and returns `asked > 0, stored == 0`.
- no LLM text stored: a finder reply holding a full recipe plus one URL; every `suggestions` column and every `fake_mealie.writes` body contains no part of the reply text.

Integration, routes (`tests/integration/test_suggestion_routes.py`, new): for each of approve, deny and find: success, unknown id or plan (404), unauthenticated POST redirects to `/login`. Plus: approve with a Mealie failure shows `suggestion-status` and keeps `data-status="pending"`; repeat approve shows "Already imported" and adds no request; HTMX request returns the partial (`<section id="plan-grid">`, no `<html>`); Mealie not connected gives 409 for approve and deny. `tests/integration/test_denied_urls_routes.py` (new): settings page shows the count; clear empties the table, shows `Cleared 2 denied URLs`, and count is 0; unauthenticated redirect; HTMX returns the partial; clear with nothing to clear shows the none-text.

Acceptance (driven through HTTP routes):

- AT-011: `test_f07_queued_suggestion_is_not_written_to_mealie`, `test_f07_approving_imports_with_source_url_and_fills_the_slot`, `test_f07_denying_never_imports_and_never_proposes_again`, `test_f07_cleared_denied_urls_can_be_proposed_again`. Markers deleted, nothing else.
- AT-013: `test_f09_reply_text_without_a_url_adds_nothing` and `test_f09_failed_preview_drops_the_url`, markers deleted. `test_f09_imported_recipe_has_its_fetched_source_url` keeps its marker (D1).

The browser flow is T021 and is not touched. No contract test is needed: no new `MealieClient` method (`create_from_url` and `get_recipe` already have handlers in `FakeMealie` and contract tests).

## Risks

- AT-013 test one cannot pass in T018. It sets an allow-listed site and expects the recipe imported during plan generation, which is T019. See D1; the orchestrator should confirm.
- A crash or timeout between Mealie's import and the local commit leaves the recipe in Mealie with the suggestion still `pending`. A retry gets 409 from Mealie, shown as the error, and the recipe appears in the library on the next refresh. Accepted; the same applies when `get_recipe` fails after a successful import.
- Two near-simultaneous approves of one suggestion: the second gets Mealie's 409 and shows the error while the first succeeds. The forms use `hx-disabled-elt` to make a double click unlikely. A guard like `SaveGuard` is not planned for a single-user app.
- Applying through `PlanEditService.swap` re-reads the Mealie meal plan for the history window. This costs one extra GET and can fail after the import; handled by `IMPORTED_NOT_PLACED`.
- The `request.state.denied_count` pattern is indirect. If Build finds a cleaner way to feed the count to `_settings_context` without touching every call site, it may use it, provided the section renders on both the full page and the partial.
- The existing integration test that asserts no approve or deny text must change; leaving it would fail the run.

## Decisions

- D1. AT-013's first test needs allow-list auto-import (T019), so it cannot pass in T018 with unchanged assertions. T018 deletes the markers on the other two F09 tests, leaves that one marker untouched, and leaves `acceptance.toml` AT-013 `enabled = false` until T019 removes it. AT-011 is set to `enabled = true`. Reasoning: pulling T019's auto-import into T018 would change its scope and leave T019 empty; weakening the test is forbidden.
- D2. Applying an approved recipe reuses `PlanEditService.swap` rather than new placement code. It already enforces the variety rule and leftover recompute and is not a Mealie write.
- D3. "Variety rule still allows it" is judged as: the slot is still in the state the placement assumed (`placement_fits`) and `swap` accepts the recipe. A brand-new recipe has no history, so the swap check mostly guards against changed plans and fails safe.
- D4. An import failure leaves the suggestion `pending` and returns 200 with the error text, as the existing swap route does for Mealie errors. No error status code.
- D5. Approve of a denied suggestion and deny of an approved one make no write and show a status (200, not an error); only unknown ids give 404.
- D6. Mealie not connected gives 409 on approve and deny (it cannot happen after suggestions exist, since the connection cannot be removed), and a status message on find.
- D7. The slots targeted by `pending` suggestions are pre-claimed in a re-run discovery so two pending suggestions never target the same slot.
- D8. Denied suggestions stay visible in the plan's list with a "Denied" label rather than disappearing, so the user can see what happened. Only pending ones have buttons.
- D9. `SuggestionService` takes an injected `Clock` for `denied_at`.
- D10. New messages use the PRD's style; the PRD gives no wording for them.
