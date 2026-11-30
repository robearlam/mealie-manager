# T011 QA: LLM adapter layer and Anthropic

Run: RUN-2026-11-30-T011-QA. Base: `3be4121`. Reviewed: `280c4ae`.

## Verdict

Pass With Minor Issues

I reran `factory/validate all`: lint, typecheck and test all PASS (804 passed, 41 skipped). The skips are pending acceptance tests, plus contract tests that skip without `MEALIE_TEST_URL`. There is no blocking issue. The non-blocking issues and spec questions are listed below.

## Acceptance Criteria Review

1. Only `http(s)` URL strings, de-duplicated, in reply order, and no reply text in any exception: met in normal use. `test_full_recipe_reply_yields_only_the_url` (integration) and `test_recipe_text_with_one_url_returns_only_the_url` (unit) return exactly the one URL. No exception is built from reply text. One gap: on the JSON path an item is checked only for an `http(s)://` prefix, so `"https://a.test/r Lentil soup, simmer 30 min"` passes through whole. See Issue 1.
2. A reply with no URL gives `[]`: met. Covered by `test_recipe_reply_without_url_is_empty` and `test_recipe_text_without_url_gives_empty_list`.
3. JSON `urls` (bare, fenced, inside prose), dropped items, and regex fallback with trailing punctuation stripped: met. `_read_json_urls` tries the whole text, then fenced blocks, then `raw_decode` from each `{`. An empty `urls` list is final, so the regex never runs. The regex and punctuation set match the plan. Unit tests cover each case.
4. 401 and 403 on both calls give `LlmAuthError("Anthropic rejected the API key")`, and `user_message` is the same text: met. Parametrised tests cover `check_key` and `find_recipe_urls`.
5. 5xx, 429 and other statuses, timeouts and connection errors give `LlmUnavailableError` with the provider named and no key or body: met. Tests cover 500, 429, 404 and 400, plus `ReadTimeout` and `ConnectError` on find and `ConnectError` on `check_key`. They assert the exact text and that `BODY_MARKER` and `KEY` are absent.
6. `check_key` sends exactly one request, `GET /v1/models`, and returns `None`: met. `test_check_key_makes_one_models_request`.
7. The constructor's `model` is the request `model`, the request has the `web_search` tool, and the client has a 60 s timeout and no retries: met. Model and tool are tested. No retries is proven by the 500 and 429 tests asserting exactly one request; the SDK default would retry. The 60 s timeout is visible in the code (`TIMEOUT_SECONDS = 60.0`) but no test asserts it. See Issue 8.
8. The prompt asks only for URLs, gives the JSON shape and the excluded domains, never asks for recipe content, and sends exclusions as `blocked_domains`: met. Covered by `test_llm_prompt.py` (fixed forbidden-phrase list, whitespace collapse, no domain line when none) and the `blocked_domains` present and absent tests.
9. Registry and default models: met as specified. The registry maps `anthropic` to `AnthropicUrlFinder`, `Anthropic` and `claude-sonnet-4-5`. `config.py` has all three constants and `DEFAULT_MODELS`. `None`, `""` and `"   "` fall back to the default. The value the criterion fixes reaches end of life today. See Issue 3, a spec question.
10. The adapter satisfies the Protocol under mypy, and `repr` and errors hide the key: met. `test_anthropic_finder_satisfies_protocol` is type-checked by mypy strict, and `test_key_never_appears_in_repr_or_errors` covers `repr` and errors.
11. No real network, and `clients/llm` does not import services or web: met in intent, but `respx` was replaced. Build found that the SDK uses `httpx2`, which `respx` cannot intercept. The tests use an `httpx2.MockTransport` whose handler raises `AssertionError` on any unmocked request, the same guarantee as `assert_all_mocked`. The adapters built in the registry and layering tests make no calls. The `ast` layering test passes. See Issue 6, a spec question.
12. `factory/validate all` passes: met (reproduced).

CI: `.github/` is not in the diff.
Earlier contract: no existing test file is touched (all ten files are new). No acceptance test is enabled, and no skip marker is removed.

## Correctness Pass Findings

1. `anthropic.py:66`, `stop_reason` is ignored, so `pause_turn` or `max_tokens` silently gives a partial result or `[]`: confirmed as behaviour. It is a spec question, not a defect. The plan's Risks accept it ("this task parses whatever text exists… deferred to T020"), and criterion 2 requires `[]` without an error for a reply with no URL. `max_tokens` counts output tokens only, and search results count as input, so 2048 is ample for the short JSON answer. Recorded as non-blocking Medium (Issue 4) and in `factory/decisions.md`.
2. `anthropic.py:67`, joining text blocks with `""` glues prose onto JSON and lets URLs in earlier prose leak in: rejected. `'Searching now.{"urls": [...]}'` is still read by the `raw_decode` scan at the first `{`, so the JSON answer wins and prose URLs are ignored. Prose URLs are used only when no `urls` object parses at all, which is the regex fallback criterion 3 requires. Joining with `""` is also what lets citation-split JSON reassemble (`test_tool_blocks_ignored_and_text_blocks_joined`). A `"\n"` separator would put a raw newline inside a JSON string and break it.
3. `base.py:128`, the regex fallback cuts URLs at `(`: confirmed. It is a spec question because the plan's design fixes the regex (`[^\s<>"'\]\[(){}]`). It applies only on the fallback path, and recipe URLs with parentheses are rare. Low (Issue 7).
4. `base.py:77`, items are validated before they are stripped, so `" https://x"` is dropped: confirmed defect. `_is_http_url(item)` runs on the raw string, then `.strip()`. Low, because a JSON string with leading whitespace is unusual model output (Issue 2).
5. `anthropic.py:54`, `exclude_domains` are not normalised, so a URL-shaped entry gets a 400 that is reported as unavailable: rejected as an adapter defect. The plan's Risks make the caller responsible for normalising, and T014's `normalise_domain` rejects URL-shaped input before a site rule is stored. T017 must pass stored, normalised domains. That is recorded in decisions.
6. `anthropic.py:6`, `httpx2` is imported directly although only `anthropic` depends on it: confirmed, Low. It is used for the test seam's type and works with the locked dependencies, but an SDK transport change would break the import. It also sits awkwardly with the coding standard's "`httpx.Client` only", which the SDK forces (Issue 5).
7. `config.py:12`, `DEFAULT_MODELS` and the OpenAI and Gemini constants are dead or duplicated: rejected. Criterion 9 and the task scope require all three constants and `DEFAULT_MODELS` now, "so the registry shape is final". T012 and T013 consume them.
8. From Build, `claude-sonnet-4-5` reaches end of life on 2026-11-30 according to the SDK warning: a spec question, because criterion 9 fixes the value and the task notes call it a placeholder until T020. It is not a reason to send work back. It should be fixed before any task makes live calls with the default (T013 or T017), not left until T020 (Issue 3, decisions).
9. From Build, `build.md` is untracked: process only, not a code issue. `factory/work/T011/` (build and this review) and the pending `factory/decisions.md` edits must be committed by Ship.

## Issues

1. Medium, non-blocking: JSON-path items are checked only by prefix (`_is_http_url` uses `startswith`), so an item like `"https://a.test/r Lentil soup"` leaves the adapter with non-URL text. This misses criterion 1's "only URL strings" and the coding standard's "discard all other content" for off-prompt replies. It does not block because it needs the model to break the requested shape. T017 also normalises and test-scrapes every URL through Mealie before use, so the text is never stored or rendered as content. Fix: take only the first whitespace-free `https?://` token of each item, or reject items that contain whitespace.
2. Low, non-blocking: an item with leading whitespace is dropped instead of stripped (finding 4). This is unusual model output.
3. Medium, non-blocking (spec question): default model `claude-sonnet-4-5` reaches end of life today (finding 8). Criterion 9 mandates the value. Live calls with the default may fail once the model is retired and would then show as "Anthropic returned an error (404)". Update `DEFAULT_ANTHROPIC_MODEL` before T013 or T017 makes live calls.
4. Medium, non-blocking (spec question): `pause_turn` and `max_tokens` stop reasons are not handled (finding 1). The plan accepts this and defers it to T020.
5. Low, non-blocking: production code imports the transitive dependency `httpx2` (finding 6). It works with the locked versions.
6. Low, non-blocking (spec question): the tests use an `httpx2.MockTransport` instead of `respx`, against the wording of criterion 11 and the testing standard ("LLM adapters with `respx`"). The guarantee is the same because an unmocked request raises. The standard's wording should note that the transport depends on the SDK. T012 must check its SDKs' transports, as Build noted.
7. Low, non-blocking (spec question): the regex fallback truncates URLs at parentheses (finding 3). This is the planned regex.
8. Low, non-blocking: no test asserts the 60 s timeout from criterion 7. It is visible in the code only.

Follow-ups, one candidate task: "LLM reply parsing and Anthropic hardening". It would (a) validate each JSON item as a single whitespace-free URL token and strip before validating (Issues 1 and 2), (b) update `DEFAULT_ANTHROPIC_MODEL` to a current model and handle `pause_turn` by continuing the turn (Issues 3 and 4, could fold into T020 if that runs before T017), (c) declare `httpx2` explicitly with `uv add`, or type the seam loosely (Issue 5), (d) allow balanced parentheses in the fallback regex (Issue 7), and (e) assert the client timeout (Issue 8). Issue 3 is the urgent part. If T020 does not come first, it belongs in T013 or T017.

## Test Coverage Review

- Criteria 1-3: `tests/unit/test_llm_reply_parser.py` (11 tests: bare, fenced, prose JSON; empty list with no fallback; dropped items; trailing punctuation; duplicates; recipe text with and without a URL; malformed JSON; JSON without `urls`), plus three integration cases through the adapter. Each would fail without `parse_recipe_urls`. Gap: no test has a JSON item with embedded text or leading whitespace (Issues 1 and 2).
- Criteria 4-7 and 10: `tests/integration/test_llm_anthropic.py`, which drives the real SDK over a mock transport with SDK-shaped message JSON, including `server_tool_use` and `web_search_tool_result` blocks. Request-count assertions prove no retries. Gap: the timeout value is not asserted (Issue 8).
- Criterion 8: `tests/unit/test_llm_prompt.py`.
- Criterion 9: `tests/unit/test_llm_registry.py`. It checks `finder.model` instead of a request body because `create_finder` takes no client. Criterion 7's body test covers the model-to-request link.
- Criteria 10-11: `tests/unit/test_llm_layering.py` (the `ast` import check reuses `imported_modules`, and a typed Protocol assignment is checked by mypy).
- Criterion 12: reproduced.
- Checks not run: there is no live Anthropic call (smoke is T020). So the `web_search_20250305` tool shape, `blocked_domains` acceptance and the default model's availability are unverified. They bear on criteria 7 and 9 only as real-API facts; the criteria as written are met against the mocked API. Contract tests need `MEALIE_TEST_URL`, and no Mealie code changed.
