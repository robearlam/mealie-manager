# T012 Build: OpenAI and Gemini adapters

Run: RUN-2026-11-30-T012-BUILD

## Summary

- Added `OpenAiUrlFinder` (Responses API, `web_search` tool, `max_retries=0`, 60 s timeout) and `GeminiUrlFinder` (`generate_content` with `Tool(google_search=GoogleSearch())`, 60 s timeout, no retry options so one attempt per call). Both reuse `build_prompt`, `parse_recipe_urls`, `LlmAuthError` and `LlmUnavailableError`.
- Registered `openai` ("OpenAI", `DEFAULT_OPENAI_MODEL`) and `gemini` ("Gemini", `DEFAULT_GEMINI_MODEL`) in `PROVIDERS`.
- Gemini findings from the SDK source and tests:
  - The SDK's default API version is `v1`, which lacks the search tool and the plan's `/v1beta/...` paths. The adapter sets `api_version="v1beta"`. A first test run failed on this, and it was fixed.
  - With no `retry_options` the SDK makes one attempt (`retry_args(None)` is a single-attempt stop). A test confirms one request on a 500, and one on a timeout.
  - The SDK does not wrap transport errors in the sync path. The adapter catches `httpx.TransportError` and `httpx2.TransportError` (the SDK's default client is httpx2 when installed; tests inject httpx). No bare `except Exception`.
  - Tests intercept the SDK through `HttpOptions.httpx_client` with an `httpx.MockTransport`, test code only. A test shows an unrouted request reaches the handler and raises.
  - A 400 with `error.details[].reason == "API_KEY_INVALID"` maps to `LlmAuthError`; other 400s map to `LlmUnavailableError`.
- Excluded domains go in the prompt only for both providers (neither tool has a block list).

## Files Changed

- `src/mealie_manager/clients/llm/openai.py` (new)
- `src/mealie_manager/clients/llm/gemini.py` (new)
- `src/mealie_manager/clients/llm/registry.py`
- `tests/integration/test_llm_openai.py` (new)
- `tests/integration/test_llm_gemini.py` (new)
- `tests/unit/test_llm_registry.py`

No dependency changes and no CI changes.

## Validation Evidence

- `uv run --locked pytest tests/integration/test_llm_gemini.py tests/integration/test_llm_openai.py tests/unit/test_llm_registry.py -q`: 65 passed.
- `factory/validate all` (final run): PASS 3/3.
  - lint: pass (146 files formatted).
  - typecheck: pass (mypy strict, 141 source files).
  - test: 862 passed, 41 skipped (pending acceptance tests and contract tests without `MEALIE_TEST_URL`).
- An earlier `factory/validate all` run failed (two mypy `func-returns-value` errors in the new tests, and Gemini tests hitting `/v1/` instead of `/v1beta/`). Both were fixed in the same pass (one validate-fix round).
- `tests/unit/test_llm_layering.py` walks `clients/llm/*.py`, so it covers the new files and passes.

## Acceptance Tests Enabled

None. The task lists no acceptance tests; F02 and F06 acceptance tests wait on T013 and T017.

## Assumptions and follow-ups

- `httpx2` is still not declared in `pyproject.toml`. It is installed transitively (used by `anthropic.py` since T011, and imported by both new adapters). I did not run `uv add httpx2` because the plan allows it only if validation needs it, and it does not. T011's follow-up still stands.
- `gpt-5` and `gemini-2.5-flash` are unverified placeholders. T020's live smoke test confirms tool shapes and model names.
- OpenAI `check_key` uses `models.list()` with no limit (the SDK has none); it returns one page, which is one request.
- Excluded domains are advisory in the prompt for OpenAI and Gemini; T017's deny check before any fetch is the real guarantee.
