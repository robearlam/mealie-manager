# T091 notes

## Escalation: AT-083 cannot pass as written (parked at Build)

Faults are in `tests/acceptance/test_f82_reuse_mealie_meals.py` (written in this increment's
plan, 8b32067, so the D-044 contract-amend route does not apply; Build may only remove skips).

1. `THE_29TH = date(2026, 12, 29)` is outside the 1-day plan from 2026-12-28, so ADR-032 and
   PRD N4 do not count the meal (8 cases). The PRD example is a 5-lunch plan. No implementation
   change can satisfy this without breaking the PRD. Orchestrator checked test and PRD.
2. Line 188 asserts no `plan-list` when there are no plans, but the template always renders it
   and `tests/integration/test_run_routes.py:366` asserts so (1 case).

Fix needed from the owner of the test (tried by Build for fault 1: 14 of 15 cases then passed):
- `THE_29TH = date(2026, 12, 28)` (rename it);
- assert there is no `plan-list-item-<id>` instead of no `plan-list`.

## Recovery (run BUILD-REV2): parked again, no Build dispatch

The testing standard (Pending acceptance tests) says not to edit a test silently but to record it
and ask, and AGENTS.md lets the delivering task remove the skip marker only. The recovery brief does
not approve a test edit, so none was made. The template alternative for fault 2 would not unblock
the task without fault 1.

**For the human:** approve or make these edits in the F82 acceptance file, then resume. Then Build
only removes the ten skip markers and sets AT-083 to enabled.

- line 21: `THE_29TH = date(2026, 12, 29)` -> `date(2026, 12, 28)` (rename at its five uses too);
- line 188: `assert not page(logged_in_client.get("/plans")).matching(re.compile(r"^plan-list-item-"))`
  and add `import re`.

## State
- Behaviour implemented and committed in 34cf33a; `factory/validate all` passed with AT-083
  skipped (per build.md; not re-run by the orchestrator). Not yet reviewed by QA.

## Run BUILD-REV3 and QA
- Rob's approved test amendment is a293e0a; Build (ce5c420) enabled AT-083. The escalation above is resolved.
- Correctness pass: 0 findings. QA-REV3: Pass With Minor Issues (two Low, non-blocking).

## Follow-ups
- `tests/acceptance/test_f81_describe_plan.py:97` has the same `plan-list` assertion (T092). QA: it
  will fail once enabled, so it needs a human-approved amendment before T092 or T092 will park.
- Low: docstrings of `_shared` (`services/planning.py:404`) and `shared_ingredients`
  (`domain/suggestions.py:61`) still describe planned meals only.
- Low: the swap route test covers a slot before the counted date, not after.
