# Epics — Mealie Manager

Date: 2026-11-30

<!-- One "## E<n> — Title" heading per epic; task files name their epic by this ID. -->

## Overview <!-- required -->

The roadmap is in `factory/backlog/milestones.md`. This file holds the epics of milestone M1
(the library planner) and M2 (web suggestions, planned when M1 finished).

Delivery order: E1 lays the app, database, fakes and the admin password so everything after it
is behind a login. E2 connects Mealie and builds the plan form and recipe library. E3 is the
planning engine, the riskiest part, so it comes early: shared ingredients, then the variety
rule, then leftovers. E4 adds editing, saving to Mealie, packaging and the browser flows.

Task order M1: T001, T002, T003, T004, T005, T006, T007, then T008 and T009, then T010.

Task order M2: T022 and T023 (follow-ups that touch code M2 builds on; T022 needs a human CI
edit first and may be deferred), T011, T012, T013 (providers), T014, T015, T016 (suggestion
parts, any order), T017, T018, T019 (pipeline, then review, then auto-import), then T024, T025,
T020 and T021.

Task order M3 (increment 2): T026, T027, then T028 and T029, then T030, then T031.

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
| AT-009 | M2 | F02: provider key test, model override, active provider, AI-disabled notice | `test_f02_llm_providers.py` | T017 (T013 builds the provider settings) |
| AT-010 | M2 | F06: suggestions queued, bad and denied URLs dropped, empty slots offered | `test_f06_web_suggestions.py` | T017 |
| AT-011 | M2 | F07: queue writes nothing, approve imports, deny remembered | `test_f07_import_approval.py` | T018 |
| AT-012 | M2 | F08: deny before fetch, allow imports at once, lists exclusive | `test_f08_site_lists.py` | T019 |
| AT-013 | M2 | F09 web: only fetched URLs imported, LLM text discarded | `test_f09_never_invent_web.py` | T018 |
| AT-014 | M3 | Restyle F1: tokens with dark values, self-hosted fonts, nav `aria-current`, focus outline | `test_f13_designed_look.py` | T026 |
| AT-015 | M3 | Restyle F2: summary bar counts (5 / 3 / 0, leftovers 1), Review link | `test_f14_plan_summary.py` | T027 |
| AT-016 | M3 | Restyle F3: shared chips with `×N`, no staples, none when nothing is shared | `test_f15_shared_chips.py` | T027 |
| AT-017 | M3 | Restyle F4: `serves S · cooking for P` on every recipe slot | `test_f16_servings_line.py` | T027 |
| AT-018 | M3 | Restyle F5: `suggestion-saving` plus, minus and no-change text | `test_f17_suggestion_saving.py` | T030 |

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
M2 follow-ups: T022 Real-Mealie contract run and packaging fixes; T024 Save retry and re-save
safety.

M2 follow-ups added to earlier epics: E2 gets T023 Mealie settings and library hardening; E3
gets T025 Planner cut-off surfacing.

## E5 — LLM providers

Goal: link, test and choose among Anthropic, OpenAI and Gemini behind one `RecipeUrlFinder`
contract, with keys stored encrypted and one seam so tests can swap in the fake finder.

Tasks: T011 LLM adapter layer and Anthropic; T012 OpenAI and Gemini adapters; T013 Provider
settings.

## E6 — Web suggestions

Goal: turn the active provider's recipe URLs into validated, reviewable suggestions: URL and site
rules, Mealie scrape and import, storage and placement, the discovery pipeline in plan generation,
approve and deny, and allow-listed auto-import. Nothing is written to Mealie before approval except
imports from allow-listed sites, and no LLM text other than URLs is kept.

Tasks: T014 URL normalisation and site lists; T015 Mealie scrape preview and import; T016
Suggestion storage and placement; T017 Web discovery in plan generation; T018 Approve and deny
suggestions; T019 Allow-listed auto-import.

## E8 — Designed look

Goal: restyle every screen to the design in `factory/design/` and add the plan summary, shared
chips, servings line and suggestion savings (ADR-009, ADR-010), with no change in behaviour.

Tasks: T026 Design tokens, fonts and page frame; T027 Plan insights, summary bar, chips and
servings line; T028 Plan page restyle; T029 New-plan form and settings restyle; T030 Suggestion
cards and saving; T031 Restyle browser checks.

## E7 — Web suggestions verification

Goal: prove the real providers and the critical browser flow that unit and acceptance tests cannot.

Tasks: T020 Live provider smoke tests; T021 Approve and deny browser flow.
