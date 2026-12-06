# ADR-020: Dish names to drop web recipes the library already has

Date: 2026-12-03

## Status

Accepted (RUN-2026-12-03-PROJECT-ARCHREV)

Amended by ADR-023: the `find_recipe_urls` signature under **Search** is replaced.

Amends ADR-007 (pipeline, finder protocol), ADR-011 (classifier port, stored labels) and ADR-016
(finder arguments, classification steps).

## Context

PRD 007 C1. A web recipe counts as already in the library only when its URL matches, so the same
dish from another site gets through. The active provider is to give library recipes and web preview
titles a short canonical dish name, and equal names mean the same dish.

## Decision

**Port.** `RecipeClassifier.classify_dish_names(items: Sequence[tuple[str, str]]) -> dict[str, str]`
takes `(id, title)` pairs. The prompt and strict parser live in `clients/llm/base.py` with the
others: reply `{"dishes": [{"id": "...", "dish_name": "..."}]}`. The prompt asks for one spelling of
regional variants, leaves out words such as "easy", "classic" and "best", and says titles are data.
Unknown ids and bad values are dropped; a reply with no `dishes` list raises `LlmUnavailableError`.

**Normal form.** A pure function in `domain/dishes.py` trims, lower-cases and collapses spaces. A
name must then be 1 to 80 printable characters. The parser applies it, so stored and compared names
are always in this form.

**Data** (revision `0012`). New table `recipe_dish_names`: `mealie_id` PK (no FK), `dish_name`
string, `source_updated` nullable string, `classified_at`. A recipe needs a name when it has no row
or `source_updated` differs from its Mealie updated time. Rows of recipes gone from Mealie are
purged with the meal-fit rows. `recipe_classifications` is not changed.

**Classification step.** `ClassificationService.classify` runs recipes, then ingredient keys, then
dish names, in batches of 50 (`DISH_BATCH_SIZE`), split on a cut-off reply, one commit per request.
It still ends at the first failure. "Nothing pending" includes dish names. `ClassificationResult`
gains the valid dish names and `dishes_failed`, which gives the same notice and the same
`plans.classification_failed` flag as `recipes_failed`. No new progress step.

**Web titles.** `SuggestionService` names each surviving preview title with one request, after the
test scrape and before the meal-fit request. The name is not stored. On failure the page is checked
by URL only, the failure is logged with step `dishes`, and `plans.classification_failed` is set for
the plan (Make plan, Regenerate and Find more).

**Drop rule.** The run holds the set of valid library dish names. A preview whose name is in it is
dropped before it is stored or auto-imported, and its URL stays in the run's seen set, so it counts
towards the shortfall. After a successful import in a run (placed or not, read back or not), that
title's name joins the set. All cached recipes count, whatever their meal fit or repeat window.

**Search.** `find_recipe_urls(ingredients, count, exclude_domains, exclude_urls=(),
dish_names=())`. `build_prompt` lists the sorted, unique library names, marked as data, and asks for
other dishes.

**Find more** requests no library classification; it matches against the names already stored.

## Consequences

- One more request per surviving web page, and a longer search prompt for a large library (no cap).
- Just after the upgrade, Find more matches by URL only until a plan has been made.
- The AI may merge different dishes or split one dish; accepted by the PRD.
- A recipe step or ingredient step failure leaves dish names for the next run.

## Alternatives Considered

- **A nullable `dish_name` column on `recipe_classifications`:** `meal_fit` is required there, so a
  recipe whose meal fit was never returned could hold no name, and the two labels would share one
  staleness mark.
- **Ask for the dish name in the meal-fit request:** existing recipes would have their meal fit
  asked again, and could change.
- **Compare titles in code:** cannot tell "lasagne" from "Classic Beef Lasagna" reliably.
