# T012 Plan: OpenAI and Gemini adapters

Run: RUN-2026-11-30-T012-PLAN. Task: `factory/backlog/tasks/T012-openai-and-gemini-adapters.md` (Epic E5, Milestone M2, depends on T011).

## Goal

Add the other two providers behind the `RecipeUrlFinder` contract that T011 created: an OpenAI adapter (Responses API with the `web_search` tool) and a Gemini adapter (`generate_content` with `Tool(google_search=GoogleSearch())`). Both reuse T011's `build_prompt`, `parse_recipe_urls` and the `LlmAuthError` and `LlmUnavailableError` types, and both are registered in `PROVIDERS` with display names "OpenAI" and "Gemini" and their default-model constants. Provider settings and routes (T013) and the call from a plan (T017) are out of scope (PRD F02 and F06, F09, ADR-007).

## Acceptance Criteria

1. `PROVIDERS` has exactly `anthropic`, `openai` and `gemini`. `create_finder(name, api_key, model)` builds an adapter for each, using the default model when `model` is blank or `None`. `provider_spec("<anything else>")` raises `UnknownProviderError`.
2. Display names are `Anthropic`, `OpenAI` and `Gemini`. Default models are `DEFAULT_OPENAI_MODEL` (`gpt-5`) and `DEFAULT_GEMINI_MODEL` (`gemini-2.5-flash`), already in `config.py`.
3. For each of OpenAI and Gemini, `find_recipe_urls` returns only de-duplicated `http(s)` URLs in reply order. A reply that is a full recipe plus one URL gives exactly that URL. A reply with no URL gives `[]` without an error. A reply `{"urls": [...]}` gives those URLs.
4. A 401 or 403 from `check_key` or `find_recipe_urls` raises `LlmAuthError` whose `str` and `user_message` are exactly `OpenAI rejected the API key` or `Gemini rejected the API key`. For Gemini, a 400 whose error status is `INVALID_ARGUMENT` with reason `API_KEY_INVALID` also maps to `LlmAuthError`, because Gemini answers a bad key that way.
5. A 5xx, 429, any other non-2xx status, a timeout or a connection failure raises `LlmUnavailableError`, with the status in the text when known. No message, `repr` or `__cause__` text shown to the user contains the API key or the response body.
6. `check_key` makes exactly one request, a models list call (OpenAI `GET /v1/models`, Gemini `GET /v1beta/models`), and returns `None` on success.
7. The constructor's `model` appears in the request: OpenAI as `model` in the `POST /v1/responses` JSON body, Gemini in the URL path `/v1beta/models/<model>:generateContent`. The OpenAI body has a `web_search` tool. The Gemini body has a `google_search` tool.
8. Each adapter makes one request per call (no SDK retries) with a 60 s timeout.
9. `repr` of each adapter shows the model and never the key.
10. No test makes a real network call. An unmocked request raises. `factory/validate all` passes.

Acceptance tests (AT-…) turned on: none. The task lists none, and F02's acceptance tests wait on T013 and T017.

## Design

Only the integration-contract design kind applies. No UI, route, data model or CLI change.

### Integration contracts

Both adapters have the same public shape as `AnthropicUrlFinder`:

```python
class OpenAiUrlFinder:
    def __init__(self, api_key: str, model: str, *, http_client: httpx2.Client | None = None) -> None
    model: str
    def check_key(self) -> None
    def find_recipe_urls(self, ingredients, count, exclude_domains) -> list[str]

class GeminiUrlFinder:
    def __init__(self, api_key: str, model: str, *, http_client: httpx.Client | None = None) -> None
    # same members
```

`PROVIDER_NAME` is `"OpenAI"` and `"Gemini"` in each file, and `TIMEOUT_SECONDS = 60.0`. The `http_client` argument exists only so tests can inject a mock transport. The registry builds adapters with `(api_key, model)`.

**OpenAI** (`clients/llm/openai.py`). It uses absolute imports, so `import openai` resolves to the SDK, as `anthropic.py` already does.
- Client: `openai.OpenAI(api_key=..., timeout=60.0, max_retries=0, http_client=http_client)`. The installed SDK's HTTP layer is `httpx2` (its `http_client` parameter is typed `httpx2.Client | None`), so tests use `httpx2.Client(transport=httpx2.MockTransport(...))`, the pattern from `tests/integration/test_llm_anthropic.py`. `respx` cannot intercept it.
- `check_key`: `client.models.list()`. The OpenAI SDK has no `limit`. The call returns a first page, which is a single request.
- `find_recipe_urls`: `client.responses.create(model=self.model, input=build_prompt(...), tools=[{"type": "web_search"}])`. The reply text is `response.output_text`, which the SDK builds from `output_text` items of `message` outputs only. Web-search call items and annotations are ignored, so search hits do not leak in. The result is `parse_recipe_urls(text)`.
- Error map `_translate`: `openai.AuthenticationError` or `PermissionDeniedError` gives `LlmAuthError("OpenAI")`. Any other `openai.APIStatusError` gives `LlmUnavailableError("OpenAI", exc.status_code)`. Any other `openai.APIError` (timeout, connection) gives `LlmUnavailableError("OpenAI")`. Each uses `raise ... from exc`.
- The Responses `web_search` tool only supports an allow-list filter, so excluded domains go in the prompt only. The T017 deny check still runs before any fetch.

**Gemini** (`clients/llm/gemini.py`):
- Client: `genai.Client(api_key=..., http_options=types.HttpOptions(timeout=60_000, httpx_client=http_client))`. The installed `google-genai` accepts an injected `httpx_client` (and accepts either `httpx` or `httpx2` clients in its type checks), so tests inject `httpx.Client(transport=httpx.MockTransport(...))` or use `respx`. Because the client is injected through the SDK's own option, no monkeypatching is needed. When `http_client` is `None`, `httpx_client` is left unset. The builder must confirm in a first test that an injected client is used and that an unmocked request raises.
- `check_key`: `client.models.list(config=types.ListModelsConfig(page_size=1))`. The SDK returns a lazy pager. The adapter pulls the first item with `next(iter(pager), None)` so exactly one HTTP request is made, and does not walk further pages.
- `find_recipe_urls`: `client.models.generate_content(model=self.model, contents=build_prompt(...), config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())]))`. The reply text is the concatenation of `text` parts of the first candidate only (`response.text` does this and returns `None` when no text, treated as `""`). Grounding metadata is ignored, so search-hit URLs never leak in. The result is `parse_recipe_urls(text)`.
- Error map `_translate`: `errors.APIError` with `code` 401 or 403 gives `LlmAuthError("Gemini")`. A `code` 400 whose `details` mention `API_KEY_INVALID` (read from the SDK's parsed `details`, by a string check on that one reason code) gives `LlmAuthError("Gemini")`. Any other `errors.APIError` gives `LlmUnavailableError("Gemini", code)`. Raw `httpx.TimeoutException`, `httpx.ConnectError` and the wider `httpx.TransportError` (the SDK does not wrap them) give `LlmUnavailableError("Gemini")`. The adapter also catches the `httpx2` equivalents if the SDK raises them. The builder decides this by running the timeout test with the client type used in production. No bare `except Exception`.
- Gemini API (not Vertex) does not support `exclude_domains` on `GoogleSearch`, so excluded domains go in the prompt only.
- If the SDK retries by default, the builder disables it through `HttpOptions(retry_options=HttpRetryOptions(attempts=1))`. Criterion 8 and a test enforce one request.

`clients/llm/registry.py` gains two `ProviderSpec` entries, `openai` (`display_name="OpenAI"`, `default_model=DEFAULT_OPENAI_MODEL`, `adapter=OpenAiUrlFinder`) and `gemini` (`display_name="Gemini"`, `default_model=DEFAULT_GEMINI_MODEL`, `adapter=GeminiUrlFinder`). The `adapter` type `Callable[[str, str], RecipeUrlFinder]` already accepts both, because the extra argument is keyword-only and optional.

## Approach

Each adapter is one file that mirrors `anthropic.py`: constructor, `__repr__` without the key, `check_key`, `find_recipe_urls` and a module-level `_translate`. Provider-specific tool shapes stay in their own file, per ADR-007. Prompt and parser stay in `base.py`, unchanged. Errors are caught narrowly (SDK error classes and the HTTP library's transport errors), never `except Exception`.

Files:
- new `src/mealie_manager/clients/llm/openai.py` and `gemini.py`
- edit `src/mealie_manager/clients/llm/registry.py` (two entries and imports)
- new `tests/integration/test_llm_openai.py` and `test_llm_gemini.py`
- edit `tests/unit/test_llm_registry.py`
- `tests/unit/test_llm_layering.py` already walks `clients/llm/*.py`, so it covers the new files. The builder checks that it does.

No new dependency: `openai`, `google-genai` and `respx` are already in `pyproject.toml`. If either adapter file needs `httpx2` or `httpx` for tests or types, `httpx` is already declared. `httpx2` is not declared, which T011's follow-ups already list, so the builder runs `uv add httpx2` only if that follow-up has not landed and `factory/validate all` needs it. The builder records this in the build notes.

## Slices

1. `openai.py` with `check_key`, `find_recipe_urls` and `_translate`, plus `tests/integration/test_llm_openai.py`.
2. `gemini.py` with the injected-client setup, one-request `check_key`, `find_recipe_urls` and `_translate`, plus `tests/integration/test_llm_gemini.py`. This slice first proves the injection and the retry setting with a failing-then-passing test, and records in the build notes how tests intercept the SDK (injected `httpx_client` with a mock transport, which is test code only).
3. Registry entries and the updated registry tests (all three resolve, no fourth is accepted).
4. Run the layering test, then `factory/validate all`.

## Test Plan

Both integration files copy the structure of `test_llm_anthropic.py`: a small fake API that routes `(method, path)` to a response or exception, records requests, and raises `AssertionError` on an unmocked request. OpenAI uses `httpx2`. Gemini uses `httpx`. Response bodies follow each SDK's real JSON shapes so the SDK parses them (OpenAI: `object: "response"`, `output` with a `message` item holding `output_text` content; Gemini: `candidates[0].content.parts[].text`).

| Criterion | Test |
|---|---|
| 3 | In each integration file: full recipe text plus one URL gives only the URL; recipe text with no URL gives `[]`; `{"urls": [...]}` gives the list; non-text items are ignored (OpenAI: a `web_search_call` item and annotation URLs; Gemini: `groundingMetadata` URLs and a non-text part) and text pieces are joined |
| 4 | 401 and 403 on `check_key` and on `find_recipe_urls` give `LlmAuthError` with the exact message (parametrised). Gemini only: 400 with `API_KEY_INVALID` gives `LlmAuthError`. Gemini 400 with a different reason gives `LlmUnavailableError` |
| 5 | 500, 429, 404 and 400 give `LlmUnavailableError` with `returned an error (<status>)`. A timeout and a connect error give `is unavailable`. The body marker and the key are absent from the message |
| 6 | `check_key` success makes exactly one request to the models path and returns `None`. The Gemini test responds with a body that has a `nextPageToken` and asserts no second request |
| 7 | OpenAI: body `model` equals the constructor value, `tools == [{"type": "web_search"}]`, and the prompt holds ingredients and excluded domains. Gemini: path contains the model, body `tools` has `google_search`, and the prompt text holds ingredients and excluded domains |
| 8 | One request recorded per call on a 500 (no retries); the client timeout is 60 s (assert on the SDK client's configured timeout, as T011's follow-up asks for Anthropic) |
| 9 | `repr` has the model and not the key, also after an auth error |
| 1, 2 | `tests/unit/test_llm_registry.py`: set of provider names is `{"anthropic", "openai", "gemini"}`; display names; default models from `config`; `create_finder` per provider returns the right class with the default and with an explicit model; unknown name (`"nope"`, `"claude"`) raises `UnknownProviderError`; each spec's adapter satisfies `RecipeUrlFinder` (checked by mypy) |
| 10 | Layering test over `clients/llm/*.py`, then `factory/validate all` |

## Risks

- The Gemini SDK may wrap or not wrap transport errors, and may retry by default. The plan names the catches and the one-request test so the builder resolves it by running the code. If an injected `httpx` client behaves differently from the default one inside the SDK (for example it ignores `timeout` on the request), the builder records the difference in the build notes.
- OpenAI and Gemini tool shapes change often, and `gpt-5` and `gemini-2.5-flash` are placeholders. The shapes live in one file each, and T020's live smoke test confirms them and the model names. The same T011 note about an end-of-life default model applies. Updating defaults is not part of this task.
- Neither provider's API supports a block list for search, so excluded domains are advisory in the prompt. T017's deny check before any fetch is the real guarantee.
- Gemini reports a bad key as a 400, not a 401. The `API_KEY_INVALID` check relies on the SDK exposing the error details. The test uses Google's documented error body.
- A search turn that returns grounded text without the JSON shape falls back to the regex path in `parse_recipe_urls`. Only URLs are ever kept.
- `openai.py` and `gemini.py` share names with SDK packages. Absolute imports only (`import openai`, `from google import genai`).

## Decisions

- OpenAI is tested with an `httpx2` mock transport, not `respx` — the installed OpenAI SDK is built on `httpx2`, which `respx` cannot intercept, the same as Anthropic in T011.
- Gemini is tested through the SDK's own `HttpOptions.httpx_client` with an `httpx` mock transport — the SDK supports injection, so the task's monkeypatch fallback is not needed, and the intercept lives in test code only.
- Both adapters accept an optional keyword-only `http_client` — it keeps the registry's `(api_key, model)` factory signature and gives tests a seam without patching.
- Excluded domains go in the prompt only for OpenAI and Gemini — OpenAI's `web_search` tool has only `allowed_domains`, and `exclude_domains` is not supported by the Gemini API.
- Gemini 400 with `API_KEY_INVALID` is an auth error, not "unavailable" — it is how Gemini rejects a bad key, and the PRD message must show for it.
- Both 401 and 403 map to auth errors for both providers, and every other status to `LlmUnavailableError` with the status — the same rule as T011.
- Both clients run with no retries and a 60 s timeout — ADR-007 and T011 set that rule, and the tests need one request per call.
- Reply text comes only from the final message text (OpenAI `output_text`, Gemini first candidate text parts) — search-call items, annotations and grounding metadata are hits, not chosen pages, and feature 9 says discard the rest.
- `check_key` for Gemini takes only the first item of the model-list pager — it keeps the call to one request, so a key test is cheap.
- No smoke test is added here — `tests/smoke/` does not exist yet and live smoke tests belong to T020.
- Default-model constants are not changed — T011 set them, ADR-007 fixes them for build time, and T020 confirms them.
