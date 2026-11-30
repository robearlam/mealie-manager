# T011 — LLM adapter layer and Anthropic
Epic: E5
Milestone: M2
Depends on: T010
Size: M
Priority: 100
Acceptance tests: None

## Summary

The `RecipeUrlFinder` contract, its errors, the provider registry and the Anthropic adapter, so
the rest of M2 can ask "an LLM" for recipe URLs without knowing which one (PRD features 2 and 6,
ADR-007).

## Scope

In scope:
- `clients/llm/base.py`: the `RecipeUrlFinder` protocol (`check_key`, `find_recipe_urls`),
  `LlmAuthError` (renders "<Provider> rejected the API key") and `LlmUnavailableError`, plus the
  shared reply parser: read `{"urls": [...]}` from the final text, fall back to extracting
  `http(s)://` URLs with a regex, discard every other part of the reply, return only URLs.
- The shared prompt text: ask only for URLs of existing recipe pages that use the given
  ingredients and avoid the excluded domains. It never asks for a recipe, ingredients or method.
- `clients/llm/registry.py`: maps `anthropic` to adapter class, display name and default model;
  default model constants in `config.py` (ADR-007 values, all three providers listed now so the
  registry shape is final; OpenAI and Gemini adapters arrive in T012).
- `clients/llm/anthropic.py`: sync SDK client, Messages API with the server `web_search` tool,
  `check_key` as one list-models call, 60 s timeout.
- `respx` integration tests for the Anthropic adapter: good key, 401 mapped to `LlmAuthError`,
  5xx and timeout mapped to `LlmUnavailableError`, a reply with JSON, a reply with prose and
  URLs only, a reply with recipe text and no URL (returns an empty list).
- Unit tests for the reply parser and prompt builder.

Out of scope: OpenAI and Gemini (T012), storing keys and routes (T013), calling the finder from
a plan (T017), live smoke tests (T020).

## Acceptance Criteria

- [ ] `find_recipe_urls` returns only `http(s)` URL strings; nothing else from the reply leaves the
      adapter (checked by a test whose reply contains a full recipe).
- [ ] A rejected key raises `LlmAuthError` whose message is "Anthropic rejected the API key".
- [ ] The model name passed to the adapter is the one sent in the request.
- [ ] No test makes a real network call; `clients/llm` imports nothing from `services` or `web`.
- [ ] `factory/validate all` passes.

## Notes

The SDK is already a dependency. Keep each provider's tool shape inside its own adapter file;
these shapes change often. The default model names are placeholders until the manual smoke test
(T020) confirms them.
