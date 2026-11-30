# T013 Build: Provider settings

Run: RUN-2026-11-30-T013-BUILD. Commit: d4c040e on `task/T013-provider-settings`.

## Summary

Built the plan's slices in order.

- **Data.** Migration `0006_llm_providers` adds the `llm_providers` table. It has `LlmProvider` in `db/models.py`, `LlmProviderRepository` and `SettingsRepository.set_active_provider`.
- **Service.** `services/providers.py` has `ProviderService` (`views`, `active_name`, `save`, `test`, `delete`, `set_active`, `active_finder`) and the `FinderFactory` type.
  - Save never calls `check_key` and never activates the provider.
  - A blank key keeps the stored one.
  - A blank model, or one equal to the default, is stored as NULL.
  - The service resolves the model before calling the factory.
  - Test makes one `check_key` call and writes nothing.
- **Seam.** `Overrides.finder_factory` and `app.state.finder_factory` (default `create_finder`). `deps.get_provider_service` and `ProviderServiceDep`.
- **Routes.** Four POST routes in `web/routes/settings.py`: `/active` (declared first), `/{provider}`, `/{provider}/test`, `/{provider}/delete`.
  - An unknown name gives 404.
  - A missing key gives 422 `error-api_key`.
  - An unlinked provider on `/active` gives 422 `error-provider`.
  - Rejected or unavailable keys give 200 with the message in `provider-<name>-status`.
  - The five existing handlers take `ProviderServiceDep` because the page now includes the section.
  - The test route handler is named `check_provider_key`, because ruff's pytest rule PT028 flags a function named `test_*` that has default arguments.
- **UI.** New `partials/ai_providers.html` and `partials/provider_section.html`, included in `pages/settings.html`. Every provider form swaps `#ai-providers`.
- **Messages.** Added to `messages.py`, as the plan lists.
- **Test fakes.** `FakeLlmAuthError` is removed. `FakeUrlFinder` raises the real `LlmAuthError` with the registry display name and records `key_checks`. The `app` fixture wires `fake_finder` through the finder factory.
- **Carry-forward decisions** from `factory/decisions.md` ("T013 plan") are followed. Key save does not activate the provider. A model equal to the default is stored as NULL. The Anthropic default model constant is unchanged.
- **Headings.** `factory-verify headings build.md` returned Summary, Files Changed, Validation Evidence and Acceptance Tests Enabled. This record uses those four.

## Files Changed

New:
- `src/mealie_manager/db/migrations/versions/0006_llm_providers.py`
- `src/mealie_manager/services/providers.py`
- `src/mealie_manager/web/templates/partials/ai_providers.html`
- `src/mealie_manager/web/templates/partials/provider_section.html`
- `tests/integration/test_provider_service.py`
- `tests/integration/test_provider_routes.py`

Edited:
- `src/mealie_manager/db/models.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/main.py`
- `src/mealie_manager/messages.py`
- `src/mealie_manager/web/deps.py`
- `src/mealie_manager/web/routes/settings.py`
- `src/mealie_manager/web/templates/pages/settings.html`
- `tests/conftest.py`
- `tests/fakes/fake_llm.py`
- `tests/unit/test_fake_llm.py`
- `tests/integration/test_migrations.py` (new table in `EXPECTED`, head "0006", a row-roundtrip test)

No dependency, CI workflow or `app.css` change.

## Validation Evidence

- `factory/validate all`: PASS (3/3).
  - lint: pass (ruff check and format, 153 files).
  - typecheck: pass (mypy strict, 148 source files).
  - test: 923 passed, 41 skipped, 3 deselected. The skips are the pending acceptance tests and the contract tests (`MEALIE_TEST_URL` not set).
- An earlier `factory/validate all` in this pass failed lint (PT028 on the route name `test_provider`, PT018 on compound asserts) and typecheck (three test typing errors). All were fixed in the same pass, and the run above is the clean re-run.
- Slice 5, the first three F02 acceptance tests with the skip markers removed locally: `uv run pytest tests/acceptance/test_f02_llm_providers.py` gave 3 passed, 3 skipped. I then restored the markers. `git diff --stat -- tests/acceptance/test_f02_llm_providers.py` is empty, and the file is not in the commit.
- New tests: 25 service tests, 31 route tests, 2 new fake-llm unit tests (plus one rewritten) and 1 migration test.

## Acceptance Tests Enabled

None, as the plan says. AT-009 (`tests/acceptance/test_f02_llm_providers.py`) is delivered by T017. This task only showed that its first three tests pass with the markers removed. The markers are back byte for byte, and `factory/backlog/acceptance.toml` is unchanged.

Assumptions and follow-ups:
- The default Anthropic model (`claude-sonnet-4-5`, flagged past end of life in T011 QA) is unchanged. T017 or the T020 live run must confirm a replacement. The Test button's `check_key` does not use the model.
- The shared `fake_finder` is mutated by the factory, so it holds only the last provider, model and key. T017 tests should assert on `fake_finder.calls`.
- `ProviderService.save` and `test` strip whitespace from the key.
- The `ai-disabled-notice` and calling the finder from a plan are T017's work.
