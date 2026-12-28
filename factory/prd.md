# PRD — Mealie Manager

## Goal

A companion app for a self-hosted [Mealie](https://mealie.io) instance that automates meal planning. Given a number of days, the number of people eating and which meals to plan (breakfast, lunch, dinner, or any combination), it builds a meal plan from recipes. It prefers recipes that share ingredients across days so that less food is wasted, and it uses leftovers on the following day. When the user's Mealie library can't fill the plan well, it finds real recipes on the web, and the user approves or denies each one before it is imported into Mealie. The app never invents recipes. Every recipe in a plan is either already in Mealie or was imported from a real web page.

## Users

- **Phase 1:** a single user (the owner), running the app alongside their own Mealie instance and using it through a web browser.
- **Later:** shared with other people. Each person runs their own copy (a Docker container) against their own Mealie instance. It is self-hosted with one user per instance, not a hosted service, and has no user accounts.

Typical use: once a week, the user opens the web UI, picks the days, the number of people and the meal slots, generates a plan, reviews it, approves or denies any suggested web recipes, and saves the plan to Mealie.

## Stack

- Python 3.12
- FastAPI web app; server-rendered Jinja2 templates with HTMX (no JavaScript build step)
- SQLite for settings and app state, via SQLAlchemy with Alembic migrations
- httpx for calls to the Mealie API
- Official provider SDKs: `anthropic`, `openai`, `google-genai`
- Tests: pytest; Playwright for browser tests
- Shipped as a Docker image, with a `docker-compose.yml` example that runs it next to Mealie
- Ruled out: nothing specific; no JavaScript SPA framework is needed

## Features

### 1. Mealie connection

The user enters their Mealie base URL and API key in the web UI. The app checks the connection and saves the settings.

**How you'd know it works:**
- Entering `https://mealie.example.com` and a valid API key, then pressing "Test connection" → shows "Connected" with the Mealie version and the number of recipes in the library. (assumed)
- An invalid key → shows "Mealie rejected the API key (401)", and the settings are not saved. (assumed)
- An unreachable URL → shows "Could not reach Mealie at <url>". (assumed)

### 2. LLM provider accounts

AI is **optional**. Planning from the Mealie library works with no LLM. An LLM is used only for web recipe discovery (feature 6). The user links Anthropic, OpenAI (ChatGPT) or Google (Gemini) by entering an API key; OAuth and consumer subscriptions are not supported. The user picks which linked provider is active. Each provider has a default model that supports that provider's web-search tool, shown in an editable text field. The defaults are fixed in configuration when the app is built (assumed: a current Claude Sonnet, a current GPT model, a current Gemini Flash).

**How you'd know it works:**
- Adding an Anthropic API key and pressing "Test" → the app makes one small request to the provider and shows "Valid". An invalid key → shows "Anthropic rejected the API key".
- Changing the OpenAI model to `gpt-x` and saving → later web searches with OpenAI use `gpt-x`.
- Linking two providers and making Gemini active → web discovery uses Gemini.
- With no provider linked, plan generation still works from the library. Web recipe discovery is turned off, and the UI says "Link an AI provider to find recipes on the web".

### 3. Plan configuration

The user chooses:
- the start date (assumed: defaults to tomorrow) and the number of days (X, 1–14; assumed range)
- the number of people eating (1–12; assumed range)
- the meal slots to plan: any non-empty combination of breakfast, lunch and dinner
- where leftovers go: **next day's lunch**, **same meal next day**, or **don't use leftovers**. "Next day's lunch" is offered only when lunch is one of the chosen slots.

Any recipe can fill any slot. The app does not use meal types or tags.

**How you'd know it works:**
- Example: `days=5, start=2026-12-01, people=2, meals=[dinner]` → 5 dinner slots, `2026-12-01` to `2026-12-05`.
- Example: `days=3, people=4, meals=[breakfast, dinner]` → 6 slots.
- Example: `meals=[]` → the form refuses with `Choose at least one meal`.
- Dinner only, and the user tries to pick "next day's lunch" → that option is disabled.

### 4. Plan generation with shared ingredients

The app fills each slot with a recipe. Where it has a choice, it **minimises the number of distinct ingredients to buy** across the whole plan. (The original notes said "maximise waste"; this is read as minimise.)

- Ingredients are compared by Mealie's parsed food name (case-insensitive). Recipes whose ingredients aren't parsed are compared on the ingredient's text with quantities and units removed. (assumed)
- Staples are not counted. The default list is salt, pepper, black pepper, olive oil, vegetable oil, water, and the user can edit it in settings. (assumed default list)
- The variety rule (feature 12) is always applied: within a plan, a recipe is cooked again only once at least N days have passed (never twice when N = 0); leftover slots are not repeats. Ingredient overlap is optimised only among the recipes that pass it.
- Ties are broken at random, using a seed so the result can be repeated in tests. (assumed)
- Planning works without an LLM.

**How you'd know it works:**
- Example library (no staples):
  ```
  A "Chicken stir-fry":  chicken, peppers, rice, soy sauce
  B "Chicken fajitas":   chicken, peppers, tortillas, onion
  C "Beef lasagne":      beef mince, pasta sheets, tomato, cheese
  D "Pepper fried rice": rice, peppers, egg, soy sauce
  ```

  2 dinners, 2 people, no leftovers → the plan is A + D or A + B (5 distinct ingredients), never anything with C (8 distinct). A + D and A + B tie at 5; the seed decides between them.
- 3 dinners from the same library → A, B and D (7 distinct), not any set that includes C.
- Example: `salt` in every recipe → it is not counted and does not affect the choice.

### 5. Leftovers

Leftover portions = recipe servings − people eating. Leftovers go where the plan's leftover setting says. Each leftover slot uses as many portions as there are people. Leftovers are used at most 1 day after cooking, and any portions left after that are dropped. A recipe with no servings value in Mealie is treated as serving exactly the number of people, so it leaves no leftovers. (assumed)

**How you'd know it works:**
- Example: `people=2, leftovers=next_day_lunch, meals=[lunch, dinner]`, Monday dinner `servings=4` → Tuesday lunch is "Leftovers: <Monday dinner>".
- Example: `people=2, leftovers=same_meal, meals=[dinner]`, Monday dinner `servings=4` → Tuesday dinner is leftovers, and Wednesday dinner is a new recipe.
- Example: `people=2, leftovers=same_meal`, Monday dinner `servings=6` → Tuesday dinner is leftovers. The other 2 portions are dropped (not used on Wednesday).
- Example: `leftovers=none` → every slot gets its own recipe.
- Example: `people=4`, recipe `servings=2` → no leftovers. (assumed: scaling a recipe up is out of scope; the plan shows the recipe with a "serves 2, cooking for 4" note.)

### 6. Web recipe suggestions

Every generated plan also suggests some web recipes that share ingredients with the plan, even when the library could fill every slot. The number of suggestions is set in settings: 0–10, default 3. Setting it to 0 turns off suggestions for slots the library can already fill. The app asks the active LLM, using that provider's web-search tool, for URLs of real recipe pages that use ingredients already in the plan. The LLM only returns URLs. The app then fetches each page and has Mealie parse it (Mealie's create-from-URL scraper) to check that it is a real recipe, and proposes the ones that pass. The app also searches the web when a slot can't be filled from the library without repeating a recipe. A suggestion that would lower the plan's distinct-ingredient count is shown as a swap for a specific slot. (assumed) Needs a linked LLM provider. Without one, the plan is made from the library only.

**How you'd know it works** (in tests, the LLM and the web pages are mocked):
- The plan uses chicken, peppers and rice; the mocked LLM returns 3 URLs whose pages are valid recipes → 3 suggestions appear in the review queue, each with its title, site and ingredients.
- Example: the mocked LLM returns `https://example.com/about`, a page with no recipe (Mealie can't parse it) → that URL is dropped and is not shown.
- Example: the mocked LLM returns `https://www.allrecipes.com/recipe/1` while `allrecipes.com` is denied → it is dropped before it is fetched.
- A library of 2 recipes and a 4-dinner plan with no leftovers → the 2 empty slots are filled from web suggestions. If none are approved, those slots show "No recipe — find more or leave empty".

### 7. Import approval

Each proposed web recipe goes into a review queue. The app previews it with Mealie's test-scrape endpoint, which parses the page without saving anything. The queue shows the recipe's title, source site, URL, servings, ingredients, and the plan slot it would fill or replace.
- **Approve:** the app imports the recipe into Mealie with Mealie's create-from-URL endpoint, and it becomes available to the plan.
- **Deny:** the recipe is not imported, and the app remembers its URL so it is never suggested again. (assumed: the user can clear denied URLs in settings.)

**How you'd know it works:**
- Approving a proposed recipe from `bbcgoodfood.com` → the recipe appears in Mealie with its original URL as the source, and the plan uses it in the slot it was proposed for.
- Denying it → it is not in Mealie, the slot keeps its library recipe (or stays empty), and the same URL is never proposed again.
- A recipe is in the review queue → nothing about it has been written to Mealie.

### 8. Site allow and deny lists

In settings, the user keeps two lists of domains:
- **Always allow:** recipes from these domains skip the review queue and are imported straight away when they are suggested.
- **Always deny:** these domains are never suggested. URLs from them are dropped before they are fetched.

An entry matches its domain and every subdomain: `bbcgoodfood.com` matches `www.bbcgoodfood.com`. (assumed) A domain can be on only one list at a time; adding it to one removes it from the other. (assumed) Sites on neither list go through the review queue.

**How you'd know it works:**
- `allrecipes.com` on the deny list → a suggested `https://www.allrecipes.com/recipe/123` is never fetched or shown.
- `bbcgoodfood.com` on the allow list → a suggested recipe from that site is in Mealie immediately and does not appear in the review queue.
- `example-recipes.net` on neither list → the recipe appears in the review queue.
- Adding `bbcgoodfood.com` to the deny list while it is on the allow list → it moves to the deny list.

### 9. Never invent recipes

Every recipe in a plan is either already in Mealie or imported from a real web page that the app fetched. The app (and any LLM it uses) never generates a recipe's ingredients or method.

**How you'd know it works:**
- Example: every recipe in a generated plan has a Mealie `id`, and every imported recipe has an `orgURL` (its source URL) that the app fetched successfully.
- Example: the mocked LLM's reply includes recipe text but no URL → nothing is added to the queue or to Mealie.
- Example: the test-scrape preview of a URL fails → the URL is dropped. The app does not build a recipe from the LLM's description.

### 10. Save the plan to Mealie

The user reviews the generated plan and can change it before saving: swap a slot for another library recipe or an approved suggestion, regenerate, or clear a slot. (assumed) Saving writes two things to Mealie, using the Mealie v2 household API:
1. A meal-plan entry for each date and slot that has a recipe, with Mealie's entry type set to breakfast, lunch or dinner. A leftover slot becomes a note entry titled "Leftovers: <recipe name>".
2. A new Mealie shopping list named "Mealie Manager <start date>–<end date>", holding the ingredients of each cooked recipe (not leftover slots), added with Mealie's add-recipe-to-list feature so that Mealie merges duplicates.

**How you'd know it works:**
- Example: saving a 5-dinner plan from `2026-12-01` with `leftovers=none` → 5 entries with `entryType=dinner` in Mealie on `2026-12-01` to `2026-12-05`, and a shopping list `Mealie Manager 2026-12-01–2026-12-05` with the ingredients of all 5 recipes.
- 2 people, Monday dinner serves 4, "same meal next day" → Tuesday's entry is a note "Leftovers: <recipe>", and that recipe's ingredients are on the shopping list once.
- Mealie returns an error part-way through saving → the UI shows which entries were saved and which failed. (assumed: no automatic rollback.)

### 11. Admin password

On first run, the app asks the user to set an admin password. After that, every page and API route except login needs a logged-in session.

**How you'd know it works:**
- First visit to a new install → the "Set admin password" page.
- Wrong password → "Incorrect password", and the user is not logged in.
- Requesting `/settings` without a session → redirect to `/login`.
- Logging out → the next page request redirects to `/login`.

### 12. Variety: no-repeat window

A setting, **No repeat within (days)**: a whole number from 0 to 365, default `14`. Weeks are entered as multiples of 7. A recipe can be cooked on a given day only if at least N days have passed since it was last cooked, whether that cook was in Mealie's meal-plan history or earlier in the same plan.

- History comes from **Mealie's meal-plan entries**, read through the API for the window's days before the start date. This includes meals the user planned by hand in Mealie.
- Only entries linked to a recipe count. Note entries, including "Leftovers: …" notes, do not.
- Leftover slots in the plan are not repeats.
- This is a **hard rule**: it is never broken. If the library can't fill a slot without breaking it, the slot is filled from web suggestions (feature 6). If nothing is approved, the slot shows "No recipe — find more or leave empty".
- `0` turns off the history check. A recipe is still never cooked twice in one plan.
- Web suggestions whose URL matches a recipe already in Mealie (same `orgURL`) follow the same rule. (assumed)

**How you'd know it works:**
- Example: `no_repeat_days=14`, plan starting `2026-12-15`, Mealie has "Chicken stir-fry" planned on `2026-12-05` → "Chicken stir-fry" is not in the plan.
- Example: `no_repeat_days=14`, the same stir-fry was last planned on `2026-11-30` (15 days before) → it can be planned.
- Example: `no_repeat_days=7`, a 14-day dinner plan → no recipe is cooked twice within any 7 days; a recipe cooked on day 1 can be cooked again on day 8 at the earliest.
- Example: `no_repeat_days=0`, a 5-dinner plan → still 5 different recipes (leftover slots aside).
- Example: a library of 3 recipes, all planned in Mealie in the last 14 days, and `no_repeat_days=14` with no LLM linked → every slot shows "No recipe — find more or leave empty". The app never repeats a recipe to fill a slot.
- Example: Mealie has a note entry `Leftovers: Beef lasagne` on `2026-12-10` → "Beef lasagne" is not blocked by that note.
- Example: setting `no_repeat_days=400` → refused with `Must be between 0 and 365`.

## Non-functional Requirements

- Supports Mealie **v2.x and later** only. Mealie v1 is not supported.
- Mealie and LLM API keys are encrypted at rest with a key from the `MEALIE_MANAGER_SECRET_KEY` environment variable. They are never shown in full again after they are saved; the UI shows only the last 4 characters. (assumed)
- The admin password is stored only as a slow hash (argon2 or bcrypt).
- Works in current desktop and mobile browsers (latest Chrome, Firefox and Safari). (assumed)
- Plan generation from the library, for a 7-day, 3-meal plan with 500 recipes in the library, finishes in under 10 seconds, not counting web search. (assumed)
- Runs as one Docker container. All state is in one SQLite file on a mounted volume.

## Delivery Milestones

1. **Library planner:** features 1, 3, 4, 5, 9, 10, 11, 12. Connect to Mealie, generate a varied plan with shared ingredients and leftovers from the existing library, and save it to Mealie with a shopping list. Usable on its own, with no AI.
2. **Web suggestions:** features 2, 6, 7, 8. Link an LLM, get web recipe suggestions, review and import them, and manage the site allow and deny lists.

## Out of Scope

- Inventing or generating recipes with AI, or having an LLM rewrite a recipe's ingredients or method.
- User accounts or multiple users per instance; a hosted or multi-tenant service.
- Mealie v1.
- Replacing Mealie's own UI for editing recipes.
- Scaling recipe quantities to the number of people. (assumed)
- Dietary restrictions and allergies; calorie or protein targets and counting. (assumed)
- Pantry or stock tracking, i.e. knowing what's already in the fridge. (assumed)
- Meal types or tags: any recipe can fill any slot.
- Signing in to LLM providers with OAuth or a consumer ChatGPT, Claude or Gemini subscription; only API keys are supported.
- Mobile apps.

## Environment

- **To run:** a Mealie v2 instance (base URL + API key), entered in the UI. `MEALIE_MANAGER_SECRET_KEY` (env var) for encrypting stored keys. Optional API keys for Anthropic, OpenAI and Gemini, entered in the UI.
- **CI:** runs a pinned Mealie v2 Docker image as a service container. The tests create its admin user and API token. The LLM providers and the web pages are mocked; CI uses no real LLM keys and makes no outbound web requests. (assumed)
- **Optional live smoke test:** run by hand with the real provider keys from local env vars (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`). Not run in CI. (assumed)
