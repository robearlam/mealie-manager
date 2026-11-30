# CI failure on PR #17 (T015 Ship), supplied by a human

1. **CI had no fixture URL.** Every scrape contract test failed with `MEALIE_TEST_REQUIRED=1 but MEALIE_TEST_FIXTURE_BASE_URL is not set`. A human is adding this to `.github/workflows/ci.yml` on main: `MEALIE_TEST_FIXTURE_BASE_URL=http://host.docker.internal:8765`, with `--add-host=host.docker.internal:host-gateway` on the mealie service.

2. **Once the fixture URL is set, real Mealie v2.8.0 refuses to scrape it.** A human checked this against a real Mealie: `POST /api/recipes/test-scrape-url` and `create/url` for `http://host.docker.internal:18765/lentil-soup.html` return **500**. Mealie's log shows:
   `mealie.pkgs.safehttp.transport.InvalidDomainError: invalid request on local resource: http://host.docker.internal:18765/lentil-soup.html -> 192.168.65.254`
   Mealie blocks private and local addresses (SSRF protection), so a local fixture page can never be scraped. Result: 3 failed, 14 passed.

**Fix (as your plan says: "If the pinned Mealie rejects private addresses, the happy-path tests assert the error path instead"):** the scrape and import contract tests against the fixture server should assert that real Mealie refuses a local address, i.e. `MealieApiError` with status 500, and that nothing is created. Record this in the plan's Decisions and as an ADR-005 consequence. Make `FakeMealie` and the unit tests agree with the real behaviour for that case. Keep the happy-path behaviour covered by unit tests against `FakeMealie`. Do not edit `.github/`.
