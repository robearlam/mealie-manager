# Change Intake — Increment 3

PRD: factory/prds/003-mealie-manager-fixes.md
Date: 2026-12-01

## Summary

A fixes-from-first-real-use change. Settings: testing a Mealie connection or AI provider keeps what was typed; a saved Mealie connection and a saved AI provider show as summary cards with Remove; only one AI provider can be linked, picked from a list, with no model field (the app picks a light model from a build-time preference list by checking the key's available models). Planning: recipes get a meal fit (from Mealie tags, then AI classification, else fits everything) so desserts, sauces and sides don't fill slots; the planner now maximises ingredient reuse (perishables weighted 2, AI canonical names used for matching) instead of minimising distinct ingredients; Regenerate prefers recipes not in the plan being replaced; web-suggestion swaps follow the reuse score; Anthropic web search uses the chosen model and a 404 gives a clear message. The app now stores AI classification labels (recipe meal fit, ingredient canonical name and perishable flag) and the chosen model. Planning with no AI provider keeps working as today. A new Alembic revision adds classification tables and drops the active-provider and model columns.

## Behaviour Changes

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| C1: "after a test, the URL, provider and API key fields still hold exactly what the user typed, whatever the result" (Mealie "Test connection" and AI "Test"). | AT-001 (`test_f01_test_connection_shows_version_and_recipe_count`, `test_f01_unreachable_url_is_reported`); AT-009 (`test_f02_valid_key_shows_valid`, `test_f02_invalid_key_is_rejected`). None asserts the field is emptied, so none is contradicted. They are listed because the PRD names them. | New tests: fields keep typed values after Connected, 401, unreachable, Valid and rejected; the key is not in the page HTML. The existing messages stay. |
| C2: "once a connection is saved, the form is replaced by a summary card: the Mealie URL, the key as `••••` + last 4, and a **Remove** button." Today it is a form plus "Saved key: ••••wxyz". | AT-001 (all three tests). Read in full: none asserts the saved form or the "Saved key" text, and the invalid-key test still holds because the form stays and nothing is saved. The "Saved key" text is asserted only by integration tests (`tests/integration/test_settings_routes.py`), which are not registry tests. | New tests: the card shows URL, `••••wxyz` and Remove with no inputs; Remove deletes the URL and key and returns the empty form; plan pages then behave as with no Mealie. |
| C3: "Several can be linked, and one is made 'Active'" becomes "one 'Add AI provider' form ... No other provider can be added while one is linked. ... 'Make active' and the idea of an active provider go away." Also "There is no model field". | AT-009 `test_f02_edited_model_is_used_for_searches` (PRD: removed). AT-009 `test_f02_active_provider_is_the_one_used` (PRD: removed, replaced by the Gemini example). | Gemini linked, so web discovery and classification use Gemini. The one-provider card ("Anthropic · ••••1234 · Remove"), with no form to add another. Remove returns the add form and the "Link an AI provider to find recipes on the web" notice. No model field. The N1 model-choice examples. |
| C4: "Today: any recipe can fill any slot ... New: A cooked slot can only be filled by a recipe whose meal fit includes that slot's meal." | AT-002. The PRD says it is unchanged. Its tests use untagged recipes and no AI, so every recipe still fits every meal, and none is contradicted. Listed because the PRD names it. | New tests: AI says Chocolate mousse is not a meal; `Not a meal` tag with no AI; Mealie `Breakfast` tag beats an AI "dinner"; no eligible dinner recipe gives "No recipe — find more or leave empty". |
| C5: "The planner **maximises reuse** ... The number of distinct ingredients no longer matters." Replaces "minimises the number of distinct ingredients". Also changes the tie rule: A + D now beats A + B. | AT-003. I checked it against the reuse rule. 2 dinners: A+D scores 3 and A+B scores 2, so A+D always wins, which sits inside the test's allowed set. 3 dinners: A+B+D scores 5 and wins. Staples: unchanged. So the assertions hold. The AT-003 title in `acceptance.toml` ("plans minimise distinct ingredients") and the docstrings in `test_f04_two_dinners_choose_overlapping_recipes` and `test_f04_three_dinners_choose_a_b_and_d` (they quote distinct counts and a tie) become wrong. | Titles and docstrings reworded to reuse. New tests: the C5 reuse examples with and without AI, canonical-name matching for E and F, and X+Y over P+Q. |
| C5b: "a suggestion is placed as a swap for the slot where replacing the recipe gives the highest reuse score ... if that score is strictly higher than the current plan's" replaces "lowers the plan's distinct-ingredient count". With AI linked, the summary bar, chips and card text compare by canonical name. | AT-010, AT-015, AT-016, AT-018. The PRD says their existing examples are unchanged. I checked AT-018's three swap, none and fill examples against the reuse rule and they hold. | New tests: A+C with suggestion S gives a swap for C and `−3 ingredients to buy`; with AI, chip `chicken breast ×2`. |
| C6: "Regenerate draws a new seed, but the seed only breaks ties" becomes "Regenerate plans again, using the recipes cooked in the current plan only where nothing else can fill a slot". | None in the acceptance registry. Regenerate is covered only by integration tests (`test_plan_editing.py`, `test_plan_discovery_routes.py`, `test_plan_routes.py`), which are not superseded through this table. | New acceptance tests: 6 recipes give the other 3; 4 recipes give the 4th plus 2 of the old; 3 recipes may repeat. |
| C7: "Today: web search with Anthropic shows 'Anthropic returned an error (404)'" becomes the model chosen by the app, and a 404 becomes "<Provider> doesn't offer the model Mealie Manager uses (<model>)". | AT-010. No existing test asserts the 404 text. The generic "<Provider> returned an error (<status>)" text is asserted for other statuses only in integration and unit tests. | New tests: a mocked Anthropic accepts the N1 model and suggestions appear; a mocked 404 shows the message and the plan still shows from the library. |
| C8: amends "never stores LLM text other than URLs" to also allow classification labels and the chosen model. | AT-013 (`test_f09_reply_text_without_a_url_adds_nothing`, `test_f09_failed_preview_drops_the_url`). Both still hold, because recipe text is still discarded. Listed because the PRD names F09. | New test: a classifier reply that includes recipe text stores only the labels. |

Superseding is expected only for the two AT-009 tests named in the C3 row. Everything else in this table is listed so that titles and docstrings can be reworded, or so that a test can be adjusted if the delivering task finds a contradiction I did not. In that case it must be reported, not silently edited.

## New Behaviour

1. **N1, light model per provider.**
   - A per-provider ordered preference list in configuration (2 to 4 entries, lightest first, all with web search).
   - Test and Save list the key's available models and pick the first preferred one. Save stores it.
   - The success status names the model. Nothing available gives "None of the models Mealie Manager uses are available to this <Provider> key", and Save stores nothing.
   - Settings never show a model field.
   - Needs a provider "list models" call on each adapter, and the fakes must offer a models list.
2. **N2, AI classification.**
   - Recipe meal fit and ingredient canonical name plus perishable flag. Requests are batched (50 recipes or 200 ingredient keys). Results are cached in the database. Recipes are re-classified when Mealie's updated time changes. Parsing is strict and only labels are kept.
   - Runs on generate and regenerate, and on web suggestions before placement. A suggestion that is not a meal, or fits no planned meal, is dropped.
   - A failure still produces a plan and shows "Couldn't classify some recipes with <Provider>; they can fill any meal for now."
   - Removing the provider keeps the cache but it is unused until a provider is linked again.
   - Needs a new classifier port beside `RecipeUrlFinder` in the LLM adapter layer, a `FakeClassifier` or an extension of `FakeUrlFinder`, and a classifier-specific Mealie `updated` time on the recipe cache.
3. **Meal fit.**
   - Taken from Mealie tags or categories (`Breakfast`, `Lunch`, `Dinner`, `Not a meal`, case-insensitive; `Not a meal` wins), then the AI classification, else every meal.
   - It also applies to manual swap choices ("not offered as a manual swap").
   - The Mealie client and recipe cache must now carry tags and categories.
4. **Reuse planner.**
   - Score the sum of (k − 1) × weight over non-staple ingredients, with weight 2 for perishable and 1 otherwise.
   - Objective order: empties, then (Regenerate only) recipes reused from the replaced plan, then reuse, then seed.
   - Canonical-name matching when classified. Staples match on key or canonical name.
5. **Settings UI.**
   - A Mealie summary card. An "Add AI provider" form with a picker, key, Test and Save, and no model field. A provider card with Remove.
   - A saved-connection "Test connection" button (assumed in the PRD).
   - Responses to Test replace only the status line.
6. **Data.**
   - A new Alembic revision: classification tables for recipes and ingredients; drop `app_settings.active_provider` and `llm_providers.model`; a stored chosen model per provider.
   - Existing data migration: keep the active provider and delete the other stored provider keys. Pick its model on first use after the upgrade.
7. **Plan page notice** for classification failure, and the "doesn't offer the model" message.

## Conflicts

Each is resolved by keeping the existing behaviour. None is turned into a Behaviour Change.

1. **"Valid" versus "Valid — using <model>".**
   - AT-009 `test_f02_valid_key_shows_valid` asserts `provider-anthropic-status` equals exactly `Valid`, and the PRD lists that example as unchanged.
   - N1 (assumed wording) says the success status names the model.
   - Chosen: the status element keeps the text `Valid`. The chosen model is shown in a separate element (for example `provider-model`) in the Test response and on the provider card.
2. **Routes and test ids in the unchanged AT-009 tests.**
   - They post to `/settings/providers/anthropic/test` with `api_key` (and an ignored `model`) and read `provider-anthropic-status`.
   - The PRD's single picker form and its "Breaking changes to the settings routes and forms are allowed" would otherwise break them.
   - Chosen: keep `/settings/providers/<provider>`, `/settings/providers/<provider>/test`, the testid `provider-<provider>-status` and the `••••abcd` mask. Extra form fields are ignored. The picker form submits to those routes. Same for `/settings/mealie`, `/settings/mealie/test` and `mealie-status`. A new route may be added, but the old ones must keep working.
3. **Typed key retained versus "key never sent back in the page HTML".**
   - A full-page (non-HTMX) response cannot hold the typed key without writing it into the HTML.
   - Chosen: only the HTMX Test response keeps the typed values, by replacing just the status line. The key is never echoed. A non-JS full-page Test still re-renders with the key empty. The URL and provider may be echoed.
4. **Leftover slots versus meal fit.**
   - ADR-006 lets any cooked meal, including breakfast, feed next-day lunch. C4 limits only "a cooked slot".
   - Chosen: meal fit applies to cooked slots only. A leftover slot is filled by the source recipe regardless of the target meal, as today.
5. **Binding ADRs that the PRD overrides.**
   - ADR-006 Objective says "Minimise ... distinct ingredient keys" and its slot search. ADR-004 has `active_provider` and `llm_providers.model`. ADR-007 has "editable per provider in the UI" default models, an "active LLM", and "never stored". ADR-010 compares ingredient keys.
   - The PRD changes these explicitly in C3, C5, C5b and C8. They need ADR amendments in the architecture phase. They are not conflicts in behaviour, only in recorded decisions.
6. **Swap rule and the "extra option" placement.**
   - C5b changes swaps to follow reuse, but says nothing about a suggestion that fits no slot's meal or gives no reuse gain.
   - Chosen: keep today's three placements. A suggestion that neither fills an empty slot nor strictly raises the reuse score is an "extra option" (`none`) with `no change to the shopping list`. AT-018 test 3 depends on this.
7. **Two earlier fixes PRDs in `factory/prds/`.** `mealie-manager-fixes-01.md` sits beside `003-mealie-manager-fixes.md`. I took 003 as the change PRD (the newest, as instructed) and did not use the other.

## Assumptions

- The PRD's own `(assumed)` items hold: the test response replaces only the status line, saved cards have a "Test connection" button, and Mealie categories count like tags. The wording of the N1 and N2 messages, 2 to 4 preferred models, batches of 50 and 200, and the perishable definition are as the PRD states. A removed provider's cache is kept but unused. Settings can't be edited in place.
- Acceptance tests that call `link_provider` (AT-009, AT-010, AT-011, AT-012, AT-013, AT-015, AT-018) run through `tests/acceptance/helpers.py`. Its `model` argument and its `active` POST to `/settings/providers/active` go away with C3. I read this as test support, not a contract, so the helper is updated while those tests' assertions stay as they are. The `active-provider` testid is removed with it.
- Fake providers (`FakeUrlFinder` and a classifier fake) offer by default a models list that includes the first preferred model, so existing tests link a provider without setting one up.
- With no AI provider, every ingredient has weight 1 and every recipe without tags fits every meal. This is also true in all existing acceptance tests, whose libraries are untagged.
- "Existing data" is a single-user SQLite file, so deleting the non-active provider keys is acceptable. It is stated in the PRD.
- A recipe's change time comes from Mealie's `updated` time. The recipe cache is already refreshed from Mealie's list on every plan.
- The seed still breaks ties after reuse. Regenerate may still draw a new seed.
- Integration and unit tests (settings routes, provider routes, regenerate, LLM adapters, planner) will need updates for the new behaviour. They are not registry tests, so they are changed freely by the delivering tasks.

## Risks

- **Helper-driven breakage.** Seven acceptance files depend on `link_provider`. Changing the helper wrongly would fail many tests at once for reasons unrelated to their assertions. Update it first, keeping its call signature compatible where possible.
- **Planner search rewrite.** ADR-006's branch-and-bound prunes on (empties, distinct). Reuse is not monotone in the same way, because adding a recipe can raise the score, so the bound and the 500-recipe, 5 s performance test need new design. Regenerate adds a priority between empties and reuse.
- **Classification adds LLM calls on the plan path.** Latency, timeouts and cost on first run (one batch per 50 recipes). A failure must never block planning. Cached results must not be re-requested, and an `updated` change must trigger exactly one re-classification.
- **Fakes and mocks.** A reply that contains recipe text must store labels only (C8, AT-013). Strict parsing and treating malformed entries as unclassified need unit tests with hostile replies.
- **Preference lists** are only confirmed by the manual live smoke test. A wrong or retired model name fails only in real use, which is how the first 404 happened. The 404 message mitigates it, but "remove and re-add" is the only recovery.
- **Matching by canonical name** mixes classified and unclassified keys inside one plan. The summary bar, chips, swap scoring and planner must use the same matching function (ADR-010 says figures come from `domain/insights.py`), or the figures will disagree with the plan.
- **Migration** drops columns and deletes stored keys. It needs a tested upgrade path from the current schema, and the first-use model pick after the upgrade needs a live network call that may fail. The failure path must leave the plan page working.
- **Test-id and route stability.** Rebuilding the settings sections risks changing `data-testid`s that the existing tests and the design standard list. Keep them (see Conflicts 2).
- **Tags are case-insensitive and may be Mealie categories or tags.** The Mealie client and `FakeMealie` currently may not model either. Contract tests (skipped without `MEALIE_TEST_URL`) can't catch a mismatch with real Mealie data.
- **Destructive Remove.** Resolved at the checkpoint (human decision): Remove on both the Mealie card and the provider card first asks for confirmation ("Remove this Mealie connection?" / "Remove <Provider>?", with Remove and Cancel). Cancel changes nothing. The PRD (C2, C3) is amended with examples, which need acceptance tests. Stored plans and the suggestion queue are kept on Remove.
