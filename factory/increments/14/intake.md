# Change Intake — Increment 14

PRD: factory/prds/014-change.md
Date: 2026-12-28

## Summary

The PRD lets the user say what kind of meals they want. It adds three plan preferences (Lower calorie, Higher protein, Lower cost) and gives every library recipe and web preview a calorie, protein and cost level: from Mealie's nutrition figures where it has them, otherwise from the AI, and cost always from the AI. The planner ranks by preference points before ingredient reuse, the web search is told the preferences and meals and drops previews that match badly, and the plan page shows level chips and summary figures. A "Describe your plan" box has the AI fill in the plan form, and a new form option counts meals already in Mealie on the plan's dates when working out reuse. The AI still never picks, invents or rewrites a recipe.

## Behaviour Changes

No existing acceptance test has to be superseded. Each change below was checked against the tests themselves: every one posts the form with no preference and no "reuse meals already in Mealie" field, and no test asserts the whole web-search request text.

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| C1: "The form has a **Preferences** group with three checkboxes"; "The plan stores its preferences. Regenerate uses the same ones, and the plan page shows them next to the plan's dates." | None. The existing tests pass unedited. | Nothing replaced. New tests for the C1 examples. |
| C2: "The planner picks, in order: fewest empty slots; on Regenerate, fewest recipes from the plan being replaced; **highest total preference points over the cooked slots**; highest weighted ingredient reuse; the seed." Swap options "list the recipes with the most preference points first". | None. With nothing ticked every recipe has 0 points. | Nothing replaced. New tests for the C2 examples. |
| C3: "The recipe classification also returns three levels per recipe: calorie, protein and cost". | None. | Nothing replaced. New tests for the C3 examples; the fake classifier answers levels. |
| C4: "the request also says so in fixed words"; "It also names the meals being planned"; "A preview with 0 preference points on any ticked preference ... is dropped"; "A suggestion is shown as a swap for a slot when the swap gives the plan more preference points, or the same points and more reuse." | None. With nothing ticked, only the meal names are added to the request. | Nothing replaced. New tests for the C4 examples. |
| C5: the Out of Scope line "Dietary restrictions, allergies, nutrition targets and calorie counting" becomes "Dietary restrictions and allergies; calorie or protein targets and counting". | None. No test reads that line. | The new wording in `factory/prd.md`. |

## New Behaviour

- **Levels (N1).** Calorie, protein and cost, each low, medium, high or not known, with the source (Mealie or AI). Needs: nutrition read from a recipe's detail and from the test-scrape preview, a one-off re-read of every recipe, a one-off re-classification of every recipe for levels, and new columns or tables by Alembic revision.
- **Preferences (C1, C2).** Three form checkboxes stored with the plan; preference points in the planner, swap options and suggestion placement; the plan heading lists what was ticked. "Lower cost" is disabled without a provider with a model.
- **Chips and figures (N2).** Level chips on recipe slots and suggestion cards, `(est.)` for AI levels, and one `N of M meals ...` figure per ticked preference, computed in `domain/insights.py`, using design tokens, with their own `data-testid`s.
- **Web search (C4).** Preferences and meal names in the request; preview levels; the drop rule, counted towards the target.
- **Describe your plan (N3).** A text box and Fill in button, a third AI port (describe) with a fake, strict parsing of the reply, the form's own limits applied per value, three messages, a plain form post without JavaScript, and no storing or logging of the description.
- **Meals already in Mealie (N4).** A checkbox ticked by default; counted entries stored with the plan; their ingredients in reuse, the search and the chips; each is a cook for the no-repeat rule; a `Counting N meals already in Mealie: ...` line.
- **Fakes and contract tests.** The Mealie fake gains nutrition figures; the classifier fake answers levels; a new describe fake. Contract tests cover nutrition on a recipe and in a test-scrape preview.
- **Extra examples for existing features.** The PRD says several existing features gain examples (configuration, reuse planning, classification, web search). They go in new tests; the existing ones stay as they are.
- **Guidance.** `AGENTS.md` lists the level words among the stored labels and names the describe port.

## Contract Impact

Every hit is kept working; none is superseded. `GET /plans/<id>` only gains elements, so its many users are not listed.

- `tests/acceptance/test_f43_find_more.py` — `find_recipe_urls` (a stand-in with exactly the parameters `ingredients`, `count`, `exclude_domains`, `exclude_urls`): design keeps it working
- `tests/acceptance/test_f38_progress_overlay.py` — `find_recipe_urls` (spy): design keeps it working
- `tests/acceptance/test_f38_progress_overlay.py` — `classify_recipes` (spy): design keeps it working
- `tests/acceptance/test_f27_classification.py` — recipe classification requests (`kind == "recipes"`, `items`; one request per batch, none once cached): design keeps it working
- `tests/acceptance/test_f27_classification.py` — tables `recipe_classifications`, `ingredient_classifications`: design keeps it working
- `tests/acceptance/test_f55_search_avoids_dishes.py` — `avoid_dishes`, `FinderCall.dish_names`: design keeps it working
- `tests/acceptance/test_f34_suggestion_target.py` — `FinderCall.count`, `FinderCall.excluded_urls`: design keeps it working
- `tests/acceptance/test_f54_same_dish.py` — `FinderCall.count`, `FinderCall.excluded_urls`, dish-name requests: design keeps it working
- `tests/acceptance/test_f38_progress_overlay.py` — `POST /plans` (form without the new fields), run steps `read`, `sort`, `build`, `search`, `check`, and `/api/households/mealplans` seen during `build`: design keeps it working
- `tests/acceptance/test_f39_regenerate_and_plan_list.py` — `POST /plans`, `POST /plans/<id>/regenerate`, `GET /plans`: design keeps it working
- `tests/acceptance/test_f25_regenerate.py` — `POST /plans/<id>/regenerate`: design keeps it working
- `tests/acceptance/test_f07_import_approval.py` — `POST /plans/<id>/suggestions/find`: design keeps it working
- `tests/acceptance/test_f43_find_more.py` — `POST /plans/<id>/suggestions/find`: design keeps it working
- `tests/acceptance/test_f54_same_dish.py` — `POST /plans/<id>/suggestions/find`: design keeps it working
- `tests/acceptance/test_f55_search_avoids_dishes.py` — `POST /plans/<id>/suggestions/find`: design keeps it working
- `tests/acceptance/test_f03_plan_configuration.py` — `GET /` and the `start`, `meals`, `leftovers` inputs: design keeps it working
- `tests/acceptance/test_f45_local_start_date.py` — `GET /` default start: design keeps it working
- `tests/acceptance/test_f13_designed_look.py` — `GET /` page and stylesheets: design keeps it working
- `tests/acceptance/test_f14_plan_summary.py` — `summary-to-buy`, `summary-shared`, `summary-leftovers`: design keeps it working
- `tests/acceptance/test_f24_reuse_suggestions.py` — `summary-to-buy`, `summary-shared`: design keeps it working
- `tests/acceptance/test_f15_shared_chips.py` — `shared-<key>` chips: design keeps it working
- `tests/acceptance/test_f32_tags_reread.py` — recipe detail reads (`GET /api/recipes/<slug>`: one per recipe after the reset, none on the next plan), `reset_tags_reread`: design keeps it working
- `tests/acceptance/test_f63_version_in_app.py` — `Overrides`, `create_app` (a describe stand-in is likely added to `Overrides`): design keeps it working
- `tests/acceptance/helpers.py` (shared by the test files) — `POST /plans` through `post_plan`, `ScrapeResult(name, ingredients, servings, url)` through `add_page`: design keeps it working

## Conflicts

1. **"By reuse as today" for swap options (C2).** Today the options are listed by name, not by reuse (`domain/variety.swap_options`). Reading: with no preference ticked, keep name order. With preferences, order by points, then by the reuse the swap would give, then name.
2. **N4 is ticked by default but is not under Changes to Existing Features.** It changes what a default plan reads from Mealie, its no-repeat result and its chips. Reading: it applies as N4 describes when the box is ticked. A post without the field means unticked (ordinary checkbox behaviour), so existing tests and the no-preference, unticked plan are as today.
3. **"Each one is a cook" (N4) against `0` turning off the history check (main PRD F12).** Reading: with `no_repeat_days=0`, counted meals do not block a recipe. Otherwise they apply before and after each slot date within the window.
4. **N4's first example cannot show what it says.** "A 5-lunch plan ... with the C2 library ... prefers A and B": that library has four recipes and none may be cooked twice, so all four are planned and one slot is empty. A and B also win a 2-lunch plan without the stir-fry. Reading: the rule in N4 stands; the acceptance test keeps the example's chip and line assertions and uses slot counts or a library where the stir-fry actually decides the choice.
5. **Web-search call (C4) against ADR-023** ("the `find_recipe_urls` call does not change"). Reading: keep the call; pass preferences and meals beside it, as dish names are.
6. **Two LLM ports (`AGENTS.md`, ADR-011) against the describe box.** Reading: the PRD needs a third narrow port; Architecture Review records it. It returns only the listed settings and the "something else" flag.
7. **"Keeps what the form already had" (N3) against the rule that next day's lunch needs lunch (F03).** Reading: keep the F03 rule. If the filled-in meals drop lunch, leftovers falls back to "none"; if the AI itself gave next day's lunch without lunch, that value fails and the message gets the "left out" sentence.
8. **The form re-renders with `GET /` including every form field.** A description box inside that form would put the text in the URL and the server's access log, against "never stored and never logged". Reading: the description is only ever sent by POST.

## Assumptions

- The PRD's "(assumed)" items are taken as written. That includes the C2 point it flags as needing a choice: preference points rank above reuse; they are not added to it.
- Increment 14 has no packs: `factory/packs/` does not exist.
- A comma used as a thousands separator ("1,200 kcal") is part of the first number.
- A level stored as not known counts as done: the recipe is not asked about again until it changes in Mealie, even if the AI left every level out.
- Levels come back in the same recipe classification request as meal fit, not a separate one.
- The nutrition re-read and the tags re-read share one detail read per recipe when both are due.
- Without a linked provider with a model, cached AI levels are not used (as other cached labels are not); Mealie's levels still are.
- A plan that stored "Lower cost" and is regenerated with no provider keeps the preference; cost is then not known (1 point). A posted "Lower cost" with no provider is ignored on Make plan.
- Suggestion levels are stored with the suggestion so cards, placement and an approved import keep them. An imported recipe shows its levels on the slot straight away.
- The preview drop rule runs before an allow-listed auto-import.
- Counted meals: a recipe used twice counts as two meals and two uses in `×N`; an entry whose recipe is not in the library cache is skipped. They are also no-repeat cooks for later swaps.
- "Shared across meals" follows the chips, so it can include an ingredient a planned recipe shares with a counted meal. "To buy" and a suggestion's "+N to buy" do not treat counted ingredients as bought.
- The describe fake and its override follow the pattern of the finder and classifier fakes.
- Tests that use the PRD's 2026-12-28 examples set their own fixed clock.

## Risks

- **Preferences favour recipes without leftovers.** Only cooked slots earn points, so with a preference ticked the planner prefers more cooked slots (even medium or unknown ones, at 1 point each) over a recipe that leaves leftovers. This follows the PRD's wording.
- **Planner speed.** A new key above reuse changes the search bounds; the 500-recipe, 5-second limit and the unchanged no-preference result for a given seed must both hold.
- **Mealie's nutrition shape.** The recorded test-scrape reply has no nutrition. Field names and the preview's behaviour must be checked against Mealie v2.8.0 in CI; if the preview has none, previews use AI levels and that is recorded as a decision.
- **Nutrition figures are free text.** kJ values, decimal commas or per-recipe totals would give wrong levels.
- **First run after the upgrade** reads and re-classifies the whole library. A failed classification must keep the existing meal fit, and re-classification may change some stored meal fits.
- **Longer AI replies** for recipe batches make cut-off and splitting more likely.
- **Privacy of the description.** It must not reach logs, errors, the database or a URL, including on the no-JavaScript path and on provider errors.
- **Size.** Two milestones of work touching the planner, classification, the Mealie client, the form and two migrations.
