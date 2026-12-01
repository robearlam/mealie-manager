# Architecture Review — Increment 3

Date: 2026-12-01

## Summary

The layered structure (web, services, domain/clients/db; pure `domain/`), the stack, the Mealie
client, the testing approach and the visual system all hold. Three areas change, each by a new ADR:

1. **Provider and classification (ADR-011).** One linked AI provider, no "active", no model field.
   The app picks the model from a build-time `PREFERRED_MODELS` list by calling a new `list_models()`
   on each adapter, and stores it as `llm_providers.chosen_model`. A new `RecipeClassifier` port sits
   beside `RecipeUrlFinder`, implemented by the same adapter classes with strict parsing. A new
   `services/classification.py` batches (50 recipes or 200 keys), caches in two new tables, and never
   blocks planning (failure sets `plans.classification_failed`). A 404 maps to a new
   `LlmModelNotFoundError`. The Mealie client and `recipe_cache` now carry tags and categories. One
   Alembic revision (0007) does the schema work and the data upgrade (keep the active provider, delete
   the others, `chosen_model` NULL until first use).
2. **Meal fit and reuse planning (ADR-012).** New pure modules `domain/mealfit.py` and
   `domain/reuse.py`, and one shared ingredient resolver in `domain/ingredients.py` (canonical-name
   matching, staples matching key or canonical name, weight 2 for perishable). The planner objective
   becomes (empties, recipes reused from the replaced plan, reuse score, seed). The branch and bound
   keeps its budgets but needs a new admissible upper bound on reuse. Regenerate passes
   `avoid_recipe_ids`. Suggestion swaps use the same `reuse_score`. Insights keep their signatures and
   receive resolved name sets, so the figures and the planner agree.
3. **Settings UI (ADR-013).** Summary cards, a single "Add AI provider" form, HTMX Test responses that
   replace only the result wrapper (so typed values, including the key, stay in the browser), and a
   confirmed two-step Remove. Existing routes and the `mealie-status` / `provider-<name>-status` ids
   stay, so the unchanged AT-001 and AT-009 tests keep working. The status text stays `Valid`; the
   model shows in `provider-model`.

Choices to carry forward from the intake: meal fit applies to cooked slots only (leftover slots
follow ADR-006); classification sends each recipe's stored ingredient keys rather than raw lines (no
new column); a suggestion that is not a meal or fits none of the plan's meals is dropped, and one that
neither fills a slot nor raises reuse stays an "extra option" (`none`).

Risks for the delivering tasks: update `tests/acceptance/helpers.py` `link_provider` first (seven
acceptance files use it); the planner bound and the 500-recipe, 5 s performance test; the real
preferred-model names are only proven by the live smoke test.

## ADR Changes

New:
- `factory/adr/ADR-011-single-ai-provider-and-classification.md`
- `factory/adr/ADR-012-meal-fit-and-reuse-planning.md`
- `factory/adr/ADR-013-settings-cards-and-input-retention.md`

Amended in part (Status line updated; the rest of each ADR stands, so none is wholly superseded):
- ADR-004: tables and columns per ADR-011.
- ADR-005: client and fake carry tags and categories.
- ADR-006: Objective, Algorithm, Seed and manual-swap paragraphs superseded by ADR-012.
- ADR-007: default models, "active" LLM, "URLs only" storage, and pipeline steps 6 and 7 amended by
  ADR-011 and ADR-012.
- ADR-008: settings UI amended by ADR-013.
- ADR-010: inputs now resolved name sets (ADR-012).

No ADR is deleted.

## Stack Changes

None. No new dependency, service, environment variable or command. The existing provider SDKs are used
for model listing and classification, `factory/stack.toml` is unchanged, and the self-test entries
still apply.

## Standards Changes

- `factory/standards/design-standard.md`: test id vocabulary (removed `active-provider`; added the
  card, picker, remove prompt, `provider-model` and `classify-notice` ids; `shared-<ingredient>` uses
  canonical names with a provider), the settings and regenerate routes, the LLM integration contract
  (two ports, strict labels, app-chosen model, classification never blocks planning) and the data
  additions.
- `AGENTS.md`: summary, layout (`mealfit`, `reuse`, `classification`, `FakeClassifier`) and the LLM
  storage and model conventions.
- `factory/standards/coding-standard.md` and `testing-standard.md`: no change.
