# T032 Build: Single provider and app-chosen model

Run: RUN-2026-12-01-T032-BUILD.

## Summary

At most one AI provider is linked, and the app picks its model. There is no model field and no "active" provider.

- `config.PREFERRED_MODELS` replaces the `DEFAULT_*` models (two names per provider, lightest first, bare names). `Overrides.preferred_models` feeds `app.state.preferred_models`.
- `clients/llm/base.py` gains `LlmModelNotFoundError`, `pick_model`, `require_model` and `list_models()` on the `RecipeUrlFinder` port. All three adapters take `model: str | None`, implement `list_models()` (Anthropic and OpenAI read the first page; Gemini reads the first page and strips `models/`), build `check_key` on it, and map a 404 on the search call to `LlmModelNotFoundError`. A 404 on listing stays `returned an error (404)`.
- `registry.py` has no default model; `create_finder(name, key, model=None)` passes the model as given.
- `ProviderService` is rewritten: `test` and `save` list models and pick; `save` refuses a second provider (`refused=True`); `delete` unlinks; `linked_name()` replaces `active_name()`; `finder()` replaces `active_finder()` and picks and stores a model on first use when `chosen_model` is NULL.
- `SuggestionService.discover` calls `finder()` inside its `try`, so a failed pick or a model 404 becomes the `discovery-status` text and the plan still shows.
- Migration `0007` creates `recipe_classifications` and `ingredient_classifications`, adds `recipe_cache.tags`, `plans.classification_failed` and `llm_providers.chosen_model`, and drops `llm_providers.model` and `app_settings.active_provider`. The upgrade keeps only the active provider's row (a lone row with none active is kept; several rows with none active are all deleted). ORM models added; no repositories for the new tables (T033).
- Settings: `/settings/providers/active` is gone (404 through the `{provider}` route). Save and Test take `api_key` only; a stray `model` field is ignored. The Test and Save responses show `provider-model`. Only the linked provider's section renders; with none linked all three show. A linked row with no model shows a plain hint.
- Test support: `FakeUrlFinder` has `available_models`, `model_missing`, `preferred_models` and `list_models()`; `conftest.py` has `TEST_PREFERRED_MODELS` (`m1`/`m2`, `o1`/`o2`, `g1`/`g2`); `link_provider(client, provider, api_key)` lost `model` and `active`.

The `PREFERRED_MODELS` names are best guesses; T039's live smoke test confirms them. Anthropic may return dated ids, in which case an exact alias match would fail for real keys.

## Files Changed

Source:
- `src/mealie_manager/config.py`, `main.py`, `messages.py`
- `src/mealie_manager/clients/llm/{base,registry,anthropic,openai,gemini}.py`
- `src/mealie_manager/db/{models,repositories}.py`
- `src/mealie_manager/db/migrations/versions/0007_classification_single_provider.py` (new)
- `src/mealie_manager/services/{providers,suggestion}.py`
- `src/mealie_manager/web/deps.py`, `web/routes/settings.py`
- `src/mealie_manager/web/templates/partials/{ai_providers,provider_section}.html`

Tests and support:
- `tests/conftest.py`, `tests/fakes/fake_llm.py`, `tests/acceptance/helpers.py`
- `tests/acceptance/test_f02_llm_providers.py` (two superseded tests deleted, model field dropped from posts), `tests/acceptance/test_f26_model_errors.py` (skip markers removed)
- `tests/integration/{test_migrations,test_provider_service,test_provider_routes,test_settings_routes,test_suggestion_service,test_plan_discovery_routes,test_llm_anthropic,test_llm_openai,test_llm_gemini}.py`
- `tests/unit/{test_llm_registry,test_smoke_layout}.py`, `tests/unit/test_pick_model.py` (new)
- `tests/smoke/test_llm_providers.py`, `tests/browser/test_suggestions.py`
- `factory/backlog/acceptance.toml` (AT-027 enabled)

## Validation Evidence

- `factory/validate all`: PASS (3/3).
  - lint (`ruff check` and `ruff format --check`): PASS, 183 files formatted.
  - typecheck (`mypy` strict): PASS, 178 source files.
  - test (`pytest`): PASS, 1129 passed, 103 skipped (pending acceptance tests and contract tests without `MEALIE_TEST_URL`), 3 deselected (smoke).
- `grep` for `active_provider|active_finder|default_model|DEFAULT_.*MODEL|set_active|active_name` in `src` and `tests`: only the migrations and their tests, plus the test that the `/active` route is gone.
- One earlier test failure was fixed within this pass: a blank key on re-save re-encrypted the key instead of keeping the stored ciphertext.

## Acceptance Tests Enabled

- AT-027 (`tests/acceptance/test_f26_model_errors.py`, both tests): `skip` lines removed, `enabled = true` in `factory/backlog/acceptance.toml`. Both pass.
- AT-009 to AT-013, AT-015, AT-016 and AT-018 keep passing. AT-021 and AT-022 stay pending (T034, T033).

## Assumptions and follow-ups

- `test_f02_*` tests: the two superseded tests were deleted as planned; in the remaining two the `"model": ""` form field was removed from the POST payload (the assertions are unchanged).
- `NoModelAvailableError` is a small `LlmError` subclass in `services/providers.py` so `discover` and `finder()` can handle it with the other LLM errors.
- `tests/unit/test_smoke_layout.py` allow-list now includes `mealie_manager.clients.llm.base` because the smoke test uses `pick_model`.
- No CI changes. No new dependencies.

## Standards Additions

- `data-testid="provider-model"`: the model the app picked (`Model: <name>`), shown after Test, Save, or when a linked row has a chosen model. Removed test ids: `active-provider`.
- Error code and message: `error-provider` now carries "Remove `<Provider>` before linking another provider" (422).
- New env-free config constant `config.PREFERRED_MODELS`; test override `Overrides.preferred_models`.
