# Change PRD — Mealie Manager: Fixes from first real use

## Goal

Fix the problems found the first time the owner used Mealie Manager against their real Mealie library:

- The settings forms lose the API key when it's tested.
- A saved connection and a saved provider still show the empty "add" form.
- Plans put a dessert at dinner and sauces or sides in other slots, and the chosen recipes don't share ingredients.
- Anthropic web search fails with a 404.
- Regenerate gives back the same plan.
- Linking an AI provider makes the user type a model name.

After this change:

- Connecting Mealie and an AI provider is a one-time, obvious step.
- The linked AI provider classifies recipes by meal and ingredients by perishability.
- Plans are made of real meals that reuse ingredients, perishable ones especially.
- Regenerate gives a different plan.
- Web search works with a light model the app chooses.

Planning still works with no AI provider linked, as it does today.

## Changes to Existing Features

### C1. Testing a connection or provider keeps what was typed (F01, F02 — AT-001, AT-009)

- **Today:** pressing "Test connection" (Mealie) or "Test" (AI provider) re-renders the form with the API key field empty, so the key the user just typed is lost.
- **New:** after a test, the URL, provider and API key fields still hold exactly what the user typed, whatever the result. The key is still never sent back to the browser in the page HTML (assumed: the test response replaces only the status line, so the typed values stay in the browser's fields).
- **Example:** typing `https://mealie.example.com` and a key ending `wxyz`, then pressing "Test connection" → "Connected" with the version and recipe count, and both fields still hold the typed values. Pressing "Save" then saves them without retyping.
- **Example:** testing a bad Anthropic key → "Anthropic rejected the API key", and the key field still holds the bad key so it can be corrected.
- The existing messages are unchanged: "Connected …", "Mealie rejected the API key (401)", "Could not reach Mealie at <url>", "Valid", "<Provider> rejected the API key".

### C2. A saved Mealie connection is shown as a summary card (F01 — AT-001)

- **Today:** after saving, the settings page still shows the URL and API key form, with "Saved key: ••••wxyz" under it.
- **New:** once a connection is saved, the form is replaced by a summary card: the Mealie URL, the key as `••••` + last 4, and a **Remove** button. (assumed: the card also has a "Test connection" button that checks the saved connection.) Pressing Remove first asks "Remove this Mealie connection?" with **Remove** and **Cancel**; Cancel changes nothing. Confirming deletes the saved URL and key and shows the empty add form again.
- **Example:** save `https://mealie.example.com` with a key ending `wxyz` → the section shows `https://mealie.example.com`, `••••wxyz` and "Remove", with no input fields. Press Remove → "Remove this Mealie connection?"; Cancel → the card is unchanged; Remove → the empty URL and key form returns, and the plan pages behave as they do today when Mealie isn't configured. (assumed)
- AT-001's invalid-key example still holds: an invalid key shows the error, nothing is saved, and the form (not a card) stays.

### C3. One AI provider at a time, chosen from a list, with no model field (F02 — AT-009)

- **Today:** Anthropic, OpenAI and Gemini each have their own form with an API key and an editable model field. Several can be linked, and one is made "Active".
- **New:** the AI section shows one "Add AI provider" form: a provider picker (Anthropic, OpenAI, Google Gemini), an API key field, and Test and Save buttons. There is no model field; the app chooses the model (N1). Once saved, the form is replaced by a summary card showing the provider name, the key as `••••` + last 4, and **Remove**. No other provider can be added while one is linked. Pressing Remove first asks "Remove <Provider>?" with **Remove** and **Cancel**; Cancel changes nothing. Confirming unlinks it and shows the add form again. "Make active" and the idea of an active provider go away.
- **Example:** pick Anthropic, enter a key ending `1234`, Save → card "Anthropic · ••••1234 · Remove", and there is no form to add OpenAI. Press Remove, then Cancel → the card is unchanged. Press Remove, then confirm → the add form returns, and the plan page shows "Link an AI provider to find recipes on the web".
- **Example:** with Gemini linked, web discovery and classification (N2) use Gemini.
- **Removed AT-009 examples:**
  - "Changing the OpenAI model to `gpt-x` and saving → later web searches with OpenAI use `gpt-x`."
  - "Linking two providers and making Gemini active → web discovery uses Gemini." The second is replaced by the Gemini example above.
- **Unchanged AT-009 examples:** a valid key shows "Valid", an invalid key is rejected, the saved key is masked, and with no provider linked planning still works and the notice is shown.

### C4. Only recipes that suit the meal fill a slot (F03 — AT-002; amends "Any recipe can fill any slot")

- **Today:** any recipe can fill any slot. The app ignores Mealie categories and tags, and the PRD lists meal types as out of scope.
- **New:** each recipe has a **meal fit**: the set of meals it suits, a subset of {breakfast, lunch, dinner}. An empty set means "not a meal" (dessert, sauce, side, drink, component). A cooked slot can only be filled by a recipe whose meal fit includes that slot's meal. Meal fit comes from, in order of precedence:
  1. **Mealie tags on the recipe:** `Breakfast`, `Lunch`, `Dinner`, `Not a meal` (case-insensitive). If the recipe has any of these tags, they alone decide its meal fit. `Not a meal` wins over the others. (assumed: Mealie categories with the same names count the same as tags.)
  2. **The AI classification (N2)**, when a provider is linked.
  3. **Otherwise** the recipe fits every meal, as today.
- With no AI provider and no such tags, planning behaves exactly as it does today, so AT-002 is unchanged.
- **Example:** with an AI provider linked whose classification says "Chocolate mousse" is not a meal and "Chicken stir-fry" suits lunch and dinner → a 3-dinner plan never contains Chocolate mousse.
- **Example:** "Garlic sauce" tagged `Not a meal` in Mealie, no AI provider → it never appears in a plan.
- **Example:** "Pancakes" is classified by the AI as dinner but tagged `Breakfast` in Mealie → it is only planned for breakfast.
- **Example:** a dinner-only plan where no eligible recipe fits dinner → the slots show "No recipe — find more or leave empty", as for any slot the library can't fill.

### C5. The planner maximises ingredient reuse, weighted towards perishables (F04 — AT-003)

- **Today:** the planner minimises the number of distinct ingredients across the plan. Five small recipes with nothing in common can beat five mains that share half their ingredients.
- **New:** the planner **maximises reuse**. For each non-staple ingredient used by `k` cooked recipes in the plan, its reuse is `(k − 1) × weight`, where the weight is 2 for a perishable ingredient and 1 otherwise. The plan's reuse score is the sum over all ingredients. The number of distinct ingredients no longer matters. The order of priorities is:
  1. fewest empty slots;
  2. (after Regenerate only, C6) fewest recipes taken from the plan being replaced;
  3. highest reuse score;
  4. ties broken by the seed, as today.
- An ingredient is perishable if the AI classification (N2) says so. With no AI provider linked, every ingredient has weight 1. Reuse is the goal with or without AI.
- **Matching:** with an AI provider linked, ingredients are compared by the **canonical name** from N2. For example, `2 chicken breasts, diced` and `chicken breast` both become `chicken breast` and count as the same ingredient. With no AI, or for keys not yet classified, they are compared as today: Mealie's parsed food name, otherwise the cleaned text.
- Staples are still not counted. A staple matches either an ingredient's key or its canonical name. Leftover slots are not cooked recipes.
- **Example** (today's library, no AI, weight 1 for everything):
  - 2 dinners → A + D (reuse 3: peppers, rice, soy sauce), beating A + B (reuse 2: chicken, peppers). **Changed:** today A + D and A + B tie and the seed decides. The existing AT-003 assertion ("A + D or A + B, never C") still holds.
  - 3 dinners → A, B and D, as today.
  - `salt` in every recipe → not counted, as today.
- **Example** (same library, AI linked, chicken and peppers perishable, rice and soy sauce not):
  - 2 dinners → A + D scores 2 + 1 + 1 = 4, and A + B scores 2 + 2 = 4. They tie, and the seed decides.
  - 3 dinners → A, B and D (8), never a set with C.
- **Example** (AI linked): recipe E lists `2 chicken breasts, diced` (unparsed) and recipe F lists `chicken breast` (unparsed); the mocked classifier maps both to `chicken breast` (perishable) → E and F share it, and E + F scores 2 for it.
- **Example:** recipes X (10 ingredients) and Y (12 ingredients) share 4 perishables, while P and Q (3 ingredients each) share nothing → a 2-dinner plan picks X + Y (reuse 8) over P + Q (reuse 0).

### C5b. Web suggestion swaps follow reuse; plan figures use canonical names (F06, Restyle F2, F3, F5 — AT-010, AT-015, AT-016, AT-018)

- **Today:** a web suggestion is placed as a **swap** for a slot when replacing that slot's recipe lowers the plan's distinct-ingredient count. The summary bar, the shared chips and the "±N ingredients to buy" card text compare ingredients by key.
- **New:** a suggestion is placed as a swap for the slot where replacing the recipe gives the highest reuse score (C5), if that score is strictly higher than the current plan's. It must also fit the slot's meal (C4). Fill placement for empty slots is unchanged. The summary bar (to buy, shared, from leftovers), the shared chips and the card's "±N ingredients to buy" / "no change to the shopping list" text keep their current meaning and wording. With an AI provider linked, they compare ingredients by canonical name (N2).
- **Example:** a plan of A (chicken, peppers, rice, soy sauce) and C (beef mince, pasta sheets, tomato, cheese), no AI. Suggestion S (rice, peppers, egg, soy sauce) → offered as a swap for C (reuse rises from 0 to 3), and its card shows `−3 ingredients to buy` (8 distinct → 5).
- **Example:** with AI linked, slot E's `2 chicken breasts, diced` and slot F's `chicken breast` show the chip `chicken breast ×2`.
- AT-015, AT-016 and AT-018's existing examples (no AI) are unchanged.

### C6. Regenerate gives a different plan (F10)

- **Today:** Regenerate draws a new seed, but the seed only breaks ties, so the planner usually returns the same plan.
- **New:** Regenerate plans again, using the recipes cooked in the current plan only where nothing else can fill a slot (priority 2 in C5). The variety rule, meal fit and leftovers apply as usual. Web suggestions are found again for the new plan, as today.
- **Example:** library of 6 dinner recipes, 3-dinner plan of A, B and D → Regenerate gives a plan made from the other 3 recipes.
- **Example:** library of 4 dinner recipes, 3-dinner plan of A, B and D → Regenerate gives a plan with the 4th recipe plus 2 of A, B and D (the slot isn't left empty).
- **Example:** library of 3 recipes → Regenerate may return the same recipes, possibly in a different order.

### C7. Anthropic web search works, and model errors are clear (F06 — AT-010)

- **Today:** web search with Anthropic shows "Anthropic returned an error (404)". (assumed cause: the hard-coded model `claude-sonnet-4-5` isn't available to the key.)
- **New:** with a valid Anthropic key, web search runs with the model the app chooses (N1) and returns suggestions. If a provider answers that the model doesn't exist (404), the plan page shows "<Provider> doesn't offer the model Mealie Manager uses (<model>)". (assumed wording)
- **Example:** a mocked Anthropic API that accepts the N1 model → web suggestions appear. A mocked 404 → the message above, and the plan is still shown from the library.

### C8. The app stores AI classifications (F09, NFR — amends "never stores LLM text other than URLs")

- **Today:** the only LLM output the app keeps is recipe URLs.
- **New:** the app also stores the classification labels from N2: each recipe's meal fit, and each ingredient key's canonical name and perishable yes/no. Canonical names are used only for matching and are never shown as recipe text. The app also stores the model chosen for the linked provider (N1). It still never stores or shows any other LLM text, and the LLM still never writes or changes a recipe's ingredients or method. Nothing classification-related is written to Mealie.

## New Features

### N1. The app chooses a light model for each provider

The user picks only the provider. The app uses a small, low-cost model that supports the provider's web-search tool, for both web search and classification (N2).

- Configuration holds an **ordered preference list** of light models for each provider, set at build time and confirmed by the live smoke test. (assumed: 2–4 entries each, lightest first, all with web-search support.)
- On **Test** and **Save**, the app reads the provider's list of models available to the key, and picks the first entry of the preference list that appears there. Save stores the chosen model with the provider. The success status names it, for example "Valid — using claude-haiku-…". (assumed wording)
- If none of the preferred models is available to the key, Test and Save show "None of the models Mealie Manager uses are available to this <Provider> key", and Save stores nothing. (assumed wording)
- If a stored model later stops working (404, see C7), removing and re-adding the provider picks again.

**How you'd know it works** (provider APIs mocked):
- The Anthropic preference list is `[m1, m2]` and the key's model list contains `m1` and `m2` → `m1` is stored and used for web search and classification.
- The key's model list contains only `m2` → `m2` is stored.
- The key's model list contains neither → the error above, and nothing is saved.
- Settings never show a model field.

### N2. AI classification of recipes and ingredients

When an AI provider is linked, generating or regenerating a plan first classifies any recipes that aren't classified yet, or that have changed in Mealie since they were classified (by Mealie's updated time), and any ingredient keys not seen before.

- **Recipe meal fit:** the LLM is given each recipe's name and ingredient lines and returns the set of meals it suits (breakfast, lunch, dinner, or none).
- **Ingredients:** the LLM is given ingredient keys. For each it returns a canonical name (the plain food, singular and lower-case, without quantity or preparation, e.g. `chicken breast`) and perishable yes/no. "Perishable" means it typically spoils within about a week once bought (fresh meat, fish, dairy, fresh vegetables, fruit and herbs). (assumed definition)
- Requests are batched. (assumed: up to 50 recipes or 200 ingredient keys per request.) Results are cached in the app's database, so later plans make no requests for recipes and ingredients already classified.
- Recipes are sent to the LLM only through the existing LLM adapter layer, and the reply is parsed strictly. Unknown or malformed entries are treated as unclassified.
- If classification fails (provider error, timeout or unparseable reply), the plan is still generated. Unclassified recipes fit every meal and unclassified ingredients have weight 1. The plan page shows "Couldn't classify some recipes with <Provider>; they can fill any meal for now." (assumed wording)
- Web suggestions (F06) are classified the same way from their test-scrape data before placement. One classified as not a meal, or not fitting any planned meal, is dropped. (assumed)
- Removing the provider keeps the cached classifications, but they are not used until a provider is linked again. (assumed)

**How you'd know it works** (the LLM is mocked in tests):
- A library of 10 recipes, none classified, provider linked → one classification request covers all 10, and a second Generate makes no classification request.
- "Chicken stir-fry" is edited in Mealie (its updated time changes) → the next Generate re-classifies only that recipe.
- The mocked classifier returns an error → the plan is generated from all recipes, and the notice above is shown.
- The mocked classifier says "Brownies" is not a meal → Brownies is never planned, and is not offered as a manual swap.
- The mocked classifier's reply includes recipe text besides the labels → only the labels are stored.

## Compatibility

- Breaking changes to the settings routes and forms are allowed. It's a single-user app with no external API clients. (assumed)
- **Existing data:**
  - A stored Mealie connection is kept and shown as a summary card.
  - Stored providers: the active provider stays linked and shows as the card, and other stored provider keys are deleted. On its first use after the upgrade, the app picks its model from the preference list (N1) and replaces the old stored model name.
  - Stored plans keep working. Regenerating an old plan uses the new rules.
- Schema changes go through a new Alembic revision: classification tables, and dropping the active-provider and model columns.

## Stack Changes

None. The existing provider SDKs are used for classification.

## Delivery Milestones

One milestone: everything above.

## Out of Scope

- Editing a saved connection or provider in place (remove and re-add instead). (assumed)
- Choosing or overriding the model.
- Linking more than one AI provider at a time.
- Writing classifications or tags to Mealie.
- A page in the app for viewing or correcting classifications (correct them with Mealie tags).
- Pairing a side dish with a main in one slot.
- Using the LLM to invent, rewrite or complete recipes.
- Scaling recipe quantities.

## Environment

None new. CI mocks the LLM for classification as it does for web search. The live smoke test (by hand, with real keys) confirms the chosen models and one classification request per provider.
