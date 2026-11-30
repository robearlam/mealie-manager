# T011 Build: LLM adapter layer and Anthropic

Run: RUN-2026-11-30-T011-BUILD

## Summary

Added the LLM adapter layer under `src/mealie_manager/clients/llm/`:

- `base.py`: `RecipeUrlFinder` protocol, `LlmError`, `LlmAuthError`, `LlmUnavailableError`, `build_prompt` and `parse_recipe_urls` (JSON `urls` object first, regex fallback, URLs only, de-duplicated).
- `anthropic.py`: `AnthropicUrlFinder` using the Messages API with the `web_search_20250305` server tool, 60 s timeout, `max_retries=0`, `blocked_domains` only when domains are given, key-free `repr`, SDK errors mapped to the typed errors.
- `registry.py`: `ProviderSpec`, `PROVIDERS` (anthropic only), `provider_spec`, `create_finder`, `UnknownProviderError`.
- `config.py`: `DEFAULT_ANTHROPIC_MODEL`, `DEFAULT_OPENAI_MODEL`, `DEFAULT_GEMINI_MODEL`, `DEFAULT_MODELS`.

Deviation from the plan (test tooling only): the locked `anthropic` SDK is built on `httpx2`, not `httpx`. A first attempt with `respx` (default and `using="httpx"`) did not intercept requests and a real call reached the network (rejected with 401, no data sent beyond a fake key). I replaced `respx` with an optional keyword-only `http_client: httpx2.Client | None` on `AnthropicUrlFinder.__init__` and tests pass an `httpx2.Client` with `httpx2.MockTransport`; an unmocked request raises. No dependency added (`httpx2` comes with `anthropic`). The registry default-model test checks `finder.model` rather than a request body, because `create_finder` does not take a client. The key header assertion was dropped because the SDK redacts it in the request headers.

Plan mentioned `factory-verify` was not run on the plan; headings of this record were checked against `factory-verify headings build.md`.

## Files Changed

- `src/mealie_manager/config.py`
- `src/mealie_manager/clients/llm/__init__.py` (new)
- `src/mealie_manager/clients/llm/base.py` (new)
- `src/mealie_manager/clients/llm/anthropic.py` (new)
- `src/mealie_manager/clients/llm/registry.py` (new)
- `tests/unit/test_llm_reply_parser.py` (new)
- `tests/unit/test_llm_prompt.py` (new)
- `tests/unit/test_llm_registry.py` (new)
- `tests/unit/test_llm_layering.py` (new)
- `tests/integration/test_llm_anthropic.py` (new)

No CI changes.

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (mypy strict, no issues in 137 source files); test pass, 804 passed, 41 skipped (pending acceptance and contract tests), 0 failed.
- Earlier rounds: round 1 failed (respx did not intercept the SDK's httpx2 transport); round 2 failed typecheck (`func-returns-value` in a test); round 3 passed. Within the 3-round limit.

## Acceptance Tests Enabled

None. The plan lists no AT for this task (AT-009 / F02 is delivered by T017). No change to `factory/backlog/acceptance.toml`.

## Assumptions and Follow-ups

- Tool type `web_search_20250305` and default model `claude-sonnet-4-5` are unverified against the live API. The SDK emits a deprecation warning for `claude-sonnet-4-5` (end-of-life 2026-11-30, today). T020 or T013 should pick a current default model; the constant lives in `config.py`.
- A `pause_turn` reply is parsed as-is (fewer or no URLs); continuation is deferred to T020.
- T012's OpenAI and Gemini tests should check whether their SDKs use `httpx` or another client before relying on `respx`.
