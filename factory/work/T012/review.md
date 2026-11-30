# T012 QA Review: OpenAI and Gemini adapters

Run: RUN-2026-11-30-T012-QA. Base: 664d802. I reran `factory/validate all`: lint, typecheck and test all pass (862 passed, 41 skipped). The skips are pending acceptance tests and contract tests without `MEALIE_TEST_URL`. No `.github/` changes and no earlier acceptance tests were touched. The only existing-test edit is `test_anthropic_spec`, which dropped `set(PROVIDERS) == {"anthropic"}`. The new `test_exactly_three_providers` supersedes it.

## Verdict

Pass With Minor Issues

## Acceptance Criteria Review

| # | Result | Evidence |
|---|---|---|
| 1 | Met | `registry.py` has the three entries. `test_exactly_three_providers`, `test_create_finder_builds_each_provider` (None, "" and explicit model) and `test_other_names_are_unknown` cover it. |
| 2 | Met | The display names and the `DEFAULT_*` constants are asserted in `test_openai_and_gemini_specs`. |
| 3 | Met | Both integration files test a full recipe plus one URL, no URL, a `{"urls": [...]}` reply, de-duplication in order, and ignored non-text items (search calls, annotations, grounding). Gemini also covers a reply with no candidates. |
| 4 | Met | 401 and 403 on `check_key` and on find, with the exact message. Gemini 400 `API_KEY_INVALID` gives `LlmAuthError`. Other 400 reasons give `LlmUnavailableError`. |
| 5 | Met | 500, 429, 404 and 400 give `returned an error (<status>)`. Timeout and connect errors give `is unavailable`. The body marker and the key are absent. `raise ... from exc` keeps the cause; `_translate` builds messages from the status only. |
| 6 | Met | One models request each. Gemini returns a `nextPageToken` and still makes no second request. |
| 7 | Met | OpenAI body `model` and `tools == [{"type": "web_search"}]`. Gemini path `/v1beta/models/model-x:generateContent` and `tools == [{"googleSearch": {}}]`. The prompt holds the ingredients and excluded domains. |
| 8 | Met | `max_retries=0` for OpenAI. Gemini has no retry options, and the tests show one request on a 500 and on a timeout. Both timeout tests assert 60.0 on the request. |
| 9 | Met | `repr` holds the model and not the key, also after an auth error. |
| 10 | Met | The mock handlers raise on unrouted requests, and a test proves the injected Gemini client is the one used. The validate run is green. |

## Correctness Pass Findings

1. gemini.py:49/62, other SDK exceptions escaping untranslated. Confirmed, but Low and non-blocking. The adapter catches `errors.APIError` and the transport errors, which are the failures the SDK raises on HTTP and network problems. A `ValueError` from an undecodable body is outside normal use. `anthropic.py` has the same shape, and there is no bare `except Exception` by design. It is optional hardening in the follow-up.
2. gemini.py:50, `next(iter(pager), None)` may fetch a second page. Confirmed from `pagers.py`: `__next__` calls `next_page()` when the first page is empty and a page token exists. It needs a Gemini key whose first page is empty but has a next token, which is outside normal use. The test with a `nextPageToken` and one item makes one request. Low, non-blocking. Reading `pager.page` is the fix, in the follow-up.
3. gemini.py:62/openai.py:54, a blocked, empty or incomplete reply gives `[]`. Rejected as a defect. Criterion 3 and the plan ("treated as `""`") require `[]` without an error for a reply with no URL. It is a spec question, recorded in `factory/decisions.md`.
4. gemini.py:6, `httpx2` imported but undeclared. Confirmed, Medium, non-blocking. It is a known T011 follow-up, the locked install resolves it, and validation passes. Declare it with `uv add` in the follow-up. It is recorded in `factory/decisions.md`.
5. gemini.py:41, `options.httpx_client` set after construction. Rejected as a defect. It deviates from the plan's wording, but a test proves the injected client is used and the production path is unaffected. The sync-only client is correct because only the sync API is called. Passing it to the constructor would be tidier. It is recorded in `factory/decisions.md`.

## Issues

No blocking issues.

Non-blocking:

- Low: `check_key` and `find_recipe_urls` in Gemini do not translate non-API SDK exceptions (finding 1). It does not block because it is outside normal use and matches the Anthropic adapter's pattern.
- Low: the Gemini `check_key` pager can make a second request when the first page is empty (finding 2). It does not block because real accounts list models.
- Medium: `httpx2` is not declared in `pyproject.toml` (finding 4). It does not block because the locked install resolves it and the T011 follow-up already tracks it.
- Low: `httpx_client` is assigned after `HttpOptions` is built (finding 5). It does not block because it works and a test proves it.
- Low: `gpt-5` and `gemini-2.5-flash` are unverified placeholders, and the tool shapes are only mocked. It does not block because T020's live smoke test is the planned check.

## Test Coverage Review

- Every criterion has a test that would fail without the change. The registry, the request shape, the error map, the single request, the 60 s timeout and the key privacy checks each have one.
- Tests use the SDK's own transport seam (`httpx2` for OpenAI, the injected `httpx` client for Gemini), and an unmocked request raises. No test touches the network.
- The layering test walks `clients/llm/*.py` and covers both new files.
- Gaps, all Low: no test for a Gemini empty first page with a next token, none for a reply with a non-completed OpenAI status, and none for a Gemini reply with blocked content. They match findings 2 and 3.

## Follow-ups

Candidate follow-up task, "LLM adapter hardening":

- Declare `httpx2` with `uv add httpx2`.
- Use `pager.page` in the Gemini `check_key`.
- Optionally translate unexpected SDK exceptions to `LlmUnavailableError` without a message.
- Pass `httpx_client` into `HttpOptions(...)`.
- Decide whether a blocked or incomplete reply should be a provider error, with T020's live results.
