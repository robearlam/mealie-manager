# T032 — Single provider and app-chosen model
Epic: E9
Milestone: M4
Depends on: None
Size: L
Priority: 10
Acceptance tests: AT-027

## Summary

One AI provider can be linked at a time, with no model field. The app picks a light model from a
build-time preference list by asking the provider which models the key can use. The schema for the
whole increment lands here, in one Alembic revision. Web search uses the chosen model, and a 404
on the model gives a clear message. (ADR-011; PRD C3, C7, N1, and the schema part of C8.)

## Scope

In scope:
- Alembic revision `0007_classification_single_provider.py` (batch mode for SQLite): new tables
  `recipe_classifications` and `ingredient_classifications`; `recipe_cache.tags`;
  `plans.classification_failed`; `llm_providers.model` dropped and `chosen_model` added;
  `app_settings.active_provider` dropped. Upgrade keeps the old active provider (or a lone row),
  deletes the other providers, sets `chosen_model` NULL. The migration test builds a revision-0006
  database with two providers, upgrades, checks the result and the no-autogenerate-diff check.
  Models and repositories follow.
- `config.py` `PREFERRED_MODELS` (2 to 4 light web-search models per provider, lightest first),
  overridable through `create_app(...)`/`Overrides`. Pure `pick_model(preferred, available)`.
  The real names are confirmed by the live smoke test (T039).
- Adapter layer: `list_models()` on `RecipeUrlFinder` and the three adapters (`check_key` built on
  it, same errors); adapters built as `(api_key, model | None)`; `LlmModelNotFoundError` for a 404
  that names the model, message `<Provider> doesn't offer the model Mealie Manager uses (<model>)`;
  other statuses keep `<Provider> returned an error (<status>)`.
- `services/providers.py`: Test and Save list models and pick; Save stores `chosen_model`;
  none available gives `None of the models Mealie Manager uses are available to this <Provider> key`
  and stores nothing; `link` is refused while a provider exists; delete (unlink); first-use pick
  when `chosen_model` is NULL (failure leaves planning working). Remove "active" everywhere,
  including `POST /settings/providers/active`.
- The Test response shows the model in `data-testid="provider-model"`; the status line keeps the
  text `Valid` (intake Conflict 1). The existing provider routes and `provider-<name>-status` stay.
  Add `POST /settings/providers/{provider}/delete`. The model field and "Make active" leave the
  current settings template (the card design itself is T034).
- The plan page shows a 404 on the model in `discovery-status`; the plan is still shown.
- Test support: `link_provider` in `tests/acceptance/helpers.py` loses `model` and `active` and
  keeps `link_provider(client, provider="anthropic", api_key="sk-test-1234")`; update its contract
  docstring. `FakeUrlFinder` gains `available_models` (None means the provider's preferred list),
  `model_missing` and `list_models()`; the test `app` fixture overrides the preferred Anthropic
  list to `("m1", "m2")` (OpenAI and Gemini get two names too). The finder factory takes the chosen
  model. Update the unit and integration tests this changes.
- In `tests/acceptance/test_f02_llm_providers.py` remove only
  `test_f02_edited_model_is_used_for_searches` and `test_f02_active_provider_is_the_one_used`
  (superseded by AT-021). The other tests there keep passing, assertions unchanged.

Out of scope: summary cards and the Remove prompts (T034); classification (T033); any planner
change.

## Acceptance Criteria

- [ ] AT-027 is enabled (`skip` markers removed, nothing else changed) and passes.
- [ ] The existing unchanged AT-009 tests (Valid, rejected key, masked key, AI-disabled notice) and
      AT-010 to AT-013, AT-015, AT-016 and AT-018 pass; only the two superseded AT-009 tests are
      removed.
- [ ] The migration test upgrades a 0006 database (two providers, one active) and keeps only the
      active one with `chosen_model` NULL; a fresh database matches the models.
- [ ] Unit tests for `pick_model` (first preferred wins, second when only it is available, none)
      and respx tests for each adapter's `list_models` and the 404 mapping.
- [ ] A second provider cannot be linked while one exists (service test).
- [ ] No model field in the settings page; the chosen model shows in `provider-model`.
- [ ] `factory/validate all` passes.

## Notes

AT-022 (model choice) is delivered by T033, because it also asserts that classification uses the
chosen model. Keep `PREFERRED_MODELS` values in one place so T039's smoke test can read them.
