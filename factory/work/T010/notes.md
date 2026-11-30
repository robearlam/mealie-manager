# T010 notes

- Build committed 3286ca8; `factory/validate all` re-run by orchestrator: pass (548 passed, 36 skipped).
- Build could not touch `.github/` (guarded) or write `.env.example`. So CI Mealie service, `MEALIE_TEST_REQUIRED=1`, `docker` job and the compose/CI tag-equality test are NOT done. Unverified: Docker build, Mealie tag v2.8.0, T009 save path against real Mealie.
- Correctness pass: 6 findings (all nits): unpinned uv image, bind-mount ownership, depends_on without healthcheck, networkidle waits, live_server swallowing thread errors, global collection hook. Passed to QA to confirm/reject.
- Planner had no shell; plan headings not verified with factory-verify.

- QA: Pass With Minor Issues. Findings 1, 2, 4 confirmed (Low), 5 partly, 3 and 6 rejected. CI gap judged non-blocking (Build guarded out of .github/).

## Follow-ups
- Pin uv image, document bind-mount ownership, add `.env.example`, replace networkidle with element waits, add tag-equality test, fix whatever first real-Mealie contract run exposes (incl. T009 save path).
- Add Mealie service, `MEALIE_TEST_REQUIRED=1` and `docker` job to ci.yml (human/factory; agents are blocked from .github/).
