# Change Intake — Increment 4

PRD: factory/prds/004-mealie-manager-model-picker.md
Date: 2026-12-02

## Summary

Linking an AI provider breaks whenever the build-time `PREFERRED_MODELS` list goes stale. The PRD removes that list. "Test" becomes "Check key", and on a good key the app lists the key's own chat models in a **Model** dropdown, newest first. A recommended light model is preselected, chosen by family (Anthropic `haiku`, OpenAI `mini`, Gemini `flash-lite` then `flash`). Save stays disabled until a check has succeeded, and it stores provider, key and chosen model. The provider card gains "Model: <model>" and a **Change model** button, which re-fetches the list with the stored key. Model errors now tell the user to choose another model: 404 gives "<Provider> no longer offers <model>. Choose another model in Settings." and 400 gives "<model> can't be used to search the web. Choose another model in Settings." The plan is still shown from the library. Separately, the first plan generation after the upgrade re-reads every recipe's tags and categories from Mealie once, so tags that predate the meal-fit release take effect without editing each recipe. Providers linked with no stored model show "Model: none chosen" and **Choose model**, and AI features stay off until a model is chosen.

## Behaviour Changes

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| C1: "The **Test** button is renamed **Check key**. With a good key, the status reads 'Key accepted — choose a model'." The status today is exactly "Valid". | AT-009: `test_f02_valid_key_shows_valid` (expects "Valid"). AT-009 is already `superseded` by AT-021 in the registry, but this test still lives in `test_f02_llm_providers.py`. See Conflicts. | The same test asserts "Key accepted — choose a model" and that the model dropdown appears. |
| C1: same status change, "The provider and key fields keep what was typed after a check, as today (Fixes C1)." | AT-019: `test_f18_provider_valid_key_keeps_the_typed_values` (expects "Valid"). `test_f18_provider_rejected_key_stays_in_the_field` is unchanged. The Mealie tests in this file are unchanged ("Test connection" stays). | The valid-key test asserts the new status text and that only the status/model area is replaced and the typed values are kept. |
| C1: "the add form still has no model field before a check. The dropdown appears after a successful check." | AT-021: `test_f20_add_form_offers_a_picker_and_no_model_field`. The PRD lists it as affected, but its assertions (no model input or select before a check) still hold. | The same test, kept and extended to assert that a `model` select appears after a successful check. |
| C1: "The fixed preference list is removed." and "AT-022 (all four tests): replaced by the examples in C1, N1 and C2." Covers the first-preferred, second-preferred and none-available tests, the "None of the models Mealie Manager uses are available to this Anthropic key" message, and "settings never show a model field". | AT-022: `test_f21_first_preferred_model_is_chosen_and_used`, `test_f21_second_preferred_model_is_used_when_only_it_is_available`, `test_f21_no_preferred_model_available_is_an_error_and_saves_nothing`, `test_f21_settings_never_show_a_model_field`. | New tests for the C1 examples (dropdown newest first with the recommended one selected, choose another model and Save, bad key with no dropdown, key with no chat models with Save disabled), the N1 recommendation examples, and the C2 examples (card model, Change model, Cancel, rejected stored key). |
| C2: "the card also shows **Model: <model>** and a **Change model** button … **Save** stores the new choice and **Cancel** changes nothing." Today the only way to change the model is to remove and re-add. | AT-021: the card assertions in `test_f20_saved_provider_is_a_card_and_no_other_can_be_added` (card text) get an added `Model:` line and Change model button. The PRD lists AT-021 under C2 but gives no per-test list. | The card tests keep their existing assertions. New C2 tests cover Change model, Save, Cancel and a rejected stored key. |
| C3: "The model no longer exists (404): '<Provider> no longer offers <model>. Choose another model in Settings.'" replaces "<Provider> doesn't offer the model Mealie Manager uses (<model>)". | AT-027: `test_f26_missing_model_gives_a_clear_message_and_the_plan_still_shows`. | The test is replaced by the C3 404 example, "Anthropic no longer offers claude-haiku-4-5. Choose another model in Settings.", with the plan still shown. |
| C3: "The provider rejects the request as invalid (400) during web search or classification: '<model> can't be used to search the web. Choose another model in Settings.'" Today a 400 shows "<Provider> returned an error (<status>)". | AT-027: no existing test covers a 400 on the model. | A new test for the OpenAI 400 example, with the plan still shown. |

Tests not listed in this table are not to be superseded. In particular, the unchanged examples in AT-009 (rejected key, masked key, AI-disabled notice) and AT-027's `test_f26_web_search_uses_the_chosen_model_and_returns_suggestions` must keep passing. The last one asserts `model == "m1"` from the removed preference list, so its fixture and setup need updating without superseding the test. See Risks.

## New Behaviour

- **N1, recommended model.** Per-provider chat-model filters and the recommendation rules from the PRD table:
  - Anthropic: the newest id containing `haiku`.
  - OpenAI: ids starting `gpt-` or `o<digit>`, excluding `audio`, `realtime`, `tts`, `transcribe`, `image`, `embedding` and `search`. The newest `mini`, but not `nano`.
  - Gemini: models that support content generation. The newest `flash-lite`, else the newest `flash`.
  - "Newest" uses the provider's created date where the list has one, otherwise the id as text, highest first.
  - If nothing matches, nothing is labelled "(recommended)" and the first model is selected.
  - The adapter `list_models()` needs to expose created dates and, for Gemini, the supported-methods information. Where needed, the model recommendation function replaces `pick_model`.
- **Model dropdown flow.** Check key renders a **Model** dropdown labelled "(recommended)". Save is disabled until a check has succeeded. The empty-list status is "This <Provider> key can't use any chat models".
- **Provider card.** Shows "Model: <model>", **Change model** (re-fetches with the stored key, current model selected, Save and Cancel) and, when no model is stored, "Model: none chosen" with **Choose model**.
- **No model chosen.** Web search and classification are off, and the plan page shows "Choose a model for <Provider> in Settings to find recipes on the web".
- **N2, one-time tag re-read.** The first plan generation after this release re-reads every recipe's tags and categories from Mealie and updates the saved copy. A persisted flag records that this is done, so later generations return to re-reading only changed recipes (requires an Alembic revision). Examples: "Garlic sauce" tagged `Not a meal` is never in the first plan after the upgrade, and the second generation makes no re-read requests for unchanged recipes.
- **Fakes and tests.** `FakeFinder` / `fake_llm` needs per-model created dates and model-kind data, per-model 400 and 404 behaviour, and a request counter for recipe re-reads in `FakeMealie`. New acceptance files are needed for the model picker (C1, C2, N1), the model errors (C3) and N2.
- **Docs.** The message wording and the "no model field" and "app picks from PREFERRED_MODELS" statements in `AGENTS.md`, ADR-007, ADR-011 and ADR-013 need amending in the architecture phase.

## Conflicts

1. **AT-009 is already superseded.** The PRD names `test_f02_valid_key_shows_valid` under AT-009. The registry marks AT-009 `superseded_by = "AT-021"` (increment 3), yet the test is still in `tests/acceptance/test_f02_llm_providers.py`. I have listed it as written. The orchestrator or factory should confirm whether an already-superseded entry can authorise changing a test in its file. If it can't, the change must be tracked under a new registry entry for the file. I have not changed the registry.
2. **Save without a prior check.** The PRD says Save is disabled in the UI until a check has succeeded. It doesn't say what the server does with a direct `POST /settings/providers/<provider>` carrying only `api_key`, which is how `link_provider` and `test_f20_saved_provider_is_a_card…` link a provider today. Reading chosen: keep the route and its existing behaviour where it still makes sense (the Compatibility section says to keep routes and `data-testid`s). The server accepts a POST with no model. It saves the provider and key, shows "Model: none chosen" and keeps AI off. It does not fall back to a preference list. The AT-021 tests that are not listed (card, remove, "linked provider is the one used") and every other test that links a provider (for example `fake_finder.calls[-1].provider == "gemini"`) therefore need `link_provider` in `tests/acceptance/helpers.py` to do a check and choose a model. That is a helper change, not a change to those tests' assertions.
   **Resolved at the checkpoint (human decision):** a save with no model still checks the key first. A rejected key is not stored and shows "<Provider> rejected the API key", as for Check key. Only an accepted key is saved with "Model: none chosen". This needs an acceptance test.
3. **No lazy model pick for existing providers.** ADR-011 says the first plan after the upgrade with `chosen_model IS NULL` picks a model automatically. The PRD's Compatibility section says a provider with no stored model stays off until the user chooses one. The PRD is explicit, so the new rule applies, and it needs an ADR-011 amendment. This doesn't remove an acceptance test. Any integration test of the lazy pick should be updated.
4. **Binding ADRs and AGENTS.md describe the old design** (app-picked model, "there is no model field", status exactly "Valid", `PREFERRED_MODELS`). The PRD overrides these explicitly in C1. The text and ADRs still need amending, and no behaviour is kept for them.
5. **"Test connection" for Mealie** stays as it is (PRD Out of Scope), so AT-001 and the Mealie parts of AT-019 and AT-020 are untouched.

## Assumptions

- "(assumed wording)" strings in the PRD are used verbatim: the no-chat-models status, the 404 message, and the "Choose a model for <Provider> in Settings…" plan notice.
- The existing routes (`/settings/providers/<p>/test`, `/settings/providers/<p>`, `/settings/providers`, `/remove`, `/delete`) and the `data-testid`s (`provider-<name>-status`, `provider-model`, `provider-card`, `provider-picker`, `provider-remove`) stay. New `data-testid`s are needed for the dropdown, Change model, Choose model, Save and Cancel, and these are added to the design standard.
- The Gemini "supports content generation" filter reads `supportedGenerationMethods` containing `generateContent`.
- The 400 message applies to web search and classification calls on the chosen model. Check-key and list-models calls keep their existing errors.
- The one-time re-read flag is stored in the database (a settings or meta row) and set only after a fully successful refresh. A failed refresh leaves it unset so it is retried.
- The "newest first" order for the dropdown is the same ordering used to find the recommended model.
- Existing stored models stay valid and are displayed on the card unchanged.

## Risks

- **Test fixtures depend on the removed list.** `tests/conftest.py` sets Overrides with preferred Anthropic models `("m1", "m2")`, and several tests assert `model == "m1"` (`test_f26_web_search_uses_the_chosen_model…`, `test_f21…`, unit tests such as `test_pick_model.py`, and the `provider_service`, `plan_discovery_routes` and `suggestion_service` integration tests). Removing the list breaks them. The fake finder's default model list and the `link_provider` helper must produce a deterministic recommended model. Rewriting those assertions risks silently weakening unlisted tests.
- **Registry gap** (Conflicts 1): AT-009 may not be a valid carrier for the `test_f02` change.
- **Provider API differences.** The OpenAI list has no reliable model-type field, so the filter rules are string-based. Gemini and Anthropic created-date fields vary. If the `created` data is missing, falling back to string order could recommend the wrong "newest". Adapter tests need respx fixtures for each provider's list shape.
- **The recommended model may not support web search.** The PRD accepts this (Out of Scope) and relies on the C3 message and the live smoke test with real keys.
- **N2 on large libraries.** Re-reading every recipe once on the first plan can be slow or hit Mealie errors partway. The flag must be set only on full success, and a failure must not block plan generation.
- **Direct-POST behaviour** (Conflict 2) means a provider can be saved with no model through the API. The UI prevents this, but the plan page notice must handle it.
