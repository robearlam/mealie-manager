# T012 — OpenAI and Gemini adapters
Epic: E5
Milestone: M2
Depends on: T011
Size: M
Priority: 90
Acceptance tests: None

## Summary

The other two providers behind the same `RecipeUrlFinder` contract (PRD feature 2).

## Scope

In scope:
- `clients/llm/openai.py`: Responses API with the `web_search` tool; `check_key` lists models.
- `clients/llm/gemini.py`: `generate_content` with `Tool(google_search=GoogleSearch())`;
  `check_key` lists models. Use an injected `httpx` client or transport where the SDK allows it,
  otherwise a monkeypatched transport, so tests stay offline.
- Both adapters reuse T011's prompt builder, reply parser and error mapping; both registered in the
  registry with display names ("OpenAI", "Gemini") and the default model constants.
- `respx` (or transport-level) integration tests per adapter: good key, auth failure mapped to
  `LlmAuthError` ("OpenAI rejected the API key", "Gemini rejected the API key"), outage mapped to
  `LlmUnavailableError`, and the configured model name appearing in the request.
- A registry test that all three providers resolve and no fourth is accepted.

Out of scope: provider settings and routes (T013), calling the finder from a plan (T017).

## Acceptance Criteria

- [ ] All three registry entries build an adapter from `(api_key, model)`.
- [ ] Each adapter returns URLs only and discards any recipe text, tested per adapter.
- [ ] Auth failures read "<Provider> rejected the API key" for each provider.
- [ ] No real network in tests; `factory/validate all` passes.

## Notes

If the Gemini SDK cannot take an injected transport, record how the tests intercept it in the
task notes; the intercept lives in test code only.
