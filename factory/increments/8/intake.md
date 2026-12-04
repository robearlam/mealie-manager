# Change Intake — Increment 8

PRD: factory/prds/008-mealie-manager-same-dish.md
Date: 2026-12-04

## Summary

The PRD delivers C1 of the "Web recipe feedback" PRD (007) on its own, with the same requirements. A web recipe is to be dropped when it is the same dish as a recipe already in the library, not only when its URL matches. The active AI provider gives each library recipe and each web preview title a short canonical dish name, and equal names mean the same dish. Library names are classified once, stored, and redone only when the recipe changes in Mealie. The web-search request lists the library's dish names and asks for other dishes. Dropped duplicates count towards the suggestion target. If dish-name classification fails, the run falls back to URL matching and shows the existing classification notice. There are no new features and no stack changes. It needs one Alembic revision and is one milestone. None of C1 is in the code today (the latest revision is `0011`); ADR-020 describes a design for it that was never built.

## Behaviour Changes

Every existing behaviour the PRD explicitly changes or removes, one row each:

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| C1: "A web recipe is also dropped when it's the same dish as a recipe already in the library." (with "Each library recipe gets a short canonical dish name", "The web-search request also lists the library's dish names", "Dropped duplicates count as dropped for the suggestion target" and "If dish-name classification fails, the run carries on with URL matching only") | None superseded. | New tests for the PRD's examples, added alongside the web-suggestion and suggestion-target tests. The existing tests stay unchanged; the fake classifier also answers dish-name requests. |

No test may be superseded in this increment. The PRD says of the tests it names: "AT-010 and AT-035 gain these examples. Their existing tests are unchanged". Both files (`test_f06_web_suggestions.py`, `test_f34_suggestion_target.py`) were read and still hold, provided the fake's default dish name does not make unrelated titles equal. The one URL-match case with equal names (`test_f06_url_of_a_recently_planned_recipe_is_dropped`) expects a drop either way.

## New Behaviour

No new features. C1 needs the following.

- A new stored label, the canonical dish name, for library recipes, with a new Alembic revision after `0011`.
- A dish-name request and strict reply parser on `RecipeClassifier` and the three provider adapters. The prompt asks for one spelling of regional variants and leaves out words such as "easy", "classic" and "best".
- Library recipes without a name, new ones and ones changed in Mealie are named in the existing "classify" step. Names of recipes gone from Mealie are removed with the other labels.
- A dish name for each web preview title, and a drop rule that applies before the page is stored or auto-imported.
- The search request and its prompt also carry the library's dish names (see Contract Impact for the constraint on how).
- `FakeClassifier` answers dish-name requests under their own request kind. `FakeUrlFinder` records the names it was given.

## Contract Impact

- `tests/acceptance/test_f43_find_more.py` — `find_recipe_urls`: design keeps it working
- `tests/acceptance/test_f38_progress_overlay.py` — `find_recipe_urls`: design keeps it working
- `tests/acceptance/test_f38_progress_overlay.py` — `classify_recipes`: design keeps it working
- `tests/acceptance/test_f34_suggestion_target.py` — `FakeUrlFinder.calls` (`count`, `excluded_urls`): design keeps it working
- `tests/acceptance/test_f27_classification.py` — `FakeClassifier.requests` (`kind`, `items`, request counts): design keeps it working
- `tests/acceptance/test_f35_ingredient_batches.py` — `FakeClassifier.requests` (`kind`): design keeps it working
- `tests/acceptance/test_f20_single_provider.py` — `FakeClassifier.requests` (`provider`): design keeps it working
- `tests/acceptance/test_f28_model_picker.py` — `FakeClassifier.requests` (`model`): design keeps it working

The first entry is the critical one. `test_f43_find_more_after_a_failed_search_finds_suggestions` (AT-044) replaces `find_recipe_urls` with an inline stand-in whose signature is exactly `(ingredients, count, exclude_domains, exclude_urls=())`. Its library holds "Chicken stir-fry", so a run there has a dish name to send. ADR-020's signature adds a fifth `dish_names` argument, which would make the stand-in raise `TypeError` instead of `LlmUnavailableError`. This is why T061 was parked and dropped from increment 7 (`factory/backlog/milestones.md`). The test is not superseded, so Architecture Review must pass the names to the finder without changing how `find_recipe_urls` is called, and amend ADR-020.

## Conflicts

1. **The finder call and AT-044.** The PRD adds the library's dish names to the search request and does not say AT-044 changes. Reading chosen: keep AT-044 as it is. The names reach the request by a route that leaves the four-argument `find_recipe_urls` call valid. The mechanism is for Architecture Review.
2. **Notice for a web title that can't be named.** Today a failure while classifying a web suggestion is only logged. C1 says "the plan shows the classification notice it shows today". Reading chosen: follow C1 for dish names only, with "Couldn't classify some recipes with <Provider>; they can fill any meal for now.". Meal-fit and ingredient failures for suggestions behave as today.
3. **Find more.** **Find more** does not classify the library today. Reading chosen: keep that. It matches against the stored names, so just after the upgrade it matches by URL only until a plan has been made. Web titles found by **Find more** are still named.
4. **Pending and past suggestions.** Reading chosen: suggestions already stored are not re-checked or removed, and **Approve** works on them as today.
5. **Earlier "all labels cached" behaviour.** A second Make plan with an unchanged library makes no classification request today (AT-028). Reading chosen: keep that for library labels, dish names included. Web titles are named only when a search returns pages.

## Assumptions

- Dish names are compared after trimming, lower-casing and collapsing spaces, and a stored name is short and printable.
- All cached library recipes count, including "not a meal" ones and ones outside the no-repeat window.
- "URL matching only" applies to any page that can't be matched by name: a title that can't be named, or a run with no stored library names. Names already stored are still used for titles that can be named.
- A recipe auto-imported during a run counts as in the library for the rest of that run. Two pages for one dish that is not in the library are otherwise both allowed.
- A web title's dish name is used for the run and need not be stored.
- Dish names are classified in batches, with cut-off batches split, as for the other labels. No new progress step is added.
- The fake classifier's default dish name for a title is the normalised title, so only equal or scripted titles match.
- "AT-010 and AT-035 gain these examples" is about coverage. Planning decides whether the new tests go in new files with new ids or in those two files; the existing tests are not edited either way.
- ADR-020 remains the starting design apart from the finder signature. Its drop rule and data choices are for Architecture Review to confirm.
- The same-dish convention already in `AGENTS.md` describes the intended behaviour, not the code as it stands.

## Risks

- **Parking again.** Any design that changes the arguments of `find_recipe_urls` breaks AT-044, including passing them only when names exist.
- **Fake defaults.** A default dish name that makes unrelated titles equal would lose suggestions in many active tests. A new request kind that reuses "recipes" would break the counts in AT-028.
- **Duplicate judgement.** The AI may give different dishes one name (a wanted recipe is silently dropped) or one dish two names. Only the PRD's clear examples can be tested, with a scripted fake; the real providers' naming is not verified.
- **Search cost and time.** A large library makes the search prompt long, the first run after the upgrade names every recipe, and each surviving page needs one more request. More dropped pages mean more searches and more "Found <n> of <target> web recipes".
- **Untrusted text.** Page titles and recipe names go into prompts, and the returned name is stored. They must be marked as data and the reply strictly parsed. No write transaction may be held across the requests (ADR-015).
- **Migration.** Existing labels must be kept. Integration migration tests that assert head revision `0011` will need updating.
