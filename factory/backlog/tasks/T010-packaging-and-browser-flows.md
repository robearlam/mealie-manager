# T010 — Packaging and browser flows
Epic: E4
Milestone: M1
Depends on: T008, T009
Size: M
Priority: 10
Acceptance tests: None

## Summary

Ship the app as one Docker image with a compose example, and prove the critical flows in a real
browser.

## Scope

In scope:
- `Dockerfile` (uv, single worker, data volume, `/healthz` healthcheck) and `docker-compose.yml`
  running the app next to Mealie; `MEALIE_MANAGER_SECRET_KEY` documented and required.
- `live_server` fixture (uvicorn in a thread with the fakes) and `@pytest.mark.browser` Playwright
  tests: first-run setup and login; connect Mealie, generate a plan, edit one slot and save it.
- CI workflow runs the pinned Mealie v2 service for contract tests with `MEALIE_TEST_REQUIRED=1`
  and installs Chromium.
- README section: setup, environment, running with compose.

Out of scope: the approve/deny browser flow (M2), live LLM smoke tests.

## Acceptance Criteria

- [ ] `docker build` succeeds and the container starts and answers `/healthz` (documented command;
      automated only where Docker is available).
- [ ] The browser tests pass under `factory/validate test`.
- [ ] All M1 acceptance tests (AT-001 to AT-008) are enabled and passing.
- [ ] `factory/validate all` passes.

## Notes

Browser tests cover only the flows listed; keep them few.
