# Epics — Mealie Manager

Date: 2026-11-30

<!-- One "## E<n> — Title" heading per epic; task files name their epic by this ID. -->

## Overview <!-- required -->

The roadmap is in `factory/backlog/milestones.md`. This file holds the epics of milestone M1
(the library planner); M2 is planned when M1 finishes.

Delivery order: E1 lays the app, database, fakes and the admin password so everything after it
is behind a login. E2 connects Mealie and builds the plan form and recipe library. E3 is the
planning engine, the riskiest part, so it comes early: shared ingredients, then the variety
rule, then leftovers. E4 adds editing, saving to Mealie, packaging and the browser flows.

Task order: T001, T002, T003, T004, T005, T006, T007, then T008 and T009, then T010.

Acceptance tests are written as pending files under `tests/acceptance/`, one file per PRD feature.
`tests/acceptance/helpers.py` documents the fixtures and test-visible contracts that T001 and the
feature tasks must provide.

## Acceptance Tests <!-- required -->

| AT | Milestone | What it checks | File | Turned on by |
|---|---|---|---|---|
| AT-001 | M1 | F01: connection test shows version and recipe count; bad key and unreachable URL reported and not saved | `test_f01_mealie_connection.py` | T003 |
| AT-002 | M1 | F03: slots for days and meals, "Choose at least one meal", default start, disabled next-day-lunch | `test_f03_plan_configuration.py` | T004 |
| AT-003 | M1 | F04: plans minimise distinct ingredients, staples ignored, seeded ties | `test_f04_shared_ingredients.py` | T005 |
| AT-004 | M1 | F05: leftover placement, dropped surplus, none, servings note | `test_f05_leftovers.py` | T007 |
| AT-005 | M1 | F09: planned and saved recipes all exist in Mealie | `test_f09_never_invent.py` | T009 |
| AT-006 | M1 | F10: entries, shopping list, leftover notes, partial failure report | `test_f10_save_plan.py` | T009 |
| AT-007 | M1 | F11: first-run setup, login errors, guarded routes, logout | `test_f11_admin_password.py` | T002 |
| AT-008 | M1 | F12: no-repeat window, in-plan spacing, empty slots, 0..365 bounds | `test_f12_variety.py` | T006 |
| AT-009 | M2 | F02: provider key test, model override, active provider, AI-disabled notice | `test_f02_llm_providers.py` | planned with M2 |
| AT-010 | M2 | F06: suggestions queued, bad and denied URLs dropped, empty slots offered | `test_f06_web_suggestions.py` | planned with M2 |
| AT-011 | M2 | F07: queue writes nothing, approve imports, deny remembered | `test_f07_import_approval.py` | planned with M2 |
| AT-012 | M2 | F08: deny before fetch, allow imports at once, lists exclusive | `test_f08_site_lists.py` | planned with M2 |
| AT-013 | M2 | F09 web: only fetched URLs imported, LLM text discarded | `test_f09_never_invent_web.py` | planned with M2 |

## E1 — Foundation and access

Goal: a runnable app with config, database, migrations, clock, the test fakes and fixtures, and
the single admin password guarding every route.

Tasks: T001 Foundation and test harness; T002 Admin password and session.

## E2 — Mealie connection and plan input

Goal: store the encrypted Mealie connection, test it, read the recipe library, and accept a
validated plan request that creates the plan's slots.

Tasks: T003 Mealie connection settings; T004 Recipe library and plan form.

## E3 — Planning engine

Goal: fill the slots from the library, minimising distinct ingredients, honouring the hard
no-repeat window, and placing leftovers.

Tasks: T005 Planner with shared ingredients; T006 Variety rule and planning settings;
T007 Leftovers.

## E4 — Review, save and ship

Goal: edit a generated plan, save it to Mealie with a shopping list, and package the app with
its critical browser flows.

Tasks: T008 Plan editing; T009 Save plan to Mealie; T010 Packaging and browser flows.
