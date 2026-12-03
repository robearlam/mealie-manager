# Change Intake — Increment 7

PRD: factory/prds/007-mealie-manager-web-recipe-feedback.md
Date: 2026-12-03

## Summary

The PRD answers feedback from using the review-fixes release on a real library, with four changes to existing features. (C1) A web recipe is dropped when it is the same dish as a library recipe. The AI provider gives each library recipe and each web preview title a canonical dish name, and the search request lists the library's dish names. (C2) **Deny** gains an unticked "Block <site>" checkbox, which also puts the site on **Always deny** and denies the plan's other pending suggestions from it. (C3) **Approve** gains an unticked "Always allow <site>" checkbox. (C4) Every recipe the app imports has its ingredients parsed by Mealie's NLP parser and saved to Mealie, creating missing foods and units. There are no new features and no stack changes. It is one milestone.

## Behaviour Changes

Every existing behaviour the PRD explicitly changes or removes, one row each:

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| C1: "A web recipe is also dropped when it's the same dish as a recipe already in the library." (with dish names classified, listed in the search request, and duplicates counting as dropped for the target) | None superseded. | AT-010 and AT-035 gain the examples. Their existing tests are unchanged; the fake classifier also answers dish-name requests. |
| C2: "Deny with the box ticked denies the URL as today, and puts the site on the **Always deny** list" and "Every other pending suggestion from that site in the same plan is denied too". | None superseded. | AT-011 and AT-012 gain the examples. Unticked **Deny** keeps today's message and leaves the lists alone. |
| C3: "Approve with the box ticked imports the recipe as today, and puts the site on the **Always allow** list". | None superseded. | AT-011 and AT-012 gain the examples. Unticked **Approve** is unchanged. |
| C4: "After every import the app makes ... it sends the recipe's ingredient lines to Mealie's ingredient parser" and "saves the parsed ingredients ... to the recipe in Mealie", adding "; its ingredients weren't parsed" on failure. | None superseded. | AT-011 and AT-012 gain the examples. The Mealie fake gains the parser, foods, units and the recipe update. New contract tests cover them. |

No assertion in an active acceptance test has to change. The tests closest to these changes were read and still hold, given the fake defaults under Risks: AT-010 (`test_f06_*`, including `test_f06_url_of_a_recently_planned_recipe_is_dropped`), AT-011 (`test_f07_*`), AT-012 (`test_f08_*`), AT-013 (`test_f09_never_invent_web.py`), AT-028, AT-035, AT-043 and AT-048.

## New Behaviour

No new features. The changes need the following.

- **C1:** a new label, the canonical dish name, for library recipes. It needs a new Alembic revision, a classification request and strict reply parser on `RecipeClassifier`, and a dish name for each web preview title. Library recipes without one, new ones and ones changed in Mealie are classified in the existing "classify" step. `RecipeUrlFinder.find_recipe_urls` and its prompt also take the library's dish names. The duplicate drop applies to allow-listed URLs before any import. ADR-011 and the AGENTS.md list of stored LLM labels need the new label.
- **C2 and C3:** two checkboxes inside the existing Approve and Deny forms, each with its own `data-testid` that does not match `suggestion-<digits>`. The site is the URL host without a leading `www.`. One new message, "Denied <title> and blocked <site>". Site entries go through `SiteRulesService.add`, so a site stays on one list only.
- **C4:** new `MealieClient` methods for the parser (NLP), listing and creating foods and units, and updating a recipe's ingredients, with matching `FakeMealie` handlers and contract tests. One new message suffix, "; its ingredients weren't parsed". Parsing sits in the one import path shared by Approve and auto-import (ADR-018), after the slug is stored and before the recipe is cached and placed.

## Conflicts

1. **Auto-imports show no success message (C4).** A placed auto-import shows nothing today, so there is no message to add the suffix to. Reading chosen: keep successful auto-imports silent. When parsing fails, show that import's usual message plus the suffix in the run's notes.
2. **Resumed imports (C4 and review-fixes C8).** An import whose read-back fails stays pending and **Approve** finishes it. Reading chosen: keep that. Parsing happens once the recipe can be read, including on the finishing **Approve**. The import itself is still never repeated. A parse failure never turns into the read-back failure state and is not retried.
3. **Ticked Deny on a suggestion that can't be denied (C2).** Deny answers "Already imported", "Already denied" or "Already imported, so it can't be denied" today. Reading chosen: keep those, and change no list and no other suggestion. Among the other pending suggestions from the site, one already imported and waiting for read-back is also left as it is.
4. **Ticked Approve on a suggestion already handled (C3).** Reading chosen: keep "Already imported" or "Already denied", with no list change.
5. **Dish-name failure notice (C1).** Today a failure while classifying a web suggestion is only logged. C1 says a dish-name failure shows "the classification notice it shows today". Reading chosen: follow C1 for dish names only, using "Couldn't classify some recipes with <Provider>; they can fill any meal for now.". Meal-fit and ingredient failures for suggestions behave as today. Matching still uses any library dish names already stored; if a web title can't be named, that page is checked by URL only.
6. **Find more and old plans (C1).** **Find more** does not classify the library today. Reading chosen: keep that. It uses the stored dish names, so just after the upgrade it matches by URL only until a plan has been made. Suggestions already pending are not re-checked.
7. **Plan figures after parsing (C4).** Parsing turns ingredient keys into food names, which may have no AI label until the next plan classifies them. Reading chosen: no extra classification at import (as today). Unlabelled keys are compared by name, so chips and reuse figures on the current plan may differ from what the suggestion card showed.
8. **Sites that aren't valid list entries (C2, C3).** The site lists refuse hosts without a dot or with characters such as `_`. Reading chosen: keep the list rules. Such a card has no checkbox.
9. **Narrower or broader existing entries (C2, C3).** The most specific entry wins today (F08). Reading chosen: keep that. Ticking adds or moves only the exact <site> entry. An existing more specific entry on the other list is not removed.

## Assumptions

- All "(assumed)" items in the PRD are accepted, including the one marked "needs your choice" (the site is still allowed when the import fails). Message strings are used verbatim.
- C1: dish names are compared after trimming, lower-casing and collapsing spaces. All cached library recipes count, including "not a meal" ones and ones outside the no-repeat window. With no match possible (no stored name) a page is not dropped.
- C1: a recipe auto-imported during a run counts as in the library for the rest of that run. Two web pages for the same dish, neither in the library, are both still allowed.
- C1: the dish name of a web title is used for the run and need not be stored. A library recipe's dish name is validated like a canonical ingredient name (short, printable).
- C1: dish names are classified in batches, with cut-off batches split, as for the other labels. No new progress step is added. Step 2 is skipped only when nothing, dish names included, needs classifying.
- C2: "from that site" uses the site-list match (the host or a subdomain of <site>). Each of those URLs is also remembered as denied. Suggestions in other plans are not changed.
- C2/C3: the checkboxes appear only on pending cards. A failed or read-back-failed import still adds the allow entry.
- C4: the suffix goes on whichever post-import message is shown (placed, slot changed, repeat, unplaced, not placed).
- C4: any failure from the parser, a food or unit call, or the recipe update counts as a parse failure. The recipe is not partly updated. Foods or units already created may remain.
- C4: lines sent to the parser are the imported recipe's stored note text. The original text and other recipe fields are preserved. A recipe with no ingredient lines makes no parser call and adds no suffix.
- C4: the existing food or unit is matched on its name, case ignored. A food or unit the parser has already matched by Mealie id is used as is.

## Risks

- **Mealie API shapes (C4).** The parser, food, unit and recipe-update endpoints and payloads were not verified in this intake. They must be confirmed against v2.8.0. Real Mealie won't import a local fixture page (ADR-005, ADR-017), so the contract test needs a recipe created another way, and the NLP parser must work in the CI container.
- **Damaging recipes (C4).** A wrong update payload could drop ingredients or other fields of an imported recipe. The update should send as little as possible.
- **Parser quality (C4).** Creating every unknown food and unit adds NLP mistakes to the user's Mealie lists, and they then affect reuse matching.
- **Cache freshness (C4).** The update changes the recipe's updated time. The cache must hold the values read after the update, or the next plan re-reads and reclassifies it, or keeps unparsed keys.
- **Fake defaults.** The fake parser must succeed by default, or exact-message checks such as AT-048's "Imported Beef Stew and added it to 2026-12-01 dinner" would gain the suffix. AT-048 times out `/api/recipes/beef-stew`, which a recipe update would likely share. The fake classifier's default dish name must not make unrelated titles equal, or AT-010, AT-035 and others would lose suggestions. No current test has a web title equal to a library recipe name except where the URL already matches.
- **Duplicate judgement (C1).** The AI may give different dishes one name (a wanted recipe is silently dropped) or the same dish two names. Only the PRD's clear examples can be tested, with a scripted fake.
- **Search cost and time (C1, C4).** A large library makes the search prompt long, and the first run after the upgrade names every recipe. More dropped pages mean more searches and more "Found <n> of <target> web recipes". Parsing adds several Mealie calls to each Approve and auto-import; no SQLite write transaction may be held across them (ADR-015).
- **Migration (C1).** The new column must be nullable, so existing meal-fit labels are kept and only dish names are requested. Existing migration tests that list columns will need updating.
