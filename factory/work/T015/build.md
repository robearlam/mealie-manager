# T015 Build: Mealie scrape preview and import

Run: RUN-2026-11-30-T015-BUILD-3 (fix pass). Base commit `fc3e8c10d19def39ee31859471d1d9e5e7c6c723`.

## Summary

Fix pass for the blocking QA issue and the CI failure supplied by a human (`factory/work/T015/ci-failure.md`). Real Mealie v2.8.0 answers 500 to `test-scrape-url` and `create/url` for a local address (SSRF protection, `InvalidDomainError`), so the scrape contract tests that expected success on the fixture page could never pass.

- `tests/contract/test_mealie_scrape.py` rewritten. For both the recipe page and the no-recipe page, `test_scrape` and `create_from_url` against the fixture server assert `MealieApiError` with status 500 and an unchanged recipe count. The no-recipe test no longer passes by accident, because it asserts the specific status.
- `tests/fakes/fake_mealie.py`: new `mark_local(host)`. A marked host gets 500 on both scrape calls, checked before `pages`. Other fake behaviour is unchanged.
- `tests/unit/test_mealie_client_scrape.py`: new `test_local_address_is_500_on_both_calls_and_creates_nothing`. The existing unit tests keep the happy paths (preview, import, org URL, duplicate) against the fake on a public-looking URL.
- Decision recorded in the plan's Decisions section and as an ADR-005 consequence.
- `fixture_base_url` is unchanged and the `pytest.fail` was not restored. `.github/` is untouched. Non-blocking QA issues were left alone.

## Files Changed

- `tests/contract/test_mealie_scrape.py`
- `tests/fakes/fake_mealie.py`
- `tests/unit/test_mealie_client_scrape.py`
- `factory/work/T015/plan.md`
- `factory/adr/ADR-005-mealie-integration.md`
- `factory/work/T015/build.md`

## Validation Evidence

- `factory/validate all`: PASS (3/3). A first run failed lint on import order in `tests/fakes/fake_mealie.py`; I fixed it and reran.
  - lint: ruff check and format passed (124 files formatted).
  - typecheck: mypy strict, no issues in 119 source files.
  - test: 658 passed, 41 skipped. The skips include the contract tests, because `MEALIE_TEST_URL` is not set here.
- The contract tests could not run here, since they need a real Mealie. They are checked against the human's CI evidence only. They pass collection and mypy.

## Acceptance Tests Enabled

None. The task's `Acceptance tests:` line is None, and `factory/backlog/acceptance.toml` is unchanged.

## Assumptions and follow-ups

- The contract tests rely on the fixture URL host being treated as local by Mealie, as the human's CI evidence shows. A human is adding `MEALIE_TEST_FIXTURE_BASE_URL` to `.github/workflows/ci.yml`.
- The scrape happy path is now proven only against `FakeMealie`. The wire shapes for a successful scrape and for a 409 duplicate remain unconfirmed against real Mealie.
- The fixture server binds 0.0.0.0 and defaults to port 80 when the base URL has no port. This is non-blocking and is left to T022.
