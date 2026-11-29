# T003 QA Review: Mealie connection settings

Run: RUN-2026-11-30-T003-QA-2. Base commit: aa45294. Reviewed: HEAD add8048 on `task/T003-mealie-connection-settings`. This is a full re-review. It replaces the round 1 review (RUN-2026-11-30-T003-QA) and does not inherit its verdict.
Inputs: task file, `factory/work/T003/plan.md`, `factory/work/T003/build.md`, `git diff aa45294..HEAD`, the testing and design standards, `factory/decisions.md`, and the second correctness-pass carry-forwards.

## Verdict

**Pass With Minor Issues**

The round 1 blocking issue is fixed. `base.html` now carries an `htmx-config` meta tag that makes htmx 2.0.4 swap 422 responses, and a test pins it. I checked the vendored `htmx.min.js` and the fix works (details under criterion 8). I found no regressions. `factory/validate all` passes (lint, mypy strict, 162 passed, 68 skipped). Only non-blocking issues remain, and they are grouped as one follow-up.

## Acceptance Criteria Review

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | AT-001: three skip markers removed, nothing else changed, all pass | Met | The diff of `test_f01_mealie_connection.py` shows only the three `@pytest.mark.skip` lines and the then-unused `import pytest` deleted. Ruff F401 requires removing the import, and the build record discloses it. No assertion changed. All three pass. |
| 2 | Test responds 200 with "Connected", version as reported, count; writes nothing | Met | `services/settings.py::_check` builds the message from `about.version` unchanged. `test_test_success_shows_version_and_count_and_writes_nothing` asserts the exact text and that nothing is stored. |
| 3 | 401/403, unreachable, version < 2 and other errors give the given messages with no 500 | Met for the listed paths | `clients/mealie.py::_get_json` and `_get`. Unit tests cover 401, 403, foreign host, ReadTimeout, 500, malformed body, the 503 retry and the version check. Route tests cover the unreachable and old-version texts. A malformed URL can still reach a 500 (non-blocking issue 1). |
| 4 | Save persists only on success; a failure leaves stored values as they were | Met | `MealieSettingsService.save` returns early unless `result.ok`. Three service and route tests cover fresh-database, previous-connection and rejected-key cases. |
| 5 | Saved URL in input, masked key, empty password input, key in no body, log or DB plaintext | Met | The partial renders `type="password"` with `value=""`. `test_save_success_persists_and_get_shows_masked_key` checks the input, the masked text, both bodies, the Fernet column and `caplog`. |
| 6 | Blank key with a saved readable key uses the stored key | Met | `_resolve_key`. `test_blank_key_reuses_stored_key` asserts the `Authorization` header carries the stored key. |
| 7 | Undecryptable stored key shows the unreadable message, 200, and re-entry works | Met | `view()` catches `SecretUnreadableError`. `test_changed_secret_key_shows_message_and_allows_re_entry` rebuilds the app with a new secret over the same data dir. |
| 8 | Field validation gives 422 with `error-base_url` / `error-api_key`, and no request to Mealie | Met (fixed since round 1) | The server side is unchanged and covered by `test_validation_errors_are_422_and_make_no_request` (6 cases). Browser side, checked by reading the vendored file: the htmx 2.0.4 default `responseHandling` is `[{204,swap:false},{[23]..,swap:true},{[45]..,swap:false,error:true}]`. The `Pn` function returns the first matching rule, and `$n` merges `meta[name="htmx-config"]` into `Q.config` with `ce` at DOMContentLoaded, so the array is replaced as a whole. The new meta in `base.html` lists `204`, `[23]..`, then `422` (`swap:true`, `error:false`), then `[45]..`, then a `...` catch-all that doesn't swap. 422 is matched before the generic 4xx rule, so the partial is swapped into `#mealie-settings` (`hx-swap="outerHTML"`). Other codes keep their default behaviour. The meta sits in `<head>`, before the script, and is valid JSON. `test_htmx_swaps_422_validation_responses` parses the meta and asserts the 422 rule and its order. The status stays 422, as the design standard requires. |
| 9 | Guarded; HTMX gets the partial and a plain post gets the full page, 200 after a result | Met | The router is in `GUARDED_ROUTERS`. `test_guest_is_redirected_from_all_settings_routes` and `test_htmx_gets_partial_and_plain_post_gets_full_page` cover it. The T002 structural guard test still passes. |
| 10 | FakeMealie `GET /api/recipes` with envelope; `about()` / `recipe_count()` unit and contract tests | Met (contract not run) | `fake_mealie.py::_list_recipes`, `test_recipe_listing_returns_pagination_envelope`, `test_recipe_count_uses_total[0,2,150]`. The contract tests exist but could not be run (see below). |
| 11 | `logged_in_client` saves through `POST /settings/mealie` | Met | `tests/conftest.py`. `test_logged_in_client_has_saved_connection` covers it. |
| 12 | Contract conftest follows the standard; the file collects and skips without `MEALIE_TEST_URL` | Met for gate and collection; login and cleanup unverified | `gate.py` is unit-tested. The validate output shows the four contract tests skipped with "MEALIE_TEST_URL is not set". |
| 13 | `factory/validate all` passes | Met | Reproduced this round: `RESULT: PASS (3/3 passed)`, 162 passed, 68 skipped. |

Task-file criteria: the key is never rendered in full or logged (criterion 5), a failed test never writes (criteria 2 and 4), an undecryptable key shows a message (criterion 7), and validate passes (criterion 13). All met.

### Regression check against round 1

The fix commits `24c16d3` and `add8048` touch only `base.html`, `tests/integration/test_web_shell.py` and `build.md`. The test change adds one test and an `import json`. The existing `test_base_template_has_nav` and `test_htmx_is_served` are unchanged. No existing assertion was weakened. The acceptance file diff against the base still shows only the skip markers and the unused import removed.

### Checks not run

- **Contract tests against a real Mealie** (`tests/contract/test_mealie_connection.py`, and the conftest's admin login, API-token creation and snapshot cleanup). No `MEALIE_TEST_URL` is available here. The contract half of criterion 10 and the login and cleanup half of criterion 12 are **not counted as passed**. The real response shapes (`version`, `total`, the token endpoint, `perPage=-1`) are unproven until CI runs with a pinned Mealie.
- **Browser behaviour of the HTMX swap.** There is no Playwright test for it (the testing standard reserves browser tests for T010's flows). I verified the fix by reading the vendored htmx 2.0.4 source and the meta config, not by driving a browser. Criterion 8's browser half rests on that reading plus the config test.
- **The behaviour of httpx on malformed URLs** (issue 1). Only validate and read-only git are available, so I couldn't run it.

## Correctness Pass Findings

Round 2 findings:

1. **[important] `clients/mealie.py:112`: only `httpx.TransportError` is mapped; `InvalidURL` / `DecodingError` escape as a 500 for `http://` or `http://[abc`.** **Confirmed in part, non-blocking (Medium).** `MealieForm` checks only the scheme prefix, so such input passes validation. `httpx.Client(base_url=...)` is built in `MealieClient.__init__`, outside the `try` in `_get`, and `_check` catches only `MealieError`. A broken IPv6 literal such as `http://[abc` should raise `httpx.InvalidURL` and give a 500. I could not run it, so this comes from reading the code. `http://` after `rstrip("/")` becomes `http:/`, whose result I can't predict (probably a `TransportError` subclass such as `UnsupportedProtocol`, already handled). `DecodingError` on a gzip-corrupt body is a further, rarer path, and it is a `RequestError`, not a `TransportError`. The line number in the finding (112) is `recipe_count`; the relevant code is lines 81 and 137. Severity: this is an edge case outside normal use (a typo in a URL field by the authenticated admin), it writes nothing, and it breaks no acceptance criterion. The same bar as round 1 applies. It does not block. See issue 1.
2. **[nit] `clients/mealie.py:99`: redirects not followed; a 301 shows "Mealie returned an error (301)".** **Confirmed behaviour, non-blocking (Low).** It matches the plan's error mapping. Not following redirects avoids sending the bearer key to another origin. See issue 2.
3. **[nit] `security.py:77`: `mask` shows the last 4 characters of a 5-character secret.** **Rejected as a defect (spec question).** The design standard and criterion 5 fix the display as `••••` plus the last 4. The decision in `decisions.md` ("T003 QA", RUN-2026-11-30-T003-QA) stands. No new entry is needed.
4. **[nit] `services/settings.py:71`: `save()` calls `_resolve_key` twice; the second call is outside the `try` and could raise `_KeyProblemError` and give a 500 on divergent state.** **Confirmed in part, non-blocking (Low).** After `_check` returns `ok`, the first `_resolve_key` succeeded, so the second one succeeds unless the settings row changes between the two calls. There is one admin and one worker (ADR-001), and the session is not shared across requests, so I can't construct a normal-use path. It folds into the existing "resolve once" cleanup (issue 3).

Round 1 findings (blank key reused for any URL, unparseable version accepted, status area on error paths, and the HTMX 422 swap) are resolved as recorded in `factory/decisions.md`. The HTMX one is now fixed.

Build notes:
- **POSTs render 200 in place instead of 303.** Intentional and recorded in the T003 plan decisions. Not an issue.
- **Contract harness login and cleanup are unverified.** Confirmed. Listed under Checks not run.

## Issues

All issues are non-blocking.

1. **Medium (non-blocking): a malformed URL can produce a 500.** `httpx.InvalidURL` raised from `httpx.Client(base_url=...)` in `MealieClient.__init__` (for example for a broken IPv6 literal or an invalid port) is not a `MealieError` and escapes `_check`. Non-blocking because it is an edge case (a malformed URL typed by the authenticated admin), outside criterion 3's listed failure paths, and nothing is written. Fix: construct the client inside the `try` and map `httpx.InvalidURL` (and `httpx.RequestError` more generally) to `MealieUnreachableError`, or validate parseability in `MealieForm` with the existing scheme message. Add a unit test for a bad-port or bad-IPv6 URL.
2. **Low (non-blocking): an http to https redirect shows "Mealie returned an error (301)".** It matches the plan's error mapping, gives the status, and the user can correct the scheme. Nothing crashes or saves wrongly. Possible improvement: for 3xx, say that Mealie redirected and suggest checking the scheme or host. Do not follow redirects automatically, because that would send the bearer key on.
3. **Low (non-blocking): `save()` resolves and decrypts the key twice** (once in `_check`, once after), and the second call is outside the `try`. The result is correct in all reachable states. Simplification: have `_check` return the resolved key.
4. **Low (non-blocking): `services/settings.py` imports `mealie_manager.web.messages`.** This points upward (services to web), against AGENTS.md's "imports point downward only". The plan prescribed `web/messages.py` as the home for these strings, so this follows the plan. No runtime effect and no cycle today. Fix: move the constants to a layer-neutral module and re-export from `web/messages.py`.
5. **Low (non-blocking): the Mealie error message text is defined twice.** Each exception sets one string in `__init__` and another in `user_message`. The plan also listed constants such as `MEALIE_REJECTED_KEY` in `web/messages.py`, and the build kept them in the client (disclosed). The user-facing text is correct and tested. Cleanup: one definition per message.

## Test Coverage Review

- Each criterion has at least one test that would fail without the change: the three AT-001 tests, the route tests for criteria 2, 4, 5, 7, 8, 9 and 11, the service tests for 4 and 6, and the unit tests for the client, secrets, forms, fake and contract gate.
- The fix for criterion 8 is pinned by `test_htmx_swaps_422_validation_responses`. It would fail if the meta were removed or if the 422 rule came after the generic 4xx rule. It does not exercise a real browser swap. That gap is accepted for now because browser tests belong to T010, and the config was checked against the vendored source.
- Existing tests: the only edited existing test remains `test_fake_mealie.py::test_unknown_endpoint_raises_unexpected_request` (path change required by the plan, intent kept). The acceptance file diff shows no weakened or removed active assertion.
- Gaps (non-blocking):
  - No test covers the invalid-URL path (issue 1).
  - The plan's route-level "500 from the fake shows 'Mealie returned an error (500)'" is covered only at client unit level. The service maps it generically, so the risk is low.
- Determinism: all tests use `FakeMealie` and scripted `MockTransport`s, with a temp DB per test. No real network.
- Contract tests skip without `MEALIE_TEST_URL`, as required. Their real-Mealie behaviour is not verified here.

## Follow-ups

**Candidate follow-up task: "Mealie settings hardening"** (non-blocking issues 1 to 5):
- Build `MealieClient` inside the `try` and map `httpx.InvalidURL` and other `httpx.RequestError`s to a user message, with a unit test for a bad-port or bad-IPv6 URL.
- Give a clearer message when Mealie answers with a redirect (3xx), without following it.
- Have `_check` return the resolved key so `save()` resolves it once.
- Move the message constants to a layer-neutral module so that `services/` no longer imports `web/`.
- Keep one definition per Mealie error message.
