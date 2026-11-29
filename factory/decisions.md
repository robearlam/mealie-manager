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
