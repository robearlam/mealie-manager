# T015 QA Review: Mealie scrape preview and import

Run: RUN-2026-11-30-T015-QA. Base commit `fc3e8c10d19def39ee31859471d1d9e5e7c6c723`.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint PASS, typecheck PASS, test PASS (657 passed, 41 skipped). The 4 new contract tests collect and skip, so they are unproven until T022 (see Test Coverage Review). There are no blocking issues.

## Acceptance Criteria Review

1. `test_scrape` request and preview: met. It posts `{"url","useOpenAI": false}` to `api/recipes/test-scrape-url` with `SCRAPE_TIMEOUT` (30 s) and echoes the caller's URL. It drops empty lines and uses `_servings`. Tests: `test_scrape_posts_url_with_30s_timeout_and_returns_preview`, `test_scrape_servings_of_zero_is_none`.
2. `test_scrape` error mapping: met. `_post` maps transport errors to `MealieUnreachableError`, 401/403 to `MealieAuthError` and other non-2xx to `MealieApiError`. `test_scrape` itself raises `MealieApiError` for a non-JSON body, a non-object body, a blank name and no usable ingredient. These are covered by `test_scrape_failures_raise_mealie_errors` (parametrised).
3. `create_from_url`: met. It posts `{"url","includeTags": false}` once, with the 30 s timeout. It requires a non-empty string reply. Tests: `test_create_from_url_posts_body_and_returns_slug` and `test_create_from_url_failures_raise_mealie_errors`.
4. No retry: met. `_post` has no retry loop, and `test_scrape_calls_are_not_retried` covers 503 and a connect error.
5. Writes: met. `test_scrape_writes_nothing` and `test_create_from_url_is_one_write`.
6. `org_url`: met. `test_imported_recipe_has_org_url`.
7. No new error class or user-facing string: met. The diff shows only `MealieApiError` and existing classes.
8. camelCase confined to the client: met. `test_mealie_wire_names_stay_in_the_client` checks it.
9. `FakeMealie` behaviour: met. Unknown URL gives 400, a wrong key gives 401, empty pages give 200 on test-scrape, and a duplicate `org_url` gives 409.
10. Contract tests: partly verified. They exist, skip without `MEALIE_TEST_URL`, and the fixture skips or fails without `MEALIE_TEST_FIXTURE_BASE_URL`. The `mealie_http` fixture deletes created recipes, so none are left behind. I could not run them, so the behaviour they assert against real Mealie is unconfirmed.
11. `factory/validate all`: met (reproduced).

Plan conformance: the design matches the plan. `_post` holds the shared mapping, `_post_json` keeps its old behaviour on top of it, and `ScrapePreview` is in `domain/models.py`. The existing write tests pass unchanged. There are no skip-marker changes and no acceptance tests touched.

## Correctness Pass Findings

1. Contract duplicate-import assumption (`tests/contract/test_mealie_scrape.py:54`): confirmed as a risk, non-blocking (Medium). Real Mealie may import a duplicate with a suffixed slug and return 201, in which case `test_create_from_url_twice_raises_mealie_error` fails when it first runs. The plan lists this wire shape as an unverified risk, and the task criteria themselves specify 409. So it is not a defect in the delivered code. The fake and its 409 test follow the plan's design. T022 is the first real run, and the testing standard requires the fake to be fixed in the same change if Mealie differs. The `mealie_http` cleanup would also remove a suffixed duplicate. Recorded under Follow-ups.
2. Fixture server binds `0.0.0.0` with a port-80 fallback (`tests/contract/conftest.py:80`): confirmed, Low, non-blocking. The plan specifies `0.0.0.0` because Mealie, possibly in a container, must reach it. The server is session-scoped, test-only, and serves only static fixture pages. The port-80 fallback is an unlikely misconfiguration. It could fail with a `PermissionError`, which is a loud failure, not a false pass.
3. `log_message(self, format, *args)` shadows a builtin (`tests/contract/conftest.py:65`): rejected. The signature must match the base class override, and lint passes. The `# noqa: S104` is on the `0.0.0.0` bind and is needed, since the bandit rules are enabled, so it is not redundant.
4. Blank-name and no-ingredient pages surface as the generic "Mealie returned an error (200)" (`clients/mealie.py:144`): rejected as a defect. PRD F06 says an unparseable URL "is dropped and is not shown", with no user-facing wording. Task criterion 7 also requires the existing messages and no new strings. The plan records this as a decision.
5. The fake renames the slug after `add_recipe`, so `_test_scrape` reports an unsuffixed slug (`tests/fakes/fake_mealie.py:335`): confirmed, Low, non-blocking. No client code or test reads the `slug` of a test-scrape reply, because the client ignores it. It matters only for fake fidelity. Real Mealie's test-scrape slug is likewise not what the import returns.

No spec questions arise, so `factory/decisions.md` is unchanged.

## Issues

1. Medium, non-blocking: the contract duplicate test and the fake's 409 rest on an unverified Mealie assumption (finding 1). It does not block because the plan and criteria specify 409 and defer verification to T022.
2. Low, non-blocking: the fixture server binds all interfaces and falls back to port 80 (finding 2). It is test-only, and the plan specifies the bind.
3. Low, non-blocking: the fake's test-scrape slug can differ from the import slug (finding 5). Nothing consumes it.

## Test Coverage Review

- Every criterion from 1 to 9 has a unit test that would fail without the change. The client tests use scripted transports for the wire shape, and the fake-backed tests check the writes and `org_url`.
- The existing `test_non_get_is_a_write_but_test_scrape_is_not` still passes unchanged, and the write and fake suites pass.
- Contract coverage (criterion 10) collects and skips here. Criteria 10 and the real-Mealie shapes (failed-scrape status, duplicate status, `recipeServings`, private-address handling) are unverified until T022. I did not count them as passed.
- No pending acceptance tests were enabled, as the task states. The skip markers are untouched.

## Follow-ups

Candidate follow-up task (fold into T022's first real contract run): run `tests/contract/test_mealie_scrape.py` against the pinned Mealie. Confirm the duplicate-import status and the failed-scrape status, and whether `recipeServings` is present. Also check whether the private-address fixture URL is accepted. Fix `FakeMealie` and the contract assertions in the same change. Optionally bind the fixture server to a configurable host, and have the fake report the post-collision slug in test-scrape.
