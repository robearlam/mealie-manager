# T015 QA Review: Mealie scrape preview and import

Run: RUN-2026-11-30-T015-QA-3. Base commit `fc3e8c10d19def39ee31859471d1d9e5e7c6c723`. Full re-review. It replaces the round 2 review (Issues Found).

## Verdict

Pass With Minor Issues

The round 2 blocking issue is resolved. The scrape contract tests now assert what real Mealie v2.8.0 does (500 for a local address, nothing created). `FakeMealie.mark_local` reproduces that refusal, and the unit tests cover it. I re-ran `factory/validate all` this round: lint, typecheck and test all pass (658 passed, 41 skipped). The contract tests skip because `MEALIE_TEST_URL` is not set here, so they were not run against a real Mealie. That is a check I could not run. Criterion 10 therefore rests on the human-supplied `ci-failure.md` for the 500 behaviour, and on collection and skip only for the new assertions.

## Acceptance Criteria Review

1. `test_scrape` posts the right body with a 30 s timeout and returns `ScrapePreview`: met. See `clients/mealie.py` `test_scrape` and `_scrape_preview`, and the unit test `test_scrape_posts_url_with_30s_timeout_and_returns_preview`.
2. Error mapping (401/403, other non-2xx, transport, non-JSON, non-object, blank name, no ingredients): met. Covered by `test_scrape_failures_raise_mealie_errors`.
3. `create_from_url` posts once, returns the slug, and maps 409, 400, 401/403, 5xx, transport errors and a bad reply: met.
4. No retries: met (`test_scrape_calls_are_not_retried`).
5. Writes: met. `test_scrape_writes_nothing` and `test_create_from_url_is_one_write`.
6. `org_url` is set after import: met (`test_imported_recipe_has_org_url`).
7. Existing error classes and messages only: met. The diff adds no error class and no user-facing string.
8. camelCase names only in the client, the fake and the tests: met (`test_mealie_wire_names_stay_in_the_client`).
9. `FakeMealie` handlers: met. Both handlers exist, and `mark_local` is new and tested by `test_local_address_is_500_on_both_calls_and_creates_nothing`.
10. Contract tests cover both methods against the pinned Mealie: met via the plan's stated fallback. The contract tests assert `MealieApiError` status 500 and an unchanged recipe count for both methods, on both pages. The fallback is recorded in `plan.md` and as an ADR-005 consequence. The requirement to fail rather than skip under `MEALIE_TEST_REQUIRED=1` when the fixture URL is unset is still not met. That is Issue 2, which round 2 classed as non-blocking. I apply the same bar and do not tighten it. The tests leave nothing behind (`mealie_http` cleans up).
11. `factory/validate all` passes: met, reproduced this round.

## Check of the round 2 blocking issue

- Contract assertions now match the real behaviour in `ci-failure.md` (500, `InvalidDomainError`). `FakeMealie` agrees with them, which satisfies "fix the fake in the same change".
- The happy paths remain covered by unit tests against the fake: preview, import, `org_url`, 409 duplicate and slug collision.
- `.github/` is untouched. The decision is recorded in `plan.md` and ADR-005.
- Resolved.

## Correctness Pass Findings

1. `tests/contract/test_mealie_scrape.py:24`: the contract tests never exercise a successful scrape or import against real Mealie. Confirmed as a fact, but not a defect. It is the plan's and ADR-005's stated fallback, and it satisfies criterion 10 as recorded. The real success shapes (servings, slug, 400, 409) stay unverified, which is T022's job. Non-blocking (Issue 3).
2. `test_mealie_scrape.py:29` hard-asserts 500: confirmed as a brittleness, Low, non-blocking. The 500 is what the pinned v2.8.0 returns, and the pin is deliberate. A different status after an upgrade would fail loudly and prompt a review, not give a false pass. The assertion does confirm that the call was refused and nothing was created. Non-blocking (Issue 4).
3. `conftest.py:83` binds `0.0.0.0` and ignores the URL host. A busy port raises `OSError` (loud, not a false pass). Shutdown is not in `try/finally`. Confirmed, Low, non-blocking, test harness only. `server_close` being skipped on a failed teardown is harmless for a daemon thread in a session fixture. Non-blocking (Issue 5).
4. `clients/mealie.py:150`: `MealieApiError(200, ...)` for a blank name or no ingredients. Rejected as a defect. The PRD has no exact wording for this case (grep for "unparse", "F06", "F07" and "F09" finds nothing relevant in `factory/prd.md`). The plan (criterion 2, line 134) deliberately chose the existing `MealieApiError(200, ...)` and criterion 7 forbids a new user-facing string. The generic user message is the planned behaviour. Any PRD-specific wording belongs to T017 and T018, which turn on the F06 web tests.
5. `clients/mealie.py:387`: a 409 duplicate handled generically is the planned behaviour (criterion 3 says "raises the matching MealieError subclass"). The `ReadTimeout` on create reading as "unreachable" was confirmed in round 2: Low, non-blocking, edge case, ADR-005 sets one POST with no retry (Issue 6).

## Issues

No blocking issues.

1. Resolved: the round 2 blocking issue (contract tests asserting behaviour real Mealie refuses). See above.
2. Medium, non-blocking: with `MEALIE_TEST_FIXTURE_BASE_URL` unset, the scrape contract tests skip even under `MEALIE_TEST_REQUIRED=1`. Criterion 10 says they fail instead. It does not breach the testing standard, which gates on `MEALIE_TEST_URL` only. It is a spec question and was already recorded in `factory/decisions.md` in round 2. Restore the fail once CI sets the fixture URL.
3. Medium, non-blocking: real-Mealie success shapes (servings, slug, 400 failed scrape, 409 duplicate) are unverified. This is by the recorded fallback, and T022 owns it.
4. Low, non-blocking: the contract tests hard-assert status 500, which depends on the pinned Mealie version.
5. Low, non-blocking: the fixture server binds all interfaces, falls back to port 80, ignores the URL host, and has no `try/finally` around shutdown.
6. Low, non-blocking: a `ReadTimeout` on `create_from_url` reads as "Could not reach Mealie" although Mealie may have created the recipe.
7. Low, non-blocking: the fake's test-scrape slug can differ from the import slug on a collision.

## Test Coverage Review

- Each criterion from 1 to 9 has a unit test that fails without the change.
- Criterion 10: the contract tests collect and skip without `MEALIE_TEST_URL`. I could not run them here. The 500 behaviour they assert was observed by the human in `ci-failure.md`. The no-recipe case is no longer a false pass by accident, because it now asserts status 500 and an unchanged recipe count.
- `FakeMealie.mark_local` has its own test, and the 400, 401, 409 and slug-collision cases are covered against the fake.
- No pending acceptance tests or skip markers were touched. No earlier acceptance test file was changed in this increment, so there is no contract regression to check.

## Follow-ups

Candidate follow-up task for T022 (not blocking), in `notes.md`:
- Run `tests/contract/test_mealie_scrape.py` against pinned Mealie with the fixture URL set in CI.
- Verify the happy-path wire shape (duplicate status, `recipeServings`, failed-scrape status) if a publicly reachable page can be used offline-safely, and fix `FakeMealie` and the assertions together.
- Make the fixture server's bind host and port configurable, with `try/finally` on shutdown.
- Restore `pytest.fail` in required mode once CI sets the fixture URL.
- Consider a distinct error for a timed-out write.
