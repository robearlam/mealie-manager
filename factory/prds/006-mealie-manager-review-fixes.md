# Change PRD — Mealie Manager: Code review fixes

## Goal

A whole-repo code review on 2026-12-03 (commit e9a2c0a) found ten defects that the tests didn't catch. In most cases a fake or a test was looser than real Mealie or the real data. This change fixes all ten, and tightens the tests that let them through so they can't come back:

- web suggestion cards never show servings against a real Mealie
- the planner can miss the plan with the most reuse
- an allow-listed import can be left out of a plan that still has an empty slot
- there's no **Find more** when a plan has no suggestions
- some ingredient lines give garbage ingredient names
- the default start date is wrong when the server's time zone is far from UTC
- a key with a non-ASCII character gives an HTTP 500 error
- an import that worked can be reported as failed
- a shopping-list failure is never retried
- suggestion cards don't highlight shared ingredients when an AI provider is linked

No new features. Every item below changes existing behaviour.

## Changes to Existing Features

### C1. Suggestion cards show servings from a real Mealie preview (Fixes F07 — AT-011)

- **Today:** the review card shows "Serves N" only when Mealie's test-scrape preview has `recipeServings`. Real Mealie (v2.8) returns the schema.org shape, which has only `recipeYield` (for example `"6 servings"`). So against a real Mealie the card never shows servings, although PRD feature 7 says the queue shows them. `FakeMealie` returns `recipeServings`, so the tests pass.
- **New:** when the preview has no `recipeServings` (missing or 0), servings come from `recipeYield`: the first whole number in it. `recipeYield` may be a string or a list of strings; with a list, the first entry that holds a number is used. The first number is used whatever follows it ("12 cookies" → 12). With no number in either field, the card shows no servings line, as today. The leftovers rules that use servings keep working as today, for both an approved and an auto-imported recipe.
- **Example:** the preview is `{"name": "Beef Stew", "recipeYield": "6 servings", "recipeIngredient": [...]}` (the recorded Mealie v2.8.0 reply) → the card shows "Serves 6".
- **Example:** `"recipeYield": ["4", "4 servings"]` → "Serves 4". `"recipeYield": "Serves 4-6"` → "Serves 4". `"recipeYield": "12 cookies"` → "Serves 12". `"recipeYield": "a big pot"` → no servings line.
- **Affected tests:** AT-011 gains these examples. By default, `FakeMealie`'s test-scrape returns `recipeYield` and no `recipeServings`, like Mealie v2.8 (ADR-017's recorded reply). AT-034 is unchanged.

### C2. The planner finds the plan with the most reuse when it reports a complete search (Fixes F04/C5 — AT-024)

- **Today:** the planner can stop early with less ingredient reuse than the best plan, while recording that its search was complete. This happens when AI labels map different raw ingredient names to the same perishable canonical name (the search's upper bound is computed per recipe, but reuse is scored library-wide).
- **New:** a search the planner records as complete always returns a plan with the highest reuse score the library allows.
- **Example:** labels map `fresh d`, `fresh e` and `fresh f` to the perishable canonical names `d`, `e` and `f`; plain `d`, `e` and `f` are unlabelled. Library: r0 {b, d, fresh f}, r1 {d, fresh e}, r2 {e, f, fresh d}, r3 {d, e, fresh f}, r4 {b}. Two dinner slots, no leftovers → the plan's reuse score is 6 (today: 4).
- **Example:** on 3,000 seeded random small libraries, every plan the planner records as complete matches a brute-force best reuse score. (A unit test, not an acceptance test.)
- **Affected tests:** AT-024 gains the first example. The other AT-024 tests are unchanged.

### C3. Auto-imports fill the empty slots that are left (Fixes F08 — AT-012)

- **Today:** when an allow-listed recipe is imported and placed, leftovers are recomputed in the database. But the run's own view of which slots are still empty is not updated. The next allow-listed URL can then be aimed at a slot that has just become leftovers. It's imported into Mealie and not placed ("Imported X, but 2026-12-02 dinner has changed…"), and a slot that is really still empty stays empty.
- **New:** after each auto-import is placed, the run re-reads which slots are empty before choosing the next URL's target. An allow-listed recipe is aimed only at a slot that is empty at that moment.
- **Example:** empty library, 3 dinners from 2026-12-01, 2 people, leftovers "same meal next day", the site is on the allow list, and the LLM returns two pages that each serve 4 → the first fills 12-01 and makes 12-02 leftovers. The second fills 12-03. No "has changed" message is shown.
- **Affected tests:** AT-012 gains this example. The other AT-012 tests are unchanged.

### C4. "Find more" is shown whenever AI is on, even with no suggestions (Fixes F06 — AT-010)

- **Today:** the **Find more** button is shown only when the plan already has at least one suggestion. A plan that got none (for example, the provider was down) has no way to search again except **Regenerate**, which rebuilds the whole plan.
- **New:** **Find more** is shown on every plan while an AI provider with a model is linked, whether or not the plan has suggestions. It works as it does today.
- **Example:** Make plan while the provider fails → the plan shows "Anthropic is unavailable" (today's message), with no suggestions and a **Find more** button. Press it with the provider working again → suggestions appear.
- **Example:** no AI provider linked → no **Find more**, as today.
- **Affected tests:** AT-010 gains the first example. The other AT-010 tests are unchanged.

### C5. Ingredient lines with nested brackets or a second measure give clean names (Fixes run-fixes C1 — AT-034)

- **Today:** a bracketed note is removed only up to its first `)`, and only the first quantity and unit are removed. `1.2 kg / 2.4lb    chuck beef (, cut into 3.5 cm / 1.5" cubes (Note 1))` becomes the ingredient `/ 2.4lb chuck beef )`. It shows on cards like that and never matches other recipes.
- **New:** bracketed notes are removed whole, nested brackets included. An alternative measure written after the first one with a `/` (for example `/ 2.4lb` or `/ 1.5"`) is removed too.
- **Example:** `1.2 kg / 2.4lb    chuck beef (, cut into 3.5 cm / 1.5" cubes (Note 1))` → `chuck beef`.
- **Example:** `3 tbsp olive oil (, divided)` → `olive oil` (a staple). `1/2 tsp black pepper` → `black pepper` (a staple), as today.
- **Example:** `500 g / 1 lb chicken thighs` → `chicken thighs`. (assumed)
- **Affected tests:** AT-034 `test_f33_plain_string_lines_become_a_suggestion` checks that the card's ingredients include exactly `chuck beef`, not just that the text contains it. Its examples are otherwise unchanged.

### C6. The default start date uses the server's local date (Fixes F03 — AT-002)

- **Today:** "tomorrow" is worked out from today's date in UTC. ADR-006 says it uses the server's local time zone. In a time zone far from UTC, the form can default the start date to today.
- **New:** the default start date is tomorrow by the server's local date (the container's `TZ`). Times the app stores keep using UTC, as today.
- **Example:** `TZ=Australia/Sydney`, 2026-12-04 08:00 local (2026-12-03 21:00 UTC) → the form's start date defaults to 2026-12-05.
- **Example:** `TZ` not set (UTC) → today's behaviour.
- **Affected tests:** AT-002 gains the Sydney example. `test_f03_default_start_is_tomorrow` is unchanged.

### C7. A key with a non-ASCII character gets a readable message, not an error page (Fixes F01 and F02 — AT-001, AT-029)

- **Today:** a Mealie API key or AI provider key containing a non-ASCII character can't be sent in an HTTP header. Examples are a pasted masked key `••••abcd` or a "smart" quote. **Test connection** (Mealie) and **Check key** (OpenAI, Gemini) then fail with HTTP 500.
- **New:** a key with any non-ASCII character is refused before any request is made, with the message "The API key contains characters a key can't have. Paste the key again." This applies to the Mealie key and every AI provider key. Nothing is saved, and the form keeps what was typed (except the key, which is never echoed), as for any failed check.
- **Example:** Mealie key `••••abcd`, press **Test connection** → "The API key contains characters a key can't have. Paste the key again.", no 500, no request sent to Mealie, and the settings are not saved.
- **Example:** OpenAI key `sk-abc”def` (smart quote), press **Check key** → the same message, no dropdown, Save disabled, and no request sent to OpenAI.
- **Example:** the same check applies on **Change model** for a stored key and for Gemini and Anthropic keys. A plain ASCII bad key still shows today's "<Provider> rejected the API key" or "Mealie rejected the API key (401)".
- **Affected tests:** AT-001 and AT-029 gain these examples. Their existing tests are unchanged, as are AT-019 and AT-031.

### C8. An import that Mealie completed is not reported as failed (Fixes F07 — AT-011)

- **Today:** approving a suggestion asks Mealie to import the URL, then reads the new recipe back. Both calls are treated as one step. If the read-back fails or times out, the user sees "Could not import <title>: <error>" although the recipe now exists in Mealie. The suggestion stays pending. Approving again makes a second copy in Mealie, or fails every time if Mealie refuses the duplicate URL. For an allow-listed site, the suggestion is deleted.
- **New:** once Mealie has returned the new recipe's slug, the import counts as done and the slug is stored with the suggestion. If the read-back then fails:
  - the card says "Imported <title>, but couldn't read it back from Mealie: <error>. Approve again to finish", and the suggestion stays in the queue
  - **Approve** again only reads the recipe back by its stored slug, then places it as today. It never imports a second time.
  - for an allow-listed site, the suggestion is kept in the review queue the same way instead of being deleted
  - **Deny** on such a suggestion shows today's "Already imported, so it can't be denied" (assumed)
- **Example:** Mealie returns the slug `beef-stew` for the import, then reading `/api/recipes/beef-stew` times out → the message above, and Mealie holds one copy. Approve again → "Imported Beef Stew and added it to 2026-12-01 dinner", and Mealie still holds one copy.
- **Affected tests:** AT-011 gains this example. Its existing tests are unchanged.

### C9. Recipes that missed the shopping list are retried on the next save (Fixes F10 — AT-006)

- **Today:** if adding a recipe to the plan's shopping list fails after the list was created, the plan is saved as partial with "Shopping list failed — <error>". Saving again says "Nothing new to save — every entry is already in Mealie", and the missing recipe never reaches the list.
- **New:** the app records which of the plan's recipes have reached its shopping list. Saving again adds every cooked recipe that hasn't reached the list yet, to the same list, even when every meal-plan entry is already in Mealie. A recipe already on the list is never added twice. When all entries and all recipes are in Mealie, the plan stops being partial.
- **Example:** the first save writes all 5 entries and creates the list, but adding recipe "Chili" times out → "Saved 5 of 5 entries" with "Shopping list failed — <error>". Save again → "Chili" is added to the same list, and the result shows "Shopping list: Mealie Manager 2026-12-01–2026-12-05". The other 4 recipes are not added again.
- **Example:** save again when entries and list are both complete → "Nothing new to save — every entry is already in Mealie", as today.
- **Affected tests:** AT-006 gains the first example. `test_f10_partial_failure_reports_saved_and_failed_entries` is unchanged.

### C10. Suggestion cards highlight shared ingredients when AI labels are in use (Fixes Restyle F5 / Fixes C5b — AT-018, AT-025)

- **Today:** on a suggestion card, an ingredient the plan already uses is highlighted. With an AI provider linked, the plan's ingredients are held as canonical names, but each card ingredient is compared by its raw name. So nothing is highlighted.
- **New:** each card ingredient is compared by its canonical name, the same way the plan's reuse is worked out.
- **Example:** the plan cooks `chicken breast`. A suggestion lists `chicken breasts, diced`, which the AI labels with the canonical name `chicken breast` → that ingredient is highlighted as shared, and its other ingredients are not.
- **Example:** no AI provider → highlighting works as today, by name.
- **Affected tests:** AT-025 gains the first example. AT-018 is unchanged.

## New Features

None.

## Compatibility

- No breaking changes to routes, forms or `data-testid`s. Any new element gets its own `data-testid`.
- Data migration: new Alembic revisions only, to store an imported suggestion's slug (C8) and which recipes reached a plan's shopping list (C9). Plans saved before the upgrade have no such record. Their lists are treated as complete, so nothing is ever added twice to an old list. Only plans saved after the upgrade get the C9 retry.
- Plans made before the upgrade aren't re-planned or re-read.

## Stack Changes

None.

## Delivery Milestones

One milestone.

## Out of Scope

- An import request (not the read-back) that times out after Mealie has created the recipe. The app can't tell it apart from a failed import, so it stays as today. (assumed)
- A shopping list deleted by hand in Mealie after a save.
- Changing how reuse is weighted or which ingredients are staples.
- Unit parsing beyond the two patterns in C5 (nested brackets and a `/` alternative measure).

## Environment

- The Docker image honours `TZ`, and the `docker-compose.yml` example sets `TZ` with a comment (assumed: install `tzdata` in the image if needed).
- No new CI services. C1 is proven against the recorded Mealie v2.8.0 reply (`tests/fakes/recorded/mealie_v2_8_0_test_scrape.json`, which has `"recipeYield": "6 servings"`): its unit test asserts servings 6. Real Mealie won't scrape a local fixture page, so the contract tests can't cover it (ADR-017).
