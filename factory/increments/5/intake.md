# Change Intake — Increment 5

PRD: factory/prds/005-mealie-manager-plan-run-fixes.md
Date: 2026-12-02

## Summary

The PRD fixes four problems found on first real use, and lines up two buttons. (C1) Mealie v2.8 returns scraped ingredient lines as plain strings, which the app must read. (C2) "Web suggestions per plan" becomes a target, reached with up to 3 web searches, with a shortfall message. (C3) Ingredient classification uses batches that fit the token limit, splits a cut-off batch, gets its own failure message, and failures are logged. (C4) The "Approximate plan" notice is removed. (C5) **Check key** and **Save** share one row. (N1) **Make plan** and **Regenerate** show a progress overlay while the work runs in the background. CI also runs the Mealie contract tests against a real Mealie v2.8.0, and the live smoke test confirms that a run adds a web suggestion.

## Behaviour Changes

Every existing behaviour the PRD explicitly changes or removes, one row each:

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| C1: "a `recipeIngredient` entry that is a plain string is used as that ingredient line's text." Today every such page is dropped as "page has no ingredients". | None superseded. AT-010 keeps passing ("none are superseded"). | A new example (the "Beef Stew" preview). `FakeMealie` must be able to return plain strings. Object entries and the drop rules are unchanged. |
| C2: "The setting is the number of web suggestions the app aims to add to each new plan... the app asks again for the shortfall... at most 3 web-search requests per plan", then "Found <n> of <target> web recipes". Today there is one request and drops are silent. | None superseded. AT-010 is touched (`test_f06_unparseable_url_is_dropped`, `test_f06_denied_domain_is_dropped_before_fetching`, `test_f06_url_of_a_recently_planned_recipe_is_dropped` now cause follow-up searches), but none of them counts finder calls, so they need no edit. | New examples: the shortfall filled on the second request, and 1 of 3 after three requests. |
| C3: "Ingredient keys are classified in batches small enough that a full reply fits"; "A reply cut off at the token limit is not a failure"; "When only the ingredient step fails, the plan page shows 'Couldn't sort some ingredients with <Provider>; shared ingredients may be missed for now.'" Also failure logging. | None superseded. AT-028 `test_f27_a_failed_classification_still_gives_a_plan` keeps its message: its `fail = True` fails the recipe request first, so the fixture should not need to change. | New examples: 359 keys with a cut-off above 100, and an ingredient-only failure. |
| C4: "the notice is never shown." The planner budget and the stored `exhaustive` flag stay. | None. No acceptance test asserts the notice. | The integration tests in `tests/integration/test_plan_routes.py` that assert "Approximate plan: the search was cut short" are updated. A new example asserts that the text is absent. |
| C5: "**Check key** and **Save** sit side by side in one row at the bottom of the form"; the Change model form uses "dropdown, then **Save** and **Cancel** in one row". | None superseded. AT-029 and AT-031 keep passing ("Only the layout changes, and the `data-testid`s stay"). | New layout checks (order of status, dropdown and button row). |
| N1 and Compatibility: **Make plan** and **Regenerate** show a progress overlay with the work in the background, instead of one blocking request. | None. `POST /plans` without HTMX "keeps today's behaviour". AT-026 posts Regenerate without HTMX and must keep getting the finished plan back. | New overlay examples (route and browser tests). |

No acceptance test is to be superseded in this increment.

## New Behaviour

- **N1, progress overlay.** Five steps: Reading recipes from Mealie; Sorting recipes into meals; Building the plan; Searching the web for new recipes; Checking web recipes with Mealie. Each is waiting, running, done, skipped, warning (with message) or failed (with message). Skip rules are as in the PRD. Step 5 shows "<n> of <target> found". A finished run opens the plan. A step 1 Mealie failure stores no plan and offers **Back to the form** with the entered values kept. The overlay can't be dismissed, and the work survives a closed or reloaded page. **Regenerate** shows steps 3 to 5 (see Conflicts 3). Without JavaScript, behaviour is as today.
- **Needed for N1:** an in-process background worker with a progress store, a progress route polled by HTMX, an HTMX path distinct from the synchronous one, progress reporting from the planning, classification and suggestion services, and new `data-testid`s in the design standard.
- **A plan list** (see Conflicts 1).
- **Needed for C2:** `RecipeUrlFinder` and all three adapters, plus `FakeUrlFinder`, must accept excluded URLs (today only excluded domains) and allow different replies per call.
- **Needed for C3:** the adapters must report a reply cut off at the token limit as distinct from other errors; a split-and-retry loop; a second stored failure state for the ingredient step (probably an Alembic revision, since only `classification_failed` exists); `FakeClassifier` must support cut-offs and per-kind failures.
- **Environment:** a CI workflow that starts Mealie v2.8.0, creates a user and API token, and runs `tests/contract`. The live smoke test also confirms that one Make plan run adds at least one web suggestion.

## Conflicts

1. **There is no plan list.** N1 says "the plan appears in the plan list when it's done", but the app has only `/`, `POST /plans` and `/plans/{id}`, with no list page or list query. No existing behaviour can be kept here. Reading chosen: add a minimal list of stored plans (date range, link to the plan), as needed by that sentence, with nothing more (no delete or rename). **Please confirm at the checkpoint.**
2. **Target 0 with empty slots.** C2 says "0 still turns web suggestions off, and makes no request", and also "plus one per empty slot, as today". Today 0 turns off only the extra suggestions: empty slots are still searched for (original PRD F06; `test_count_zero_still_asks_for_empty_slots`). Reading chosen: keep the existing behaviour. The target is the setting plus the empty slots, and no request is made (steps 4 and 5 skipped) only when that total is 0. **Please confirm**, because the other reading (0 means no search at all) changes F06 and F12 behaviour.
3. **Regenerate does re-read and classify today.** N1 says Regenerate "re-reads Mealie only for its history check, and step 2 is skipped". In fact `PlanService.regenerate` refreshes the library and classifies new or changed recipes, like Create. "Changing the steps' order or what they do" is out of scope. Reading chosen: Regenerate keeps that work. The overlay does not list steps 1 and 2 as running work (step 1 omitted, step 2 shown as skipped); the refresh and classification happen under "Building the plan", and any Mealie error or classification warning appears on that step. **Please confirm.**
4. **Find more.** C2 describes the target for "each new plan" and does not mention the **Find more** button, which uses the same discovery code. Reading chosen: Find more keeps today's single request, its "nothing new" message and no shortfall message or overlay. Regenerate produces a new set of slots and suggestions, so the target and the 3-request limit apply to it.
5. **Mealie errors after step 1.** N1 names only step 1 as stopping the plan. Today a Mealie error while reading meal-plan history (during building) also stops it. Reading chosen: keep that. Step 3 turns red with today's message and no plan is stored (for Regenerate, the old plan is unchanged). A Mealie error during step 5 keeps today's behaviour (the plan is kept and the message shown), so that step turns amber.
6. **Web-search messages are not stored.** N1 says the plan appears later if the page is closed, but the discovery message reaches the plan page only through a one-time session flash, which a background thread cannot write. Reading chosen: when the overlay opens the plan, the message shows as it does today. If the page was closed, the message may be lost. The architecture may store it with the plan.
   **Resolved at the checkpoint (human decision):** store the discovery message (and the shortfall message) with the plan, so the plan page shows it even when the overlay page was closed. Conflicts 1 to 5 are accepted with the readings above.

## Assumptions

- All "(assumed wording)" strings are used verbatim.
- `<target>` in "Found <n> of <target> web recipes" and "<n> of <target> found" is the setting plus the empty slots. Auto-imported (allow-listed) recipes count towards `<n>`.
- A web-search error (rejected key, missing or rejected model, provider unavailable) ends the search loop and shows today's error, not the shortfall message. Suggestions already accepted are kept.
- A follow-up request asks for the shortfall only. "Every URL it has already seen" includes dropped ones. The app still filters repeats itself, whatever the model returns.
- If there is an auto-import note as well as a shortfall, both are shown.
- A recipe-step classification failure still ends the classification run, as today, so only the recipe message shows. A single key that is still cut off counts as an ingredient-step failure.
- Failures classifying an individual web suggestion are logged and otherwise stay silent, as today.
- The ingredient-only warning also appears on step 2 of the overlay.
- Logs carry provider, model, step and error type only.
- Progress may be held in memory. If the app restarts mid-run, that run is lost. No data migration of existing plans is needed.

## Risks

- **The contract tests may not catch C1.** Real Mealie v2.8.0 refuses to fetch private and local addresses, so `tests/contract/test_mealie_scrape.py` asserts only a 500 for the local fixture server. Starting a container in CI does not by itself check the preview's shape. That needs a fixture page Mealie will fetch (a public address or a container network it accepts), or another source of the scraper's output. The architecture must settle this, or the PRD's aim "a mismatch with real Mealie, like C1, fails CI" is not met.
  **Resolved at the checkpoint (human decision):** keep the Mealie v2.8.0 container in CI for the contract tests of the other endpoints. Cover C1 with a recorded real Mealie v2.8.0 `test-scrape-url` reply as a test fixture: schema.org shape with `recipeIngredient` as plain strings, for example "Beef Stew" with `["1.2 kg / 2.4lb    chuck beef (, cut into 3.5 cm / 1.5\" cubes (Note 1))", "1/2 tsp black pepper", "3 tbsp olive oil (, divided)"]`. `FakeMealie`'s test-scrape returns that shape by default. Don't depend on a live public website in CI.
- **CI workflow files are under `.github/`**, which the factory guard restricts. The workflow was not inspected during intake, and the delivering task may need a human or a permitted route.
- **Background work and SQLite:** the worker needs its own session and Mealie and provider clients; concurrent writes, double-clicks and two runs at once need handling.
- **Overlay tests** must be deterministic ("steps slowed in tests") without real clock waits.
- **Existing tests that will break, below acceptance level:** `test_finder_is_called_once_with_count_and_keys` and similar call-count tests (`tests/integration/test_suggestion_service.py`, `test_plan_discovery_routes.py`), the notice tests, HTMX-header tests of Regenerate, and browser tests that press Make plan.
- **Shortfall message in existing scenarios:** many tests supply fewer URLs than the target, so the message will now appear in them. Any assertion that no discovery status is shown needs checking.
- **C5 and AT-029:** the HTMX Check key reply must still contain `provider-save` (enabled or disabled) and no `<form>` or key field, so moving the buttons into one row must keep that.
- **Cost and time:** up to 3 web searches plus a classification per surviving page makes a run slower and dearer.
- **Live behaviour** (token limits, cut-off signals, exclusion of URLs) differs by provider and is only checked by the manual smoke test.
