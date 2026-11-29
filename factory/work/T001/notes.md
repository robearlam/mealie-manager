# T001 notes

- Plan written and advanced.
- First Build parked: HTMX download denied. A human then supplied the real htmx 2.0.4 file, and Build REV2 committed 71260bd. I re-ran `factory/validate all` myself and it passed (35 passed, 74 skipped).
- Carry-forward: the planner couldn't run factory-verify, so the plan headings are unchecked against the template.
- Build could not check wheel contents (`uv build` denied). Follow-up for T010 (see below).
- Correctness pass (medium): 7 findings (2 important, 5 nit), all passed to QA to confirm or reject against the plan. QA's decisions are recorded below.

## QA decisions
- QA: Pass With Minor Issues. Of the 7 findings, 4 were confirmed (1, 2, 4, 5), 1 was confirmed as docs-only (7), and 2 were rejected or deferred (3: single process per ADR-001/004; 6: T002 owns nav and CSRF per ADR-008). None are blocking.

## Follow-ups
- Before T004: fix the SystemClock `today()` local-date rule (server timezone), make `created_at` timezone-aware on load, make the alembic.ini URL use `data_dir`, and make config errors list all invalid fields.
- T010: verify migrations, templates and static files ship in the wheel. Use `/healthz` for the Docker healthcheck. `factory/skeleton.md` still says `/health`.
