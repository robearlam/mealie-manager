# T020 — Live provider smoke tests
Epic: E7
Milestone: M2
Depends on: T012
Size: S
Priority: 30
Acceptance tests: None

## Summary

Run each real provider's web-search tool by hand to confirm the default models and the tool shapes
before release (ADR-003, ADR-007, intake risk).

## Scope

In scope:
- `tests/smoke/test_llm_providers.py`, `@pytest.mark.smoke`, one test per provider. Each reads its
  key from `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `GEMINI_API_KEY` and skips when unset. It builds
  the adapter through the registry, calls `check_key`, then `find_recipe_urls` for three
  ingredients, and asserts only that the result is a list of `http(s)` URLs, no more than asked.
- A short section in the README: how to run `uv run pytest -m smoke`, which variables, and that it
  costs money.
- A note in the task's notes file recording which default model names were confirmed or changed. If
  one needs changing, change the constant in `config.py` and the registry test together.

Out of scope: running smoke tests in CI.

## Acceptance Criteria

- [ ] `factory/validate all` does not collect or run any smoke test.
- [ ] With no keys set, `uv run pytest -m smoke` reports skips, not failures.
- [ ] The smoke tests import only the registry and `config`, not SDKs directly.
- [ ] `factory/validate all` passes.

## Notes

The factory has no provider keys, so Build cannot run these. The task is done when the files and
README exist and the unset-key path skips; a human runs them with real keys before release and
records the result in the notes.
