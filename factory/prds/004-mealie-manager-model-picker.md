# Change PRD — Mealie Manager: Choose the model from the key's own list

## Goal

Linking an AI provider fails with "None of the models Mealie Manager uses are available to this Anthropic key". The app picks a model from a list of names fixed at build time. That list goes stale, and it is the second time this has broken linking. Instead, when the user checks a key, the app asks the provider which models that key can use and shows them in a dropdown. A recommended light model is selected by default, picked by model family rather than by exact name, so new releases need no code change. The user can choose any model, and can change it later without removing the provider.

This change also makes Mealie tags that were already on recipes before the last upgrade take effect, without the user having to edit each recipe.

## Changes to Existing Features

### C1. "Test" becomes "Check key", and it loads the key's models (Fixes C3, N1 — AT-009, AT-019, AT-021, AT-022)

- **Today:** the "Add AI provider" form has a provider picker, an API key field, and **Test** and **Save** buttons. A good key shows "Valid". On Test or Save the app picks the first model of a fixed build-time preference list that the key can use. If none is available, it shows "None of the models Mealie Manager uses are available to this <Provider> key" and saves nothing. There is no model field.
- **New:**
  - The **Test** button is renamed **Check key**.
  - With a good key, the status reads "Key accepted — choose a model". A **Model** dropdown appears, listing the key's chat models newest first, with the recommended one (N1) selected and labelled "(recommended)".
  - **Save** is disabled until a check has succeeded, and saves the provider, the key and the selected model.
  - The provider and key fields keep what was typed after a check, as today (Fixes C1).
  - A rejected key shows "<Provider> rejected the API key" as today, with no dropdown.
  - If the key works but its list has no chat models, the status reads "This <Provider> key can't use any chat models" (assumed wording), with no dropdown, and Save stays disabled.
  - The fixed preference list is removed.
- **Example:** pick Anthropic, enter a good key, press Check key. The key's models are `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5` and `claude-haiku-4-5` → "Key accepted — choose a model", and a dropdown of those four newest first, with `claude-haiku-5-5 (recommended)` selected. Choose `claude-sonnet-5-5` and Save → the card shows the model `claude-sonnet-5-5`, and web search and classification use it.
- **Example:** a bad key → "Anthropic rejected the API key", no dropdown, and Save disabled.
- **Example:** a key whose list contains only embedding and audio models → "This OpenAI key can't use any chat models", no dropdown, and Save disabled.
- **Affected tests:**
  - AT-009 `test_f02_valid_key_shows_valid` and AT-019's provider check: "Valid" becomes "Key accepted — choose a model".
  - AT-021 `test_f20_add_form_offers_a_picker_and_no_model_field`: the add form still has no model field before a check. The dropdown appears after a successful check.
  - AT-022 (all four tests): replaced by the examples in C1, N1 and C2.

### C2. The provider card shows the model and lets the user change it (Fixes C3 — AT-021)

- **Today:** the provider card shows the provider name, `••••` + last 4 of the key, and Remove (with its confirm step). The model is shown in `provider-model`, and the only way to change it is to remove and re-add the provider.
- **New:** the card also shows **Model: <model>** and a **Change model** button. Change model fetches the key's model list again with the stored key and shows the same dropdown, with the current model selected. **Save** stores the new choice and **Cancel** changes nothing. Remove and its confirm step are unchanged.
- **Example:** the card shows `Model: claude-haiku-5-5`. Change model, choose `claude-sonnet-5-5`, Save → the card shows `Model: claude-sonnet-5-5`, and the next web search uses it.
- **Example:** Change model, then Cancel → the card still shows `claude-haiku-5-5`.
- **Example:** the stored key is now rejected when Change model fetches the list → "Anthropic rejected the API key". The card and its stored model are unchanged.

### C3. A model that can't do the job gets a clear message (Fixes C7 — AT-027)

- **Today:** a 404 for the model shows "<Provider> doesn't offer the model Mealie Manager uses (<model>)". Other errors show "<Provider> returned an error (<status>)".
- **New:** because the user chose the model, the messages say to choose another:
  - **The model no longer exists (404):** "<Provider> no longer offers <model>. Choose another model in Settings." (assumed wording)
  - **The provider rejects the request as invalid (400) during web search or classification:** "<model> can't be used to search the web. Choose another model in Settings." The commonest cause is a model without the web-search tool.
  - In both cases the plan is still shown from the library, as today.
- **Example:** a mocked Anthropic answering 404 for `claude-haiku-4-5` → "Anthropic no longer offers claude-haiku-4-5. Choose another model in Settings.", and the plan is shown.
- **Example:** a mocked OpenAI answering 400 to a web-search request → "gpt-x can't be used to search the web. Choose another model in Settings.", and the plan is shown.

## New Features

### N1. The recommended model

The app recommends one model from the key's list, by family rather than by exact name:

| Provider | Chat models listed | Recommended |
|---|---|---|
| Anthropic | every model the list returns | the newest whose id contains `haiku` |
| OpenAI | ids starting `gpt-` or `o` followed by a digit, except those containing `audio`, `realtime`, `tts`, `transcribe`, `image`, `embedding` or `search` | the newest whose id contains `mini` (not `nano`) |
| Google Gemini | models that support content generation | the newest whose id contains `flash-lite`, else the newest containing `flash` |

- "Newest" means the provider's created date where the list gives one, otherwise the id compared as text, highest first. (assumed)
- If no model matches the family, nothing is labelled recommended and the first model in the list is selected.

**How you'd know it works** (provider APIs mocked):
- Anthropic models `claude-haiku-4-5` (older) and `claude-haiku-5-5` (newer), plus `claude-sonnet-5-5` → `claude-haiku-5-5` is recommended.
- OpenAI models `gpt-6`, `gpt-6-mini`, `gpt-6-nano`, `text-embedding-3-large` and `gpt-6-realtime` → the dropdown lists `gpt-6`, `gpt-6-mini` and `gpt-6-nano`, and `gpt-6-mini` is recommended.
- Gemini models `gemini-3-flash` and `gemini-3-flash-lite` → `gemini-3-flash-lite` is recommended.
- Anthropic models `claude-opus-5-5` and `claude-sonnet-5-5` only → no model is labelled recommended, and `claude-opus-5-5` is selected.

### N2. Mealie tags already on recipes are read once after the upgrade

The app keeps a saved copy of the recipe library and only re-reads a recipe from Mealie when Mealie says it has changed. Tags that were on a recipe before the meal-fit upgrade are therefore not in the saved copy until the recipe is edited. After this change, the next plan generation re-reads every recipe's tags and categories from Mealie once. After that, the app goes back to re-reading only recipes that changed. (assumed: the one-time re-read happens on the first plan generation after this release, rather than as a migration.)

**How you'd know it works:**
- A recipe "Garlic sauce" is tagged `Not a meal` in Mealie and in the saved copy has no tags (as left by the previous release) → the first plan after the upgrade never contains Garlic sauce, without the recipe being edited in Mealie.
- The second plan generation after the upgrade makes no re-read requests for unchanged recipes.

## Compatibility

- Breaking changes to the settings provider forms are allowed. Keep the existing routes and `data-testid`s where they still make sense, as increment 3 did.
- **Existing data:**
  - A linked provider keeps its key and its stored model, shown on the card.
  - A linked provider with no stored model (its earlier pick failed) shows "Model: none chosen" and **Choose model**. Until one is chosen, web search and classification are off, and the plan page shows "Choose a model for <Provider> in Settings to find recipes on the web". (assumed wording)
- No other data changes. The schema may need a flag recording that the one-time tag re-read (N2) has been done.

## Stack Changes

None.

## Delivery Milestones

One milestone.

## Out of Scope

- Checking in advance whether a model supports web search: the provider's model list doesn't say, so the user finds out through the C3 message.
- Showing prices or model descriptions in the dropdown.
- Linking more than one provider (unchanged).
- Changing the Mealie connection's "Test connection" button: it stays as it is.

## Environment

None new. The live smoke test, run by hand with real keys, should confirm the recommended model for each provider supports web search.
