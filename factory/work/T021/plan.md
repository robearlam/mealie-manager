# T021 Plan: Approve and deny browser flow

Run: RUN-2026-12-01-T021-PLAN. Task base commit: d739c79. Task: `factory/backlog/tasks/T021-approve-deny-browser-flow.md` (Epic E7, Milestone M2, depends on T019).

## Goal

Add the browser test that M2's exit criteria ask for. Through a real browser against `live_server`, it sets up the app, connects Mealie (the fake), links an AI provider in Settings (with `FakeUrlFinder` behind `finder_factory`), generates a plan that has two pending suggestions, approves one and denies the other. It then checks that the approved recipe is in its slot and that the denied one is no longer awaiting review. A small template fix is allowed only if the browser exposes a defect.

## Acceptance Criteria

- [ ] `tests/browser/test_suggestions.py` has one test, collected with the `browser` marker by `tests/browser/conftest.py`. It passes headless under `factory/validate test` and runs in under 30 s.
- [ ] The test goes through first-run setup, saving the Mealie connection, linking a provider and making it active (the `active-provider` element names it), all in the UI.
- [ ] Generating a plan shows exactly two `suggestion-<id>` elements with `data-status="pending"`.
- [ ] After Approve: that suggestion has `data-status="approved"`. The slot named by its earlier `data-placement` has `data-kind="recipe"` and a `data-recipe-id` equal to the imported recipe's id in `fake_mealie.recipes`. The recipe's `org_url` is the suggested URL.
- [ ] After Deny: the other suggestion has `data-status="denied"` and no Approve or Deny form. Nothing was imported for its URL, so `fake_mealie.recipes` has no recipe with that URL.
- [ ] Nothing was written to Mealie before the two button clicks (`fake_mealie.writes` is empty at the queue stage).
- [ ] The test has no `time.sleep` and no `networkidle`. It waits with `expect(...)` only.
- [ ] Browser locators use `data-testid` only, through `tid()`. Field `#id` selectors and `get_by_role` button names are used only where the existing browser tests already use them (form fields and button labels).
- [ ] Any template fix has an integration test.
- [ ] `factory/validate all` passes.

PRD acceptance tests turned on: none (the task lists none). The F06 and F07 acceptance tests already cover this behaviour over HTTP.

## Design

### UI

No new UI. The existing markup is used, with these `data-testid`s:

- `mealie-form`, `mealie-status`
- `provider-anthropic-form`, `provider-anthropic-status`, `active-provider`
- `plan-form`, `plan-grid`
- `suggestion-<id>`, `suggestion-title`
- `approve-<id>`, `deny-<id>`
- `suggestion-state`, `suggestion-status`
- `slot-<date>-<meal>`

Refresh strategy (the task's "decide in Plan" note): `partials/plan_grid.html` is the whole `<section id="plan-grid">`. It holds the slot table and the suggestions queue. The approve and deny forms already use `hx-target="#plan-grid" hx-swap="outerHTML"`. Both routes return that whole fragment through `_edited(...)`. One swap therefore refreshes the slots and the queue together. No `HX-Trigger` event and no second fragment is needed, and none is added.

### HTTP routes

None added or changed.

## Approach

Test-only change, in `tests/browser/test_suggestions.py`. It reuses `setup_and_login` and `tid` from `tests/browser/conftest.py`, the `live_server` fixture, and the existing `fake_mealie` and `fake_finder` fixtures. It imports `add_page` from `tests.acceptance.helpers` to register scrapeable pages.

Test arrangement:

1. `fake_mealie.add_recipe(...)` for a few library recipes, enough that the plan has filled slots and open options. The chicken-and-rice set from F07 works.
2. Two web URLs: `add_page(fake_mealie, URL_A, "Chicken rice bowl", [...])` and the same for `URL_B` on a different site. `fake_finder.urls = [URL_A, URL_B]`.
3. Drive the UI:
   - `setup_and_login`.
   - `/settings`: fill `#mealie-base-url` and `#mealie-api-key`, click Save inside `mealie-form`, then `expect(mealie-status)` contains "Connected" (as in `test_plan_and_save.py`).
   - Provider: fill `#provider-anthropic-api-key` and click Save inside `provider-anthropic-form`. Then click "Make active" inside `provider-anthropic`, and `expect(active-provider)` to show it.
   - `goto("/")` and click "Make plan" with the form at its defaults. Do not fill start or days: every change re-renders the form over HTMX and the only existing way to wait for that is `networkidle` (see Decisions).
   - `expect(suggestion-<id>)` elements to have count 2. Read each id from the `data-testid` attribute and its title from `suggestion-title`. Read `data-placement` before clicking.
4. Approve one: click the button inside `approve-<id>`. Wait with `expect(suggestion-<id>).to_have_attribute("data-status", "approved")`. Assert the placed slot with `expect(...).to_have_attribute("data-kind", "recipe")` and `data-recipe-id`. Compare it to the imported recipe in `fake_mealie.recipes`, filtered by `org_url`, after the `expect` has passed.
5. Deny the other: click inside `deny-<id>`, then `expect(...)` `data-status` is `denied` and `approve-<id>` has count 0. Assert that no recipe in `fake_mealie.recipes` has the denied URL.

The slot may be an existing filled slot (placement `swap`) or an empty one (`fill`), depending on the planner. Assert via `data-placement`, not a fixed slot. If the placement is `none` ("extra option"), the browser cannot show the recipe in a slot. The library is then sized so both suggestions have slot placements, and the test asserts `data-placement-kind` is not `none` for the approved one. The seed is fixed through the default form, so the outcome is deterministic. Build confirms this on the first run.

Files affected: `tests/browser/test_suggestions.py` (new). Possibly `src/mealie_manager/web/templates/partials/plan_grid.html` and one integration test under `tests/integration/`, only if a defect shows up.

## Slices

1. Write the test through to the queue stage: setup, Mealie, provider, plan, two pending suggestions. Run it on its own with `uv run pytest tests/browser/test_suggestions.py`.
2. Add approve with the slot assertions and the Mealie `org_url` check.
3. Add deny with its assertions.
4. If the browser exposes a template or HTMX defect, fix it minimally and add an integration test for it. Otherwise skip this slice.
5. Run `factory/validate all`. Confirm the test's runtime is under 30 s, and grep the new file for `sleep` and `networkidle`.

## Test Plan

| Criterion | Proof |
|---|---|
| Passes headless, under 30 s | `factory/validate test`; run `uv run pytest tests/browser/test_suggestions.py --durations=3` |
| UI-only setup, provider active | `expect` on `mealie-status` and `active-provider` inside the test |
| Two pending suggestions | `expect(...).to_have_count(2)` on the suggestions, then `data-status="pending"` |
| Approve fills the slot | `data-kind`, `data-recipe-id` and `fake_mealie.recipes[...].org_url` |
| Deny leaves the queue | `data-status="denied"`, no `approve-<id>`, no recipe with that URL |
| No writes before review | `fake_mealie.writes == []` before the first click |
| No sleep or networkidle | grep of the new file during review |
| Template fix (if any) | integration test in `tests/integration/` that posts approve or deny with `hx-request: true` and checks the returned fragment |
| Everything | `factory/validate all` |

## Risks

- **Flaky waits:** the HTMX swap replaces `#plan-grid`, so a locator captured before the swap goes stale. Mitigation: re-query by `data-testid` after each click and always `expect` before reading attributes.
- **Placement is `none` or differs by seed:** the planner might place a suggestion as an extra. Mitigation: size the library so slots exist, and read `data-placement` from the DOM before approving.
- **A suggestion can fail to import** (the fake page must scrape): `add_page` is already proven in the F07 acceptance tests.
- **Provider Save flow in the browser:** the provider section re-renders into `#ai-providers`. "Make active" appears only after the key is linked. Mitigation: `expect` the `provider-anthropic-status` first.
- **Runtime:** a full browser flow is typically 5 to 10 s, well under the 30 s limit.

## Decisions

Also appended to `factory/decisions.md`.

- No `HX-Trigger` or multi-fragment response. The approve and deny targets are already `#plan-grid`, which contains both the grid and the queue.
- "Gone from the queue" means `data-status="denied"` with the buttons removed. The template keeps decided rows with a state label, and changing that is beyond this task.
- Leave the plan form at its defaults, because waiting for its HTMX re-render would need `networkidle`, which this task forbids.
- Template changes only if the browser run exposes a defect, each with an integration test. None is expected.
