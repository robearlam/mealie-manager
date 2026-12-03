# ADR-007: Web recipe discovery, review queue and site lists

## Status

Accepted (RUN-2026-11-29-PROJECT-ARCH); amended by ADR-011 (one provider, no "active", app-chosen model replacing the default models, `RecipeClassifier`, stored labels) and ADR-012 (pipeline steps 6 and 7 use meal fit and reuse) (RUN-2026-12-01-PROJECT-ARCHREV); `list_models` now returns `ModelInfo` and the model is chosen
by the user from the key's own list (ADR-014). The finder takes excluded URLs and discovery makes up to 3 requests towards a target (ADR-016). Amended by ADR-018 (approve, deny and auto-import with a failed read-back) and ADR-019 (slot states reloaded after an auto-import) (RUN-2026-12-03-PROJECT-ARCHREV). Amended by ADR-020 (same-dish drop) and ADR-022 (block or allow a site from the card) (RUN-2026-12-03-PROJECT-ARCHREV).

## Context

Features 2, 6, 7, 8 and 9: an optional active LLM (Anthropic, OpenAI or Gemini, API key only)
uses its provider's web-search tool to return URLs of real recipe pages; Mealie validates them;
the user approves or denies; allow/deny domain lists apply; nothing is ever invented. CI has no
LLM keys. Default model names must be fixed at build time.

## Decision

**Adapter protocol** (`clients/llm/base.py`):

```python
class RecipeUrlFinder(Protocol):
    def check_key(self) -> None: ...            # raises LlmAuthError / LlmUnavailableError
    def find_recipe_urls(self, ingredients: Sequence[str], count: int,
                         exclude_domains: Sequence[str]) -> list[str]: ...
```

One adapter per provider, each using the official SDK's sync client and its web-search tool:
Anthropic Messages API with the server `web_search` tool; OpenAI Responses API with the
`web_search` tool; Gemini `generate_content` with `Tool(google_search=GoogleSearch())`.
`check_key` makes one minimal request (Anthropic/OpenAI: list models; Gemini: list models).
`LlmAuthError` renders "<Provider> rejected the API key". A registry maps
`anthropic|openai|gemini` to adapter class, display name and default model.

**Default models** (constants in `config.py`, editable per provider in the UI):
Anthropic `claude-sonnet-4-5`, OpenAI `gpt-5`, Gemini `gemini-2.5-flash`. These are
placeholders for "current" models; the manual smoke test confirms or updates them before
release (intake risk).

**Prompt contract.** The prompt asks only for URLs of existing recipe pages that use the given
ingredients, as JSON `{"urls": [...]}`. The adapter parses that JSON from the final text; if
parsing fails it extracts `http(s)://` URLs with a regex. Every other part of the reply
(titles, ingredients, methods) is discarded and never stored (feature 9).

**Pipeline** (`services/suggestion_service.py`), run after library planning when a provider is
active and (`suggestion_count > 0` or the plan has empty slots). The finder is asked for
`suggestion_count + empty_slots` URLs, using the plan's non-staple ingredient keys. Then, per
URL, in order, stopping at the first drop:
1. Normalise (`domain/domains.py`): lower-case scheme and host, drop fragment, drop
   `utm_*`, `fbclid`, `gclid` params, drop trailing `/` from the path. Non-http(s) → drop.
2. Host matches a **deny** domain → drop **before any fetch** (feature 8).
3. URL in `denied_urls`, or already a suggestion on this plan → drop.
4. URL equals a cached recipe's `org_url` → treat as that library recipe (variety applies);
   not a suggestion.
5. Mealie `test_scrape(url)`; error or no title/ingredients → drop.
6. Must share at least one non-staple key with the plan (or fill an empty slot) → else drop.
7. Placement (`domain/suggestions.py`): an empty slot it may fill (variety allows) → `fill`;
   else the slot whose replacement gives the lowest distinct count, if strictly lower → `swap`;
   else `none` (shown as an extra option, usable via manual swap once approved).
8. Host matches an **allow** domain → `create_from_url` now, status `auto_imported`, applied to
   its target like an approval. Otherwise status `pending` in the review queue.

Domain match: entry `d` matches host `h` when `h == d` or `h.endswith("." + d)`; entries are
stored lower-case without a leading `www.`. Adding a domain to one list replaces its row
(`site_rules.domain` is the PK), moving it from the other list.

This departs from the intake's narrower reading ("only shown when it improves or fills"):
feature 6's example expects all three valid, overlapping URLs to appear, so non-improving
overlapping suggestions are shown with placement `none`. Flagged for the checkpoint.

**Approve / deny** (feature 7). Approve → `create_from_url`, refresh that recipe in the cache,
apply to `target_slot_id` if the variety rule still allows it. Deny → add normalised URL to
`denied_urls`; the slot is untouched. Settings can clear `denied_urls`. While pending, nothing
about the suggestion exists in Mealie.

**No provider.** Planning runs from the library only, the suggestion pipeline is skipped and the
plan page shows "Link an AI provider to find recipes on the web".

**Testing.** `tests/fakes/fake_llm.py` `FakeUrlFinder(urls=[...], reply_text=...)` drives the
acceptance tests. Adapters are integration-tested with `respx` on the SDKs' HTTP calls (Gemini:
injected `httpx` client via the SDK's http options where supported, else a monkeypatched
transport) and smoke-tested live (ADR-003).

## Consequences

- No LLM text ever reaches Mealie or the DB except URLs.
- Allow-listed imports happen before the plan is saved and are not rolled back (intake
  question 1 default).
- Provider web-search tool shapes change often; each lives in one adapter file.

## Alternatives Considered

- **LangChain/LiteLLM abstraction:** extra dependency; the PRD names the official SDKs and each
  adapter is small.
- **Asking the LLM for full recipes:** forbidden by feature 9.
- **A plain search API instead of LLM tools:** not what the PRD asks for.
- **Showing only improving suggestions (intake reading):** contradicts feature 6's example.
