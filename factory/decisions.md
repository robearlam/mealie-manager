# Decisions

## Decomposition (RUN-2026-11-29-PROJECT-DECOMP)

- **Feature 9 split across milestones.** The PRD's Delivery Milestones put feature 9 wholly in
  milestone 1. Its examples about an LLM reply with no URL and a failed test-scrape need web
  discovery, which is milestone 2. The library examples (planned recipes have Mealie ids) are in
  `test_f09_never_invent.py` (M1, AT-005); the web examples are in `test_f09_never_invent_web.py`
  (M2, AT-013). The milestone feature lists are otherwise unchanged.
- **Feature 12's web example moved.** The example about a web suggestion whose URL matches a
  recently planned recipe needs suggestions, so it lives in `test_f06_web_suggestions.py` (M2).
- **One acceptance test entry per PRD feature file**, each file holding one test per PRD example,
  so the test registry stays readable and a task enables whole files.
- **Acceptance tests read HTML with a small stdlib parser** in `tests/acceptance/helpers.py`, so
  they need no new dependency. The testing standard mentions bs4; T001 may add it, but these
  tests do not depend on it.
- **Health route.** The skeleton serves `/health`; the design standard says `/healthz`. T001
  moves it to `/healthz` and updates its test.

## T001 (RUN-2026-11-30-T001-PLAN)

- T001 (RUN-2026-11-30-T001-PLAN): First revision creates only `app_settings`, `plans`, `plan_slots`, `recipe_cache`; later tables come with their tasks — the task scope lists exactly these.
- T001 (RUN-2026-11-30-T001-PLAN): `password_version` column is added to `app_settings` in the first revision — ADR-008 requires it and T002 then needs no migration for it.
- T001 (RUN-2026-11-30-T001-PLAN): `Settings` validates the secret key (min 32 chars) and `create_app` raises a `ConfigError` with a readable message — one rule everywhere, no raw pydantic traceback.
- T001 (RUN-2026-11-30-T001-PLAN): `Overrides` is a typed frozen dataclass (`clock`, `mealie_transport`) rather than a dict — mypy strict; later tasks add fields.
- T001 (RUN-2026-11-30-T001-PLAN): `FakeMealie` registers only `GET /api/app/about` now; other endpoints come with the task adding the client method and contract test — testing standard.
- T001 (RUN-2026-11-30-T001-PLAN): `FixedClock` lives in `src/mealie_manager/clock.py` — the task scope names it there.
- T001 (RUN-2026-11-30-T001-PLAN): Only `respx` is added as a dev dependency, not `bs4` — acceptance helpers use a stdlib parser.
- T001 (RUN-2026-11-30-T001-PLAN): `/health` is removed with no redirect — the task requires `/healthz` to be the only health route.

## T001 QA (RUN-2026-11-30-T001-QA-REV2)

- T001 (RUN-2026-11-30-T001-QA-REV2): `SystemClock.today()` must return the server's local calendar date, not the UTC date. ADR-006 and intake ("dates are calendar dates in the server's local timezone") are binding and override the T001 plan's "`today()` is `now().date()` in UTC". `now()` stays timezone-aware UTC (ADR-004 "timestamps as UTC"). This is fixed in the T001 follow-up, and must land before or with T004, which first uses `clock.today()` for the default plan start.
- T001 (RUN-2026-11-30-T001-QA-REV2): The unconditional nav and the `POST /logout` form in `base.html` are not a T001 defect. The design standard says every page extends `base.html` with Plan, Settings and Log out. ADR-008 sets CSRF protection as `SameSite=Strict` plus an `Origin` check, with no per-form tokens, and T002 owns that check and the `/logout` route. If T002 hides the nav on `setup` and `login`, it does so in its own templates or with a block override in `base.html`.
- T001 (RUN-2026-11-30-T001-QA-REV2): No coordination between concurrent migration runs is needed. ADR-001 runs a single uvicorn worker and ADR-004 says one process.
