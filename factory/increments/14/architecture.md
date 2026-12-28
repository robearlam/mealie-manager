# Architecture Review — Increment 14

Date: 2026-12-28

## Summary

The architecture holds: same layers, one planner, one resolver, one Mealie client, fakes only, no
new dependency. PRD 014 needs four additions, each built beside what exists: recipe levels and a
preference-points key above reuse (ADR-029), preferences and meals told to the finder without
changing the search call (ADR-030), a third narrow AI port for the describe box (ADR-031), and
counted Mealie meals as extra reuse and no-repeat input (ADR-032). With nothing ticked and the
new form box unticked, a plan is the same as today for the same seed.

## ADR Changes

New:

- ADR-029: Recipe levels and plan preferences (C1, C2, C3, N1, N2; milestone 1)
- ADR-030: Preferences and meals in the web search (C4; milestone 2)
- ADR-031: A third AI port that reads a plan description (N3; milestone 2)
- ADR-032: Meals already in Mealie count towards reuse (N4; milestone 2)

Superseded: none. ADR-011, ADR-012 and ADR-023 gain an "amended by" note.

Order for migrations: revision 0013 (levels, preferences) with milestone 1; revision 0014
(suggestion levels, counted meals) with milestone 2. A task that needs a column earlier may move it
into its own revision; only the chain order is binding.

C5 needs no decision: it is a wording change to `factory/prd.md`.

## Contract Impact

Names searched in the active acceptance files of earlier increments (superseded files left out).
Nothing is superseded. `GET /plans/<id>` only gains elements and is not listed.

- `tests/acceptance/helpers.py` — `POST /plans`: design keeps it working — the new fields are optional and absent means none ticked
- `tests/acceptance/helpers.py` — `ScrapeResult`: design keeps it working — the new nutrition fields have defaults
- `tests/acceptance/test_f03_plan_configuration.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f04_shared_ingredients.py` — `POST /plans`: design keeps it working — no points, same search for the seed
- `tests/acceptance/test_f05_leftovers.py` — `POST /plans`: design keeps it working — no points, same search
- `tests/acceptance/test_f06_web_suggestions.py` — `POST /plans`: design keeps it working — no drop rule without preferences
- `tests/acceptance/test_f07_import_approval.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f07_import_approval.py` — `POST /plans/<id>/suggestions/find`: design keeps it working — route and fields unchanged
- `tests/acceptance/test_f08_site_lists.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f09_never_invent.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f09_never_invent_web.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f10_save_plan.py` — `POST /plans`: design keeps it working — save is unchanged
- `tests/acceptance/test_f12_variety.py` — `POST /plans`: design keeps it working — history rule unchanged
- `tests/acceptance/test_f14_plan_summary.py` — `POST /plans`: design keeps it working — new figures only with preferences
- `tests/acceptance/test_f15_shared_chips.py` — `POST /plans`: design keeps it working — counted meals off unless ticked
- `tests/acceptance/test_f16_servings_line.py` — `POST /plans`: design keeps it working — servings line unchanged
- `tests/acceptance/test_f17_suggestion_saving.py` — `POST /plans`: design keeps it working — saving counts planned recipes only
- `tests/acceptance/test_f19_mealie_card.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f20_single_provider.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f22_meal_fit.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f22_meal_fit.py` — `option-<recipe-id>`: design keeps it working — same set; name order without preferences
- `tests/acceptance/test_f23_reuse_planning.py` — `POST /plans`: design keeps it working — reuse objective unchanged without points
- `tests/acceptance/test_f24_reuse_suggestions.py` — `POST /plans`: design keeps it working — placement unchanged without points
- `tests/acceptance/test_f25_regenerate.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f25_regenerate.py` — `POST /plans/<id>/regenerate`: design keeps it working — reads the stored preferences and box, both empty
- `tests/acceptance/test_f27_classification.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f27_classification.py` — `recipe_classifications`: design keeps it working — table kept; levels go in a new table, still one request per batch and none once cached
- `tests/acceptance/test_f28_model_picker.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f30_change_model.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f31_model_errors.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f32_tags_reread.py` — `POST /plans`: design keeps it working — one detail read per recipe serves tags and nutrition
- `tests/acceptance/test_f34_suggestion_target.py` — `POST /plans`: design keeps it working — target and `FinderCall.count` unchanged
- `tests/acceptance/test_f35_ingredient_batches.py` — `POST /plans`: design keeps it working — ingredient batches unchanged
- `tests/acceptance/test_f36_no_approximate_notice.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f38_progress_overlay.py` — `POST /plans`: design keeps it working — same steps; no extra meal-plan read when the box is unticked
- `tests/acceptance/test_f38_progress_overlay.py` — `classify_recipes`: design keeps it working — same name and arguments; the spy passes the new result type through
- `tests/acceptance/test_f38_progress_overlay.py` — `find_recipe_urls`: design keeps it working — signature unchanged; `prefer` is a separate method
- `tests/acceptance/test_f39_regenerate_and_plan_list.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f39_regenerate_and_plan_list.py` — `POST /plans/<id>/regenerate`: design keeps it working — route unchanged
- `tests/acceptance/test_f39_regenerate_and_plan_list.py` — `GET /`: design keeps it working — the form only gains controls
- `tests/acceptance/test_f40_preview_servings.py` — `POST /plans`: design keeps it working — preview servings unchanged
- `tests/acceptance/test_f41_best_reuse.py` — `POST /plans`: design keeps it working — no points, same search
- `tests/acceptance/test_f42_auto_import_slots.py` — `POST /plans`: design keeps it working — auto-import unchanged without preferences
- `tests/acceptance/test_f43_find_more.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f43_find_more.py` — `find_recipe_urls`: design keeps it working — the four-parameter stand-in still receives the same call
- `tests/acceptance/test_f43_find_more.py` — `POST /plans/<id>/suggestions/find`: design keeps it working — route unchanged
- `tests/acceptance/test_f44_clean_ingredient_names.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f47_import_readback.py` — `POST /plans`: design keeps it working — import path unchanged; levels copied from the suggestion are an extra row
- `tests/acceptance/test_f48_shopping_list_retry.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f49_card_highlighting.py` — `POST /plans`: design keeps it working — highlighting unchanged without counted meals
- `tests/acceptance/test_f51_deny_block_site.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f52_approve_allow_site.py` — `POST /plans`: design keeps it working — new fields optional
- `tests/acceptance/test_f53_parse_ingredients.py` — `POST /plans`: design keeps it working — parsing unchanged
- `tests/acceptance/test_f54_same_dish.py` — `POST /plans`: design keeps it working — dish rule unchanged
- `tests/acceptance/test_f54_same_dish.py` — `POST /plans/<id>/suggestions/find`: design keeps it working — route unchanged
- `tests/acceptance/test_f55_search_avoids_dishes.py` — `POST /plans`: design keeps it working — `avoid_dishes` and `FinderCall.dish_names` unchanged
- `tests/acceptance/test_f55_search_avoids_dishes.py` — `POST /plans/<id>/suggestions/find`: design keeps it working — route unchanged
- `tests/acceptance/test_f03_plan_configuration.py` — `GET /`: design keeps it working — existing inputs and defaults unchanged
- `tests/acceptance/test_f11_admin_password.py` — `GET /`: design keeps it working — guard unchanged
- `tests/acceptance/test_f13_designed_look.py` — `GET /`: design keeps it working — same page shell and stylesheets
- `tests/acceptance/test_f45_local_start_date.py` — `GET /`: design keeps it working — default start unchanged
- `tests/acceptance/test_f63_version_in_app.py` — `GET /`: design keeps it working — footer unchanged
- `tests/acceptance/test_f63_version_in_app.py` — `Overrides`: design keeps it working — `describer_factory` is a new field with a default

## Stack Changes

None. No new dependency, service, tool, command, environment variable or permission, so
`factory/stack.toml` is unchanged. The new contract tests (nutrition on a recipe and in a
test-scrape preview) run in the existing CI contract job.

## Standards Changes

- `design-standard.md`: new `data-testid`s and form fields, the `POST /plans/describe` route, the
  third AI port, recipe levels among stored labels, the new columns and table.
- `testing-standard.md`: names and shapes of the fake additions (`FakeMealie` nutrition,
  `FakeClassifier.levels`, `FakeUrlFinder.prefer`, `FakeDescriber` and its fixture).
- `coding-standard.md`: unchanged.
- `AGENTS.md`: level words among the stored labels, the describe port and the rules of ADR-029 to
  ADR-032.
