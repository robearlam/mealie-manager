# T047 — Web suggestion target: plan

Run: RUN-2026-12-02-T047-PLAN
Task: `factory/backlog/tasks/T047-web-suggestion-target.md` (E16, M6)
Binding: ADR-016 (search loop, finder, logging), ADR-015 (SQLite rule), ADR-007 (pipeline)

## Goal

"Web suggestions per plan" becomes a target. Make plan and Regenerate search the web up to 3 times,
asking each time for what is still missing, and show "Found <n> of <target> web recipes" when they
fall short. Find more stays a single search with no shortfall message.

## Acceptance Criteria

PRD acceptance test: AT-035 (`tests/acceptance/test_f34_suggestion_target.py`). AT-010, AT-012 and
AT-013 must pass with their files unchanged.

1. Target = `suggestion_count` + number of empty slots when discovery starts. Target 0 makes no
   request and shows no status.
2. Make plan and Regenerate make at most 3 finder calls. The first asks for the target, each later
   one for `target - stored`. No further call is made once `stored >= target`.
3. Each call's `exclude_urls` holds every URL seen for this plan: those of stored suggestions and
   every URL returned by earlier calls of this discovery, including dropped ones (library, denied,
   denied site, failed scrape, not a meal, failed auto-import). A URL already seen is not scraped
   again.
4. An empty reply counts as one of the 3 calls.
5. Every surviving URL of a reply is stored, even past the target.
6. Auto-imported suggestions count towards `<n>`.
7. After 3 calls with `stored < target`, the status is `Found <n> of <target> web recipes`. If there
   are auto-import notes, they come first, joined with `. `.
8. An `LlmError`, or a Mealie error that stops the run, on any call ends the loop. Accepted
   suggestions stay, and the status is only that error's message (no notes, no shortfall).
9. Find more makes one call, never shows the shortfall, and still shows "No new recipes found" when
   it stored nothing and there is no other status.
10. A web-search `LlmError` logs exactly one warning with provider, model, `step=web_search` and the
    error class name. The record has no key, exception message, response body or traceback.
11. No SQLite write transaction is open when discovery calls the finder, the classifier, Mealie's
    test-scrape or create-from-URL.
12. The status renders in the existing `discovery-status` element at desktop and phone width.

## Design

Design kinds touched: integration contract (LLM finder) and UI (message text only). No route, schema
or data model change.

### Finder contract

```python
def find_recipe_urls(
    self, ingredients: Sequence[str], count: int, exclude_domains: Sequence[str],
    exclude_urls: Sequence[str] = (),
) -> list[str]: ...

def build_prompt(ingredients, count, exclude_domains, exclude_urls: Sequence[str] = ()) -> str: ...
```

`build_prompt` adds, only when `exclude_urls` has a non-blank entry, the line
`Do not return these pages, they have already been seen:` followed by one `- <url>` line each (passed
through `_collapse`, like the domains), before the final "Reply with the JSON only" line. With no
excluded URLs the prompt is byte-for-byte what it is today. No adapter changes its search tool
settings; they only pass `exclude_urls` to `build_prompt`.

### Service

- `SuggestionService.discover(plan_id: int, max_requests: int = 1) -> DiscoveryResult`.
- `MAX_SEARCH_REQUESTS = 3` in `services/suggestion.py`, used by the route for create and regenerate.
- `DiscoveryResult` keeps its fields. `asked` is the target (the first call's count; 0 = not called),
  `stored` is the total over all calls, including after an error.
- Loop, with one `_Run` for the whole discovery (`claimed`, `seen`, `stored`, `states`, `resolved`,
  `notes` carry across calls):

```
target = settings.suggestion_count + empties   # computed once, before the loop mutates run.states
for _ in range(max_requests):
    if run.stored >= target: break
    urls = ask(finder, run, target - run.stored)   # LlmError: log, return its user_message
    error = process(run, urls)                     # run-stopping MealieError: return its message
    if error: return error
status = notes + (shortfall if max_requests > 1 and run.stored < target), joined ". ", or None
```

The existing early returns (no active provider, missing plan, `finder()` returns None, target 0)
stay as they are. `providers.finder()` stays inside the `LlmError` handling.

- Seen URLs: `_consider` normalises the raw URL, returns if that fails or the URL is already in
  `run.seen`, and otherwise adds it to `run.seen` **before** the other drop rules. `_acceptable`
  keeps the deny-site, denied-URL and library checks. `_ask` passes `sorted(run.seen)` as
  `exclude_urls`. `_start` already seeds `seen` from the plan's stored suggestions.
- Commits: `self._session.commit()` immediately after `self._suggestions.add(...)`, before the
  allow-list import (which calls Mealie). After `self._suggestions.delete(...)` on a failed
  auto-import, commit again before continuing. The final commit at the end of `discover` is then
  redundant and may go.

### Logging

In the `LlmError` handler:
`logger.warning("Web search failed: provider=%s model=%s step=web_search error=%s", ...)` with
`providers.active_name()`, a new `ProviderService.active_model() -> str | None` (the linked row's
`chosen_model`, no decryption) and `type(exc).__name__`. No `exc_info`, no `exc` argument.

### UI

`messages.py`: `DISCOVERY_SHORTFALL = "Found {found} of {target} web recipes"` (PRD wording).
No template or CSS change. The message goes through the existing `discovery_status` path into
`<p role="status" data-testid="discovery-status">` in `partials/plan_grid.html` (session flash after
create, direct render after regenerate). The neutral `[role="status"]` style applies, which is right
for a shortfall. The element sits above the suggestion cards, and also shows when there are none.
Mockup `factory/design/screens/web-suggestions.png`: the cards are unchanged; the notice position
above the cards already matches.

## Approach

| File | Change |
|---|---|
| `src/mealie_manager/clients/llm/base.py` | protocol and `build_prompt` take `exclude_urls` |
| `src/mealie_manager/clients/llm/{anthropic,openai,gemini}.py` | accept and forward `exclude_urls` |
| `src/mealie_manager/services/suggestion.py` | loop, seen URLs, commits, shortfall, logging; update docstrings |
| `src/mealie_manager/services/providers.py` | `active_model()` |
| `src/mealie_manager/messages.py` | `DISCOVERY_SHORTFALL` |
| `src/mealie_manager/web/routes/pages.py` | `_discover` passes `max_requests=MAX_SEARCH_REQUESTS`; `find_suggestions` unchanged |
| `tests/fakes/fake_llm.py` | `replies`, `FinderCall.excluded_urls` |
| tests (below), `factory/backlog/acceptance.toml` | enable AT-035 |

`_ask` / loop go in a helper (for example `_search(finder, run, target, max_requests) -> str | None`
returning the error message) so `discover` stays under about 40 lines.

Do not touch `services/classification.py` (T046) and do not add `plans.discovery_status` or progress
reporting (T050).

## Slices

1. **Finder contract.** `base.py`, three adapters, `FakeUrlFinder` (`replies: list[list[str]]`;
   when non-empty, call *i* — `len(self.calls)` before appending — returns `replies[i]`, `[]` once
   exhausted; when empty, every call returns `urls`; `excluded_urls: tuple[str, ...] = ()`). Update
   the `Down.find_recipe_urls` override in `tests/integration/test_suggestion_service.py` to accept
   `exclude_urls`. Add prompt, adapter and fake tests.
2. **Commit per suggestion** in `_consider`, with its test.
3. **Loop, seen URLs, shortfall, logging** in the service, with service tests.
4. **Routes** pass 3; update route tests.
5. **Acceptance.** In `test_f34_suggestion_target.py` delete the four skip markers and the then
   unused `import pytest` (nothing else); set AT-035 `enabled = true` in `acceptance.toml`.
   Run `factory/validate all`.

## Test Plan

| Criteria | Test |
|---|---|
| 1, 2, 3, 7 | AT-035 (four tests); AT-010/012/013 unchanged |
| 2, 4, 5 | `test_suggestion_service.py`: `max_requests=3` stops once the target is met; a first reply above the target is all stored with one call; follow-up count is `target - stored` |
| 3 | same file: `excluded_urls` of a later call holds a stored, a denied-site, a failed-scrape and a failed-auto-import URL; a repeated URL is scraped once across calls; Find more passes the stored URLs |
| 6 | same file: one allow-listed auto-import and nothing else with target 3 gives `Found 1 of 3 web recipes` |
| 7 | same file: an unplaced auto-import note comes first, followed by `. Found ...` |
| 8 | same file: a finder subclass that succeeds once then raises `LlmUnavailableError` keeps the row, status exactly `Anthropic is unavailable`, 2 calls; a Mealie auth error (`Flaky`) with `max_requests=3` makes no second call and shows only that error |
| 9 | `test_suggestion_routes.py`: Find more adds exactly one call; with one stored of 3 there is no `discovery-status`; the existing "No new recipes found" test still passes |
| 10 | service test with `caplog`: one warning containing `anthropic`, `m1`, `web_search`, `LlmUnavailableError`; not `sk-test` and not the message text; `exc_info` is None |
| 11 | service test: a helper opens a second `sqlite3` connection to the test database with `timeout=0`, runs `BEGIN IMMEDIATE` then `ROLLBACK`; call it from client and finder subclasses inside `find_recipe_urls`, `test_scrape` and `create_from_url`, with two URLs, one allow-listed and one whose import fails followed by another |
| finder contract | `tests/unit/test_llm_prompt.py` (URLs listed; no section when empty; newlines collapsed); one request-body test in each `tests/integration/test_llm_{anthropic,openai,gemini}.py`; `tests/unit/test_fake_llm.py` (replies order, exhaustion, `excluded_urls`) |
| 12 | QA: view the plan page with a shortfall at desktop and phone width |

Existing tests to update (below acceptance only):

- `test_plan_discovery_routes.py::test_regenerate_clears_and_reruns_discovery`: one URL against a
  target of 3 now gives 3 calls for create and 3 for regenerate, so `len(calls) == 6`; also assert
  the status `Found 1 of 3 web recipes`.
- Any other test that fails because of a call count or a new status: change only that expectation.
  Direct `discover(plan_id)` tests keep the default of 1 request and should not need changes.

## Risks

- Existing scenarios with fewer URLs than the target now make 3 calls and show the shortfall.
- A run can take up to 3 searches while the request is still synchronous (the overlay is T050).
- With per-suggestion commits, a crash during an auto-import leaves a `pending` row. That is a
  reviewable suggestion, so it is acceptable.
- T046 also adds LLM failure logging; it is in `classification.py`, so any overlap is small.
- Whether a real model honours the excluded list is only proven live; the app filters repeats anyway.

## Decisions

- `run.seen` itself is the excluded list, filled before the drop rules, in normalised form; URLs that
  cannot be normalised are left out — one set, same drop behaviour, and such URLs can never be stored.
- On an error, auto-import notes are not shown, only the error — the task says "shows only the
  error", and this matches today's Mealie-error behaviour.
- Find more also sends the plan's stored suggestion URLs as `exclude_urls` — ADR-016 says every URL
  seen for the plan; dropped URLs from earlier discoveries are not stored, so they are not resent.
- The log's provider is the registry id and the model comes from a new
  `ProviderService.active_model()` — the service has no other way to name the model without the key.
- The shortfall uses the existing neutral status style with no markup change — it is neither success
  nor failure; other mockup differences predate this task.
- Remove the unused `import pytest` with the AT-035 skip markers and set AT-035 `enabled = true` —
  lint would fail otherwise, and the manifest tracks what is on.
