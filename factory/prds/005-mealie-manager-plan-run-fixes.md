# Change PRD — Mealie Manager: Make plan works end to end and shows its progress

## Goal

First real use of the model picker release showed four problems on a real library (57 recipes, 359 ingredient lines, Mealie v2.8.0, Anthropic `claude-haiku-5-5`):

- Web suggestions never appear. The web search works and returns real recipe pages, but the app misreads Mealie's preview of every page as having no ingredients and silently drops it. Web suggestions have never worked against a real Mealie.
- Ingredient classification always fails. The app sends 200 ingredients in one request, and the reply is cut off at the token limit, so it can't be read. The plan then says "Couldn't classify some recipes with Anthropic", although every recipe was classified.
- Every plan says "Approximate plan: the search was cut short". A library of this size can't be searched exhaustively even in 60 seconds, so the notice is always shown and can't be acted on.
- **Make plan** takes a long time with nothing on screen to show it's working.

This change fixes all four, makes the web suggestion count a target the app works to reach, and lines up the **Check key** and **Save** buttons.

## Changes to Existing Features

### C1. Web suggestions read Mealie's plain-text ingredient lines (Fixes F06 — AT-010)

- **Today:** before suggesting a page, the app asks Mealie to preview it (`POST /api/recipes/test-scrape-url`). It reads each `recipeIngredient` entry only as an object with `food`, `note`, `display` or `originalText`. Mealie v2.8 returns the page's ingredient lines as plain strings (for example `"1/2 tsp black pepper"`), so every real page is dropped as "page has no ingredients", with no message.
- **New:** a `recipeIngredient` entry that is a plain string is used as that ingredient line's text. Object entries are read as today. A page is still dropped when it has no name or no usable ingredient line.
- **Example:** Mealie previews `https://www.recipetineats.com/beef-stew/` with the name "Beef Stew" and `recipeIngredient` `["1.2 kg / 2.4lb chuck beef (, cut into 3.5 cm cubes)", "1/2 tsp black pepper", "3 tbsp olive oil (, divided)"]` → it becomes a suggestion titled "Beef Stew", with its ingredients read from those lines (black pepper and olive oil are staples).
- **Affected tests:** none are superseded. The AT-010 examples keep passing. The Mealie fake must also be able to return plain-string ingredient lines, matching real Mealie.

### C2. "Web suggestions per plan" is a target, not a single request (Fixes F06 — AT-010)

- **Today:** Settings → Planning → **Web suggestions per plan** (0–10, default 3) is the number of URLs requested in one web search, plus one per empty slot. Whatever survives the checks (duplicates, denied sites, recipes already in the library or recently planned, not a meal, no ingredients) is kept, which may be none. Dropped pages produce no message.
- **New:**
  - The setting is the number of web suggestions the app aims to add to each new plan, plus one per empty slot, as today.
  - If fewer survive the checks, the app asks again for the shortfall. It excludes every URL it has already seen for this plan. It makes at most 3 web-search requests per plan in all.
  - If it still falls short, the plan page says "Found <n> of <target> web recipes". (assumed wording)
  - 0 still turns web suggestions off, and makes no request.
- **Example:** target 3. The first search returns 3 URLs, one of which is already in the library and one is not a meal → 1 suggestion. The app asks for 2 more, and both pass → 3 suggestions, and no shortfall message.
- **Example:** target 3. Three searches together yield only 1 usable page → 1 suggestion and "Found 1 of 3 web recipes". No fourth search is made.
- **Affected tests:** AT-010 `test_f06_valid_urls_become_suggestions` and `test_f06_suggestion_count_zero_turns_suggestions_off` keep passing. Any AT-010 test that relies on exactly one finder call when URLs are dropped (for example `test_f06_unparseable_url_is_dropped`, `test_f06_denied_domain_is_dropped_before_fetching` and `test_f06_url_of_a_recently_planned_recipe_is_dropped`) may now see follow-up calls. Their assertions about what is dropped stay. Only a count of finder calls, where one exists, changes.

### C3. Ingredient classification works on a real library, and its failure is named (Fixes N2 of increment 3 — AT-028)

- **Today:** ingredient keys are sent 200 per request, and the model is asked to repeat each key back with its canonical name and perishable flag. 200 keys produce a reply longer than the 8,192-token limit, so the reply is cut off, can't be parsed, and the run fails on every plan. A failure in the ingredient step shows "Couldn't classify some recipes with <Provider>; they can fill any meal for now.", although the recipes were classified.
- **New:**
  - Ingredient keys are classified in batches small enough that a full reply fits within the token limit for a library like the one above. (assumed: the factory picks the batch size and reply format, for example numbering the keys instead of echoing them back.)
  - A reply cut off at the token limit is not a failure: the app splits that batch in half and retries each half, down to a single key.
  - The recipe-classification failure keeps today's message. When only the ingredient step fails, the plan page shows "Couldn't sort some ingredients with <Provider>; shared ingredients may be missed for now." (assumed wording)
  - Each classification or web-search failure is written to the app log with the provider, the model, the step and the error type, never the key or the reply text.
- **Example:** 359 ingredient keys, a mocked provider that cuts off any reply covering more than 100 keys → every key gets a label, no notice is shown, and the next plan makes no ingredient requests.
- **Example:** a mocked provider that classifies every recipe but fails every ingredient request → the plan is shown with "Couldn't sort some ingredients with Anthropic; shared ingredients may be missed for now." and without "Couldn't classify some recipes…".
- **Affected tests:** AT-028 `test_f27_a_failed_classification_still_gives_a_plan` keeps its message for a failure in the recipe step. If its fixture fails only the ingredient step, that fixture changes to fail the recipe step, and the test's assertion is not superseded. The other AT-028 tests are unchanged.

### C4. The "Approximate plan" notice is removed (Fixes F04)

- **Today:** when the planner's time or step budget runs out before it has proved the best plan, the plan page shows "Approximate plan: the search was cut short". On a real library this happens on every plan.
- **New:** the notice is never shown. The planner keeps its budget and its best-found plan, and the plan record keeps the `exhaustive` flag.
- **Example:** a plan where the search budget ran out → the plan is shown with no "Approximate plan" text.
- **Affected tests:** no acceptance test asserts the notice. The integration tests that do are updated.

### C5. Check key and Save sit together (Fixes C1 of increment 4 — AT-029)

- **Today:** on the "Add AI provider" form, **Check key** sits on its own row under the API key field, and **Save** appears lower down, under the status and model dropdown, so Check key looks misaligned.
- **New:** **Check key** and **Save** sit side by side in one row at the bottom of the form: Check key first, then Save. The status line and the **Model** dropdown appear above that row. Save is still disabled until a check has succeeded. The Change model form on the provider card uses the same order: dropdown, then **Save** and **Cancel** in one row. (assumed)
- **Example:** open Settings with no provider linked → the form shows Provider, API key, then a row with Check key and a disabled Save. Check a good key → the status and Model dropdown appear above that row, and Save becomes enabled.
- **Affected tests:** AT-029 keeps passing. Only the layout changes, and the `data-testid`s stay.

## New Features

### N1. Make plan shows its progress

Pressing **Make plan** opens an overlay over the page that lists the steps being performed. Each step shows as waiting, running (with a spinner), done (green tick), skipped, warning (amber, with its message) or failed (red, with its message). When every step has finished, the browser opens the new plan.

The steps, in order:

1. Reading recipes from Mealie
2. Sorting recipes into meals: skipped when no AI provider with a model is linked, or nothing new needs classifying
3. Building the plan
4. Searching the web for new recipes: skipped when there's no AI provider with a model, or the target is 0
5. Checking web recipes with Mealie: skipped when step 4 was skipped. While it runs, it shows "<n> of <target> found" as suggestions are accepted. (assumed)

Rules:

- A step that fails but doesn't stop the plan (classification, web search) turns amber with the message it shows on the plan page today. The remaining steps carry on.
- A step that stops the plan (Mealie unreachable or rejecting the key at step 1) turns red with today's message. The overlay offers **Back to the form**, which keeps what was entered.
- The overlay can't be dismissed while the steps run. If the user closes or reloads the page, the work carries on in the background, and the plan appears in the plan list when it's done.
- **Regenerate** on a plan shows the same overlay without step 1 (it re-reads Mealie only for its history check), and step 2 is skipped.
- Without JavaScript, Make plan works as today: one request, then the plan page.

**How you'd know it works** (Mealie and the provider mocked, steps slowed in tests):

- **Example:** a provider is linked and the target is 3. Press Make plan → the overlay lists the 5 steps. Step 1 shows a spinner while Mealie is read, then a green tick. Each later step goes green in turn, and the browser opens the new plan.
- **Example:** no AI provider is linked → steps 2, 4 and 5 show as skipped, steps 1 and 3 go green, and the plan opens.
- **Example:** the provider fails at step 2 → step 2 turns amber with "Couldn't classify some recipes with Anthropic; they can fill any meal for now.", steps 3 to 5 still run, and the plan opens with the same notice.
- **Example:** Mealie rejects the key at step 1 → step 1 turns red with today's Mealie error, no later step runs, no plan is stored, and Back to the form returns to the form with the entered values.

## Compatibility

- Breaking changes to the plan page and the settings forms are allowed. Keep the existing routes and `data-testid`s where they still make sense. `POST /plans` without HTMX keeps today's behaviour (do the work, then redirect to the plan), so the existing acceptance tests that post the form keep working.
- No data migration is needed. Existing plans keep their stored `exhaustive` flag. They no longer show the notice.

## Stack Changes

None. (assumed: the background work runs in the app process, for example a worker thread with its progress held in memory or in SQLite, and the overlay polls a progress route with HTMX. No task queue or new service.)

## Delivery Milestones

One milestone.

## Out of Scope

- Making the planner prove the best plan on large libraries, or giving it longer to search.
- Checking in advance whether a site lets Mealie read its recipes.
- A progress overlay for saving a plan to Mealie, or for approving suggestions.
- Changing the steps' order or what they do, beyond C1 to C3.

## Environment

- CI runs the existing Mealie contract tests (`tests/contract`) against a throwaway Mealie v2.8.0 container started in the workflow, so a mismatch with real Mealie, like C1, fails CI. The workflow creates the Mealie user and API token it needs. No external secret is required.
- The live smoke test, run by hand with real keys, should also confirm that one Make plan run adds at least one web suggestion.
