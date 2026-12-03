# Change PRD — Mealie Manager: Web recipe feedback

## Goal

Feedback from using the review-fixes release on a real library:

- Web search suggests dishes the library already has, for example a web "Easy Chicken Fried Rice" when Mealie already holds "Chicken Fried Rice", or a "Classic Lasagna" next to the library's "Lasagne". The app treats a web recipe as already in the library only when its URL matches, so the same dish from another site gets through. The user doesn't want duplicate dishes.
- Denying a suggestion and then blocking its site takes two trips (the card, then Settings → Site lists). The same goes for approving a recipe and then allowing its site.
- Recipes the app imports into Mealie have unparsed ingredients: each line is a free-text note, with no food, unit or quantity. Mealie can parse them, but only when the user does it by hand for each recipe.

This change drops web suggestions for dishes already in the library, adds "block this site" and "allow this site" options to Deny and Approve, and has Mealie parse every recipe's ingredients when the app imports it.

## Changes to Existing Features

### C1. Web suggestions skip dishes the library already has (Changes F06 — AT-010, AT-035)

- **Today:** a web URL is dropped as "already in the library" only when its URL matches a library recipe's source URL. A recipe for the same dish from another site, or under a slightly different title, is suggested.
- **New:**
  - A web recipe is also dropped when it's the same dish as a recipe already in the library.
  - "The same dish" is decided by the active AI provider (web suggestions already need one). Each library recipe gets a short canonical dish name, such as `chicken fried rice` or `lasagne`. It's classified once and stored with the other labels, like meal fit, and a recipe is reclassified only when it changes in Mealie. Each web preview's title is given a dish name the same way, and a web recipe whose dish name equals a library recipe's dish name is dropped. The AI is asked to use one spelling for regional variants (lasagne/lasagna) and to leave out words like "easy", "classic" or "best".
  - The web-search request also lists the library's dish names and asks for other dishes, so fewer searches are wasted. (assumed)
  - Dropped duplicates count as dropped for the suggestion target (Run fixes C2): the app asks again for the shortfall, up to its 3-search limit.
  - If dish-name classification fails, the run carries on with URL matching only, and the plan shows the classification notice it shows today. (assumed)
- **Example:** the library holds "Chicken Fried Rice". The LLM returns a page titled "Easy Chicken Fried Rice (15 minutes)" from another site → it isn't suggested.
- **Example:** the library holds "Lasagne". A page titled "Classic Beef Lasagna" → not suggested.
- **Example:** the library holds "Chicken Fried Rice". A page titled "Egg Fried Rice" → suggested (a different dish). (assumed)
- Borderline titles (for example "Chicken Stir-Fry with Rice" against "Chicken Fried Rice") are left to the AI, and no test asserts one.
- **Affected tests:** AT-010 and AT-035 gain these examples. Their existing tests are unchanged, except that a fake classifier now also answers dish-name requests.

### C2. Deny can also block the site (Changes F07, F08 — AT-011, AT-012)

- **Today:** **Deny** on a suggestion card denies that URL only. Blocking the whole site means going to Settings → Site lists.
- **New:**
  - Each pending suggestion card has a checkbox next to **Deny**, labelled "Block <site>". It's unticked by default.
  - <site> is the page's host with any leading `www.` removed, for example `allrecipes.com` for `https://www.allrecipes.com/recipe/1`. (assumed)
  - Deny with the box ticked denies the URL as today, and puts the site on the **Always deny** list. That takes it off **Always allow** if it was there (F08: a site is on one list at a time).
  - Every other pending suggestion from that site in the same plan is denied too and leaves the queue.
  - The message is "Denied <title> and blocked <site>" (assumed wording).
- **Example:** a pending suggestion from `https://www.allrecipes.com/recipe/1`. Tick "Block allrecipes.com" and press Deny → "Denied <title> and blocked allrecipes.com". `allrecipes.com` is on the Always deny list in Settings, and a later plan never fetches or shows a page from `allrecipes.com`.
- **Example:** the plan has two pending suggestions from `allrecipes.com`. Deny one with "Block allrecipes.com" ticked → both leave the queue as denied, and neither URL is suggested again.
- **Example:** Deny with the box unticked → today's "Denied <title>. It will not be suggested again", and the site lists are unchanged.
- **Affected tests:** AT-011 and AT-012 gain these examples. Their existing tests are unchanged.

### C3. Approve can also allow the site (Changes F07, F08 — AT-011, AT-012)

- **Today:** **Approve** imports that recipe only. Allowing the site means going to Settings → Site lists.
- **New:**
  - Each pending suggestion card has a checkbox next to **Approve**, labelled "Always allow <site>". It's unticked by default, and <site> works as in C2.
  - Approve with the box ticked imports the recipe as today, and puts the site on the **Always allow** list (taking it off Always deny).
  - Later suggestions from that site are imported straight away (F08).
  - Other pending suggestions from that site in the same plan stay pending. (assumed)
- **Example:** a pending suggestion from `https://www.bbcgoodfood.com/recipes/x`. Tick "Always allow bbcgoodfood.com" and press Approve → it's imported and placed as today, and `bbcgoodfood.com` is on the Always allow list. On the next plan, a suggestion from that site is imported without going through the queue.
- **Example:** Approve with the box unticked → today's behaviour, and the site lists are unchanged.
- **Example:** the import fails ("Could not import <title>: <error>") → the site is still added to the Always allow list. (assumed: needs your choice)
- **Affected tests:** AT-011 and AT-012 gain these examples. Their existing tests are unchanged.

### C4. Imported recipes have their ingredients parsed (Changes F07, F08 — AT-011, AT-012)

- **Today:** the app imports a recipe with Mealie's create-from-URL, and Mealie stores each ingredient line unparsed, as a note.
- **New:**
  - After every import the app makes, whether approved or auto-imported from an allowed site, it sends the recipe's ingredient lines to Mealie's ingredient parser.
  - It saves the parsed ingredients (quantity, unit, food and note) to the recipe in Mealie.
  - It uses Mealie's NLP parser (Mealie's default, which needs no setup in Mealie).
  - When a parsed line names a food or unit that isn't in Mealie's food or unit list yet, the app creates it in Mealie, as Mealie's own parser screen does with "create food", and links the line to it. Every line that the parser splits into a food ends up fully parsed.
  - A food or unit that already exists is reused by its name, case ignored, never created twice. (assumed)
  - A line the parser can't find a food in (for example `salt and pepper to taste`) is saved with its text as the note. (assumed)
  - Parsing never blocks the import. If it fails, the recipe stays imported with unparsed lines, it's placed in the plan as today, and the message adds "; its ingredients weren't parsed" (assumed wording).
  - The app reads a parsed recipe's ingredients the way it reads any library recipe's.
- **Example:** approve "Beef Stew" with the line `1.2 kg chuck beef, cut into cubes`, where Mealie has no food "chuck beef" yet → Mealie gains the food "chuck beef", and the line has quantity 1.2, unit kilogram, food "chuck beef" and note "cut into cubes".
- **Example:** approve a second recipe that also uses chuck beef → the existing "chuck beef" food is reused, and no second one is created.
- **Example:** Mealie's parser returns an error → "Imported Beef Stew and added it to 2026-12-01 dinner; its ingredients weren't parsed", and the recipe is in Mealie with its original lines.
- **Affected tests:** AT-011 and AT-012 gain these examples. The Mealie fake gains the parser and the recipe update. New contract tests check both against Mealie v2.8.0 in CI.

## New Features

None.

## Compatibility

- No breaking changes to routes or `data-testid`s. The new checkboxes get their own `data-testid`s. Without JavaScript, Approve and Deny still work as plain form posts, with the checkboxes included.
- Data migration: a new Alembic revision to store the canonical dish name label. Existing recipes get their dish name on the next plan, through the normal "classify what's new or changed" step.
- Recipes imported before this change are not re-parsed. (assumed)

## Stack Changes

None.

## Delivery Milestones

One milestone.

## Out of Scope

- Finding and merging duplicate recipes that are already in the Mealie library.
- Parsing ingredients of recipes the user added to Mealie themselves.
- Undoing a site-list change from the card. Settings → Site lists still edits both lists.

## Environment

- The Mealie contract tests (run in CI against Mealie v2.8.0) cover the ingredient parser call and the recipe update with parsed ingredients.
