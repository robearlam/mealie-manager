# T011 Plan: LLM adapter layer and Anthropic

Run: RUN-2026-11-30-T011-PLAN. Task: `factory/backlog/tasks/T011-llm-adapter-layer-and-anthropic.md` (Epic E5, Milestone M2, depends on T010).

## Goal

Give the rest of M2 one way to ask "an LLM" for recipe URLs. This adds the `RecipeUrlFinder` protocol, `LlmError`, `LlmAuthError` and `LlmUnavailableError`, a shared prompt builder and reply parser that keep only URLs, a provider registry, the default-model constants for all three providers, and the Anthropic adapter (Messages API with the server `web_search` tool). Nothing stores keys, adds routes, calls the finder from a plan or adds OpenAI and Gemini. Those are T013, T017 and T012 (PRD F02 and F06, F09, ADR-007).

## Acceptance Criteria

1. `AnthropicUrlFinder.find_recipe_urls` returns only `http(s)` URL strings, de-duplicated, in reply order. A test whose reply is a full recipe (title, ingredients, method) plus one URL returns exactly that URL list, and no other reply text appears in the result or in any exception message.
2. A reply with no URL (recipe text only) returns `[]` and raises nothing.
3. A reply holding `{"urls": [...]}` (bare or inside a code fence, with prose around it) returns those URLs. Non-string items and non-`http(s)` items are dropped. If no JSON object with a `urls` list can be read, the parser falls back to extracting `http(s)://` URLs by regex, with trailing punctuation (`.,;:!?)`) removed.
4. A 401 or 403 from either `check_key` or `find_recipe_urls` raises `LlmAuthError`, and `str(error)` and `error.user_message` equal `Anthropic rejected the API key`.
5. A 5xx, 429, other non-2xx status, connection error or timeout raises `LlmUnavailableError`. Its message names the provider and never contains the API key or response body.
6. `check_key` makes exactly one request, `GET /v1/models`, and returns `None` on success.
7. The `model` passed to the constructor is the `model` field of the `/v1/messages` request body. The request uses the `web_search` server tool, and the SDK client has a 60 s timeout and no automatic retries.
8. The prompt asks only for URLs of existing recipe pages that use the given ingredients, in the JSON shape `{"urls": [...]}`, and lists the excluded domains. It never asks for a recipe, ingredients or method (unit-tested on the text). Excluded domains are also sent as the tool's `blocked_domains`.
9. The registry maps `anthropic` to the adapter class, display name `Anthropic` and default model `claude-sonnet-4-5`. `config.py` holds the default model constants for Anthropic, OpenAI (`gpt-5`) and Gemini (`gemini-2.5-flash`). A blank model falls back to the default.
10. `AnthropicUrlFinder` satisfies `RecipeUrlFinder` under mypy. Its `repr` and any raised error never show the API key.
11. No test makes a real network call (`respx` with `assert_all_mocked`). A unit test shows no module under `clients/llm` imports `mealie_manager.services` or `mealie_manager.web`.
12. `factory/validate all` passes.

Acceptance tests (AT-…) turned on: none. AT-009 (F02 provider test) is delivered by T017 and builds on T013.

## Design

Only the integration-contract design kind applies. There is no UI, route, data model or CLI change.

### Integration contracts

`clients/llm/base.py`:

```python
class RecipeUrlFinder(Protocol):
    def check_key(self) -> None: ...
    def find_recipe_urls(self, ingredients: Sequence[str], count: int,
                         exclude_domains: Sequence[str]) -> list[str]: ...

class LlmError(Exception):
    @property
    def user_message(self) -> str: ...        # str(self); safe to show

class LlmAuthError(LlmError):
    def __init__(self, provider_name: str) -> None   # "<Provider> rejected the API key"

class LlmUnavailableError(LlmError):
    def __init__(self, provider_name: str, status: int | None = None) -> None
    # "<Provider> is unavailable" or "<Provider> returned an error (<status>)"

def build_prompt(ingredients: Sequence[str], count: int, exclude_domains: Sequence[str]) -> str
def parse_recipe_urls(reply_text: str) -> list[str]
```

`parse_recipe_urls` order: (1) read a JSON object with a `urls` list from the whole text, a fenced block, or the first `{` that decodes (`json.JSONDecoder.raw_decode`); if one is found its string items that are `http(s)` URLs are the result, even when empty; (2) otherwise regex `https?://[^\s<>"'\]\[(){}]+`, trailing punctuation stripped. Both paths de-duplicate in order. Nothing else is returned.

`build_prompt` collapses whitespace in every ingredient and domain (they come from Mealie data) and puts them in plain lines. It states the count, the JSON shape, and "Reply with the JSON only".

`clients/llm/anthropic.py`:

```python
class AnthropicUrlFinder:
    def __init__(self, api_key: str, model: str) -> None
```

- Builds `anthropic.Anthropic(api_key=..., timeout=60.0, max_retries=0)`.
- `check_key`: `client.models.list(limit=1)`.
- `find_recipe_urls`: `client.messages.create(model=self.model, max_tokens=2048, messages=[{"role": "user", "content": build_prompt(...)}], tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 5, **({"blocked_domains": [...]} if exclude_domains else {})}])`. Reply text is the concatenation of the response's `text` blocks only. Search-result and tool-use blocks are ignored. The result is `parse_recipe_urls(text)`.
- Error map: `anthropic.AuthenticationError` and `PermissionDeniedError` become `LlmAuthError("Anthropic")`; `APITimeoutError` and `APIConnectionError` become `LlmUnavailableError("Anthropic")`; any other `APIStatusError` becomes `LlmUnavailableError("Anthropic", status)`. Each uses `raise ... from exc`.
- The tool dict stays in this file (tool shapes change often).

`clients/llm/registry.py`:

```python
@dataclass(frozen=True, slots=True)
class ProviderSpec:
    name: str                         # "anthropic"
    display_name: str                 # "Anthropic"
    default_model: str
    adapter: Callable[[str, str], RecipeUrlFinder]   # (api_key, model)

PROVIDERS: Mapping[str, ProviderSpec]       # only "anthropic" until T012
def provider_spec(name: str) -> ProviderSpec   # raises UnknownProviderError(LlmError)
def create_finder(name: str, api_key: str, model: str | None = None) -> RecipeUrlFinder
```

`config.py` gains `DEFAULT_ANTHROPIC_MODEL`, `DEFAULT_OPENAI_MODEL`, `DEFAULT_GEMINI_MODEL`, and `DEFAULT_MODELS: Mapping[str, str]` keyed by provider id.

## Approach

Pure parsing and prompt text go in `base.py` beside the protocol, so T012's adapters reuse them. Provider-specific request shapes stay in each adapter. The registry is the only place that knows adapter classes and defaults. Only the Anthropic SDK's own errors are caught, never a bare `except Exception`.

Files:
- new `src/mealie_manager/clients/llm/__init__.py`, `base.py`, `registry.py`, `anthropic.py`
- edit `src/mealie_manager/config.py` (constants only)
- new tests listed below

The module `clients/llm/anthropic.py` has the same name as the SDK package. It uses absolute imports (`import anthropic` resolves to the SDK) and the test names avoid shadowing.

No new dependency: `anthropic` and `respx` are already in `pyproject.toml`.

## Slices

1. Config constants and `base.py`: errors, protocol, `build_prompt`, `parse_recipe_urls`, with unit tests.
2. `anthropic.py`: adapter with `check_key` and `find_recipe_urls`, with respx integration tests.
3. `registry.py` and its unit tests.
4. Layering and structural-typing checks, then `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1, 2, 3 | `tests/unit/test_llm_reply_parser.py`: JSON bare, fenced, with prose; `urls` empty list gives `[]` without regex fallback; non-string and `ftp://` and `javascript:` items dropped; prose with URLs and trailing punctuation; duplicates; full recipe text with no URL gives `[]`; full recipe text with one URL gives only it; malformed JSON falls back to regex |
| 8 | `tests/unit/test_llm_prompt.py`: contains ingredients, count, excluded domains, `{"urls"`; contains no "ingredients list"/"method"/"instructions" request wording (assert on a fixed phrase list); whitespace and newlines in inputs collapsed; no excluded-domain line when none |
| 4, 5, 6, 7, 10 | `tests/integration/test_llm_anthropic.py` with `respx` against `https://api.anthropic.com`: good key (one GET `/v1/models`); 401 and 403 on both calls give `LlmAuthError` with exact message; 500, 429 and 404 give `LlmUnavailableError`; `httpx.ReadTimeout` and `ConnectError` give `LlmUnavailableError`; request body has `model` equal to the constructor value and a `web_search` tool with `blocked_domains` only when domains are given; one request per call (no retries); the key is absent from `repr` and error text; tool-result blocks are ignored and text blocks joined |
| 9 | `tests/unit/test_llm_registry.py`: spec fields, `DEFAULT_MODELS` has all three providers, blank model uses the default, unknown provider raises `UnknownProviderError`, `create_finder` returns an adapter whose request carries the default model |
| 10, 11 | `tests/unit/test_llm_layering.py`: parse every `clients/llm/*.py` with the existing `imported_modules` helper and assert no `mealie_manager.services` or `mealie_manager.web`; a typed assignment `RecipeUrlFinder = AnthropicUrlFinder(...)` is checked by mypy (`factory/validate typecheck`) |
| 12 | `factory/validate all` |

Respx cases follow the SDK's real response JSON shape (`type: message`, `content` blocks, `usage`) so the SDK parses them.

## Risks

- The `web_search_20250305` tool type and `blocked_domains` field are provider shapes that change. They are confined to `anthropic.py`, and T020's live smoke test confirms them and the default model.
- A long search turn can end with `stop_reason: pause_turn` and partial text. This task parses whatever text exists, so a paused turn returns fewer URLs or none. Continuing a paused turn is deferred to T020 if the live run shows it.
- `blocked_domains` rejects malformed entries with a 400, which this task maps to `LlmUnavailableError`. Entries are already normalised by `domain/domains.py` before they reach the adapter.
- The module name `anthropic.py` could shadow the SDK if relative imports are used. Absolute imports only.
- Ingredient text comes from Mealie data and goes into the prompt, a prompt-injection surface. The only output ever used is URLs, which T017 then normalises, deny-checks and test-scrapes, so injection cannot create content.

## Decisions

- Both a 401 and a 403 map to `LlmAuthError` — Anthropic uses 403 for a key without permission, and the user's remedy is the same.
- `LlmUnavailableError` covers 5xx, 429, other statuses, timeouts and connection failures, with the status in the text when known — the PRD names only the auth message, and the caller only needs "could not use this provider".
- The SDK client uses `max_retries=0` — ADR-007 specifies no LLM retry, and the SDK's default two retries with backoff would make failure tests slow and requests non-deterministic.
- Excluded domains go both in the prompt and as the tool's `blocked_domains` — the prompt alone is advisory and the deny list must hold before any fetch; T017 still re-checks every URL.
- When a JSON object with a `urls` list parses, its (possibly empty) list is the answer and the regex is not tried — otherwise URLs mentioned in prose beside an intentional empty answer would leak back in.
- The adapter does not truncate the result to `count` — extra URLs cost nothing, and T017's later drops may need them.
- Only `text` content blocks are read; search-result blocks and their URLs are ignored — they are search hits, not the model's chosen recipe pages, and ignoring them honours "discard everything else".
- `build_prompt` and `parse_recipe_urls` are public functions in `base.py` — T012's adapters share them and unit tests reach them directly.
- The registry lists only `anthropic` now, while the default-model constants cover all three — the task says OpenAI and Gemini adapters arrive in T012, and an entry without an adapter class would break the registry type.
- `create_finder` treats a blank or `None` model as the provider default — T013 stores an optional per-provider override.
- A new `UnknownProviderError(LlmError)` for an unrecognised provider id — a typed error follows the coding standard and avoids a bare `KeyError`.
- The adapter hides its key with a custom `repr` and keeps it out of every message — the coding standard forbids logging or rendering keys.
- Tool type `web_search_20250305` is used, not the newer dated variants present in the SDK — it is the widest-supported version, and T020 can bump it.
