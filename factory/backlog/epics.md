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

Task order M4 (increment 3): T032 (provider and model foundation, schema), T033 (classification),
then T034 (settings cards) and T035 (meal fit), then T036 (reuse planner), then T037 (Regenerate)
and T038 (suggestion swaps), then T039 (smoke and browser checks). E9 to E12 are the M4 epics.

Task order M5 (increment 4): T040 (model list, recommendation and Check key, removes the fixed
list), then T041 (Change model on the card) and T042 (model errors), T043 (tag re-read, independent
of the others) at any point after T040, then T044 (browser flow and smoke tests). E13 to E15 are the
M5 epics.

Task order M6 (increment 5): T045 (scrape lines), T046 (classification, revision `0009`), T047
(suggestion target), then T048 and T049 (small, independent), then T050 (Make plan overlay), T051
(Regenerate overlay and plan list) and T052 (browser and smoke tests). E16 to E18 are the M6 epics;
see `factory/increments/5/plan.md`.

Task order M7 (increment 6): T053 (preview servings and ingredient names), T054 (planner bound) and
T055 (start date and keys), independent; then T056 (auto-import slots and Find more), T057
(resumable imports, revision `0010`), T058 (list retry, revision `0011`) and T059 (card
highlighting). E19 to E21 are the M7 epics; see `factory/increments/6/plan.md`.

Task order M9 (increment 8): T063 (dish names and the drop rule, revision `0012`), then T064 (the
search request). E24 is the M9 epic; see `factory/increments/8/plan.md`.

Task order M10 (increment 9): T065 only. E25 is the M10 epic; see `factory/increments/9/plan.md`.

Task order M11 (increment 10): T066 only. E26 is the M11 epic; see `factory/increments/10/plan.md`.

Task order M12 (increment 11): T067 (Docker host script), then T068 (image workflow), independent.
E27 is the M12 epic; see `factory/increments/11/plan.md`.

Task order M13 (increment 11): T069 (Proxmox script), then T070 (Docker script input checks, a
follow-up from M12), then T071 (README, after both). E28 is the M13 epic; T070 belongs to E27.

Task order M14 (increment 12): T072 (version from git tags, shown in the app), then T073 (the version
helper), independent. E29 is the M14 epic; see `factory/increments/12/plan.md`.

Task order M17 (increment 14): T083, T084, then T085. E34 is the M17 epic; see
`factory/increments/14/plan.md`.

Task order M18 (increment 14): T086 and T087 (follow-ups from M17, E34), then T088, T089 (web
search), T090, T091 (meals already in Mealie), then T092 (describe the plan). Priorities 10 to 70 are
in run order. E35 to E37 are the M18 epics.

Task order M15 (increment 12): T074 (harden the helper, a follow-up from M14, E29), T075 (Release
workflow), T076 (Docker build version), T077 (Proxmox version), then T078 (README). Priorities 10 to
50 are in run order, lowest first. E30 is the M15 epic.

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
| AT-019 | M4 | C1: Test keeps typed values, key never echoed (status-line-only HTMX response) | `test_f18_input_retention.py` | T034 |
| AT-020 | M4 | C2: Mealie card, confirmed Remove, Cancel, plan pages as not configured | `test_f19_mealie_card.py` | T034 |
| AT-021 | M4 | C3: one provider, picker with no model field, card, confirmed Remove, Gemini used (supersedes two AT-009 examples) | `test_f20_single_provider.py` | T034 |
| AT-022 | M4 | N1: first preferred available model stored and used, none available is an error, no model field | `test_f21_model_choice.py` | T033 |
| AT-023 | M4 | C4: tags beat AI beat fits-all, not-a-meal never planned or offered, empty slot message | `test_f22_meal_fit.py` | T035 |
| AT-024 | M4 | C5: reuse objective, perishable weight, canonical names, staples, X + Y over P + Q | `test_f23_reuse_planning.py` | T036 |
| AT-025 | M4 | C5b: swap by reuse (`−3`), extra option stays, canonical chips and summary | `test_f24_reuse_suggestions.py` | T038 |
| AT-026 | M4 | C6: Regenerate gives the other recipes, falls back to old ones only when needed | `test_f25_regenerate.py` | T037 |
| AT-027 | M4 | C7: web search uses the chosen model, 404 gives a clear message, plan still shows | `test_f26_model_errors.py` | T032 |
| AT-028 | M4 | N2, C8: batched and cached classification, edited recipe reclassified alone, failure notice, labels only | `test_f27_classification.py` | T038 (T033 builds the service) |
| AT-029 | M5 | C1: Check key lists the key's models newest first, recommended selected, Save disabled until a check, bad key and no chat models, no model saved means AI off (supersedes the "Valid" test of AT-019 and all of AT-022) | `test_f28_model_picker.py` | T040 |
| AT-030 | M5 | N1: newest haiku, newest mini not nano, flash-lite then flash, no match selects the first | `test_f29_recommended_model.py` | T040 |
| AT-031 | M5 | C2: card shows the model, Change model, Save, Cancel, rejected stored key, Choose model | `test_f30_change_model.py` | T041 |
| AT-032 | M5 | C3: 404 and 400 say to choose another model, plan still shows (supersedes the 404 test of AT-027) | `test_f31_model_errors.py` | T042 |
| AT-033 | M5 | N2: one-time tag re-read on the first plan, none on the second, retried after a failure | `test_f32_tags_reread.py` | T043 |
| AT-034 | M6 | C1: plain-string ingredient lines make a suggestion, blank lines only is dropped | `test_f33_scrape_lines.py` | T045 |
| AT-035 | M6 | C2: shortfall asked again, three searches at most with "Found n of target", zero, empty slots | `test_f34_suggestion_target.py` | T047 |
| AT-036 | M6 | C3: cut-off batches split, ingredient failure message, log without the key | `test_f35_ingredient_batches.py` | T046 |
| AT-037 | M6 | C4: no "Approximate plan" text | `test_f36_no_approximate_notice.py` | T048 |
| AT-038 | M6 | C5: Check key then Save below status and model; Save then Cancel | `test_f37_button_row.py` | T049 |
| AT-039 | M6 | N1: Make plan overlay steps, skips, warning, Mealie failure, no-JavaScript path | `test_f38_progress_overlay.py` | T050 |
| AT-040 | M6 | N1: Regenerate overlay, plan list, closed page keeps the message | `test_f39_regenerate_and_plan_list.py` | T051 |
| AT-041 | M7 | C1: servings from `recipeYield` in a real-shaped preview | `test_f40_preview_servings.py` | T053 |
| AT-042 | M7 | C2: merged canonical names still give the best reuse | `test_f41_best_reuse.py` | T054 |
| AT-043 | M7 | C3: the second auto-import fills the slot still empty | `test_f42_auto_import_slots.py` | T056 |
| AT-044 | M7 | C4: Find more after a failed search, none without a provider | `test_f43_find_more.py` | T056 |
| AT-045 | M7 | C5: clean ingredient names (supersedes AT-034) | `test_f44_clean_ingredient_names.py` | T053 |
| AT-046 | M7 | C6: default start date by local date | `test_f45_local_start_date.py` | T055 |
| AT-047 | M7 | C7: non-ASCII keys refused with a message, nothing sent | `test_f46_non_ascii_keys.py` | T055 |
| AT-048 | M7 | C8: failed read-back kept, Approve finishes without a second import | `test_f47_import_readback.py` | T057 |
| AT-049 | M7 | C9: a recipe that missed the list is added on the next save | `test_f48_shopping_list_retry.py` | T058 |
| AT-050 | M7 | C10: card highlighting by canonical name | `test_f49_card_highlighting.py` | T059 |
| AT-052 | M8 | C2: Deny can block the site | `test_f51_deny_block_site.py` | T062 |
| AT-053 | M8 | C3: Approve can always allow the site | `test_f52_approve_allow_site.py` | T062 |
| AT-054 | M8 | C4: imported recipes have parsed ingredients | `test_f53_parse_ingredients.py` | T060 |
| AT-055 | M9 | C1: a library dish from another site is not suggested; URL matching only on failure | `test_f54_same_dish.py` | T063 |
| AT-056 | M9 | C1: the search lists the library's dish names | `test_f55_search_avoids_dishes.py` | T064 |
| AT-057 | M10 | F1: a single-process browser per test when sandboxed, one shared browser otherwise | `test_f56_sandbox_browser.py` | T065 |
| AT-058 | M10 | F2: the stack names the four sandbox hosts | `test_f57_sandbox_hosts.py` | T065 |
| AT-059 | M11 | F1: pytest's `addopts` includes `--ignore-glob=.env*` | `test_f58_env_ignore.py` | T066 |
| AT-060 | M12 | F1: the image workflow's triggers, permissions, image, platforms, tags and labels | `test_f59_image_workflow.py` | T068 |
| AT-061 | M12 | F2: `deploy.sh` usage, dry run, env file made once and never printed, upgrade | `test_f60_docker_deploy.py` | T067 |
| AT-062 | M13 | F3: `create-lxc.sh` create and update dry runs, unit, env file, uv version | `test_f61_proxmox_lxc.py` | T069 |
| AT-063 | M13 | F4: README `## Deploying` and its subsections | `test_f62_readme_deploying.py` | T071 |
| AT-064 | M14 | Versioning F1: footer and `/healthz` show the version, `pyproject.toml` and the Dockerfile take it from git tags | `test_f63_version_in_app.py` | T072 |
| AT-065 | M14 | Versioning F2: `version.py describe` and `next --bump` on throwaway repos, exit codes, hatch-vcs parity | `test_f64_version_helper.py` | T073 |
| AT-066 | M15 | Versioning F3: the manual Release workflow, `image.yml` gone, no tag triggers (supersedes AT-060) | `test_f65_release_workflow.py` | T075 |
| AT-067 | M15 | Versioning C3: `deploy.sh --build` passes `APP_VERSION` (supersedes AT-061's build test) | `test_f66_docker_build_version.py` | T076 |
| AT-068 | M15 | Versioning C4: `create-lxc.sh` says the version and installs with it | `test_f67_proxmox_version.py` | T077 |
| AT-069 | M15 | Versioning F4: README `## Releases` | `test_f68_readme_releases.py` | T078 |
| AT-070 | M16 | Installer C3: default port 6325 | `test_f69_default_port.py` | T079 |
| AT-071 | M16 | Installer F1, F2: ct and install scripts | `test_f70_proxmox_install.py` | T080 |
| AT-072 | M16 | Installer F3: update and fallback | `test_f71_proxmox_update.py` | T081 |
| AT-073 | M16 | Installer testing: `proxmox-install` CI job | `test_f72_proxmox_ci_job.py` | T080 |
| AT-074 | M16 | Installer F4: README | `test_f73_readme_proxmox.py` | T082 |
| AT-075 | M16 | Installer F5: MIT licence | `test_f74_licence.py` | T082 |
| AT-076 | M17 | Preferences C1: checkboxes, stored, shown, kept by Regenerate | `test_f75_plan_preferences.py` | T083 |
| AT-077 | M17 | Preferences C2: points before reuse, swap options by points | `test_f76_preference_planning.py` | T083 |
| AT-078 | M17 | Preferences N1: levels from Mealie's figures | `test_f77_mealie_levels.py` | T084 |
| AT-079 | M17 | Preferences N2: level chips and summary figures | `test_f78_level_chips.py` | T084 |
| AT-080 | M17 | Preferences C3: levels from the AI, lower cost | `test_f79_ai_levels.py` | T085 |
| AT-081 | M18 | Preferences C4: search, preview levels, drop rule, swaps, card chips | `test_f80_web_preferences.py` | T089 |
| AT-082 | M18 | Preferences N3: describe the plan in words | `test_f81_describe_plan.py` | T092 |
| AT-083 | M18 | Preferences N4: meals already in Mealie | `test_f82_reuse_mealie_meals.py` | T091 |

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

## E9 — Provider and classification

Goal: one linked AI provider with a model the app chooses, and the classification layer (recipe meal
fit, ingredient canonical name and perishable flag) that planning, insights and suggestions use
(ADR-011).

Tasks: T032 Single provider and app-chosen model; T033 AI classification.

## E10 — Settings cards

Goal: a saved Mealie connection and AI provider are summary cards with a confirmed Remove, and
Test keeps what the user typed (ADR-013).

Tasks: T034 Settings cards and input retention.

## E11 — Meal-aware reuse planning

Goal: slots are filled only by recipes that suit the meal, the planner maximises reuse weighted to
perishables, Regenerate gives a different plan, and suggestion swaps and plan figures follow the
same reuse and canonical names (ADR-012).

Tasks: T035 Meal fit; T036 Reuse planner; T037 Regenerate; T038 Suggestion swaps and canonical
figures.

## E12 — Fixes verification

Goal: prove the real providers and the settings browser flow that unit and acceptance tests cannot.

Tasks: T039 Smoke tests and settings browser flow.

## E13 — Model picker

Goal: Check key lists the key's own chat models, the app recommends one by family, the user saves
and later changes the model on the provider card, and a model that can't do the job gets a message
that says to choose another (ADR-014). The fixed preference list is gone.

Tasks: T040 Model list, recommendation and Check key; T041 Change model on the provider card;
T042 Model error messages.

## E14 — Tags re-read

Goal: Mealie tags and categories that were on recipes before the meal-fit upgrade take effect on
the first plan after this release, once (ADR-014).

Tasks: T043 One-time tag re-read.

## E15 — Model picker verification

Goal: prove the picker in a real browser and the recommended models against the real providers.

Tasks: T044 Model picker browser flow and smoke tests.

## E16 — Real-library fixes

Goal: web suggestions and ingredient classification work against a real Mealie and a real library,
and the notices tell the truth (ADR-016, ADR-017).

Tasks: T045 Plain-string ingredient lines; T046 Classification batches, failure message and
logging; T047 Web suggestion target; T048 Remove the approximate notice; T049 Check key and Save
row.

## E17 — Progress overlay

Goal: Make plan and Regenerate run in the background behind a progress overlay, and finished plans
are listed (ADR-015).

Tasks: T050 Make plan progress overlay; T051 Regenerate overlay and plan list.

## E18 — Run verification

Goal: prove the overlay and button row in a real browser and a web suggestion against real services.

Tasks: T052 Browser flows and live smoke test.

## E19 — Reading and planning fixes

Goal: previews, ingredient lines, the planner's bound, the start date and key input behave as the
PRD and ADR-019 say against real data.

Tasks: T053 Preview servings and ingredient names; T054 Best reuse in a complete search; T055 Local
start date and key characters.

## E20 — Suggestion review fixes

Goal: auto-imports fill what is left, searching can be retried, a completed import can be finished,
and cards highlight shared ingredients (ADR-018, ADR-019).

Tasks: T056 Auto-import slots and Find more; T057 Resumable imports; T059 Card highlighting by
canonical name.

## E21 — Save fixes

Goal: recipes that missed the shopping list are retried and never added twice (ADR-018).

Tasks: T058 Shopping-list retry.

## E22 — Parsed imports

Goal: every recipe the app imports has its ingredients parsed in Mealie, and a parse failure never
blocks the import (ADR-021).

Tasks: T060 Parse imported ingredients.

## E23 — Web recipe feedback

Goal: dishes the library already has are not suggested, and a site can be blocked or allowed from
the suggestion card (ADR-020, ADR-022).

Tasks: T062 Block or allow a site from the card. (T061 Drop same-dish web recipes was dropped by
hand on 2026-12-04; C1 moves to its own follow-up PRD.)

## E24 — Same dish

Goal: web suggestions skip dishes the library already has (ADR-020, ADR-023).

Tasks: T063 Drop web recipes for dishes the library already has; T064 Ask the web search for dishes
the library lacks.

## E25 — Sandbox readiness

Goal: the browser tests launch a browser the factory's sandbox can run, and behave as before
everywhere else (ADR-024).

Tasks: T065 Launch a sandbox-safe browser in the browser tests.

## E26 — Tests skip .env files

Goal: pytest collects without looking at `.env` files, so the suite can start inside the factory's
sandbox, and collects the same tests everywhere else (ADR-025).

Tasks: T066 Make pytest skip .env files.

## E27 — Published image and Docker host deploy

Goal: the image is published to GHCR by CI, and one script creates or upgrades a container on any
Docker host (ADR-026).

Tasks: T067 Deploy to a Docker host with one script; T068 Publish the image to GHCR from CI. M13
follow-up: T070 Refuse bad Docker deploy inputs before the old container is removed.

## E28 — Proxmox LXC install and deployment docs

Goal: one script on a Proxmox VE host creates an LXC with Mealie Manager running as a service and
upgrades it later, and the README says how to deploy all three ways (ADR-026).

Tasks: T069 Install and upgrade on Proxmox VE with one script; T071 Say how to deploy in the README.

## E29 — Version source

Goal: the version comes from git tags, the app shows it in the footer and `/healthz`, the Docker
build accepts it, and one helper script works out versions (ADR-027).

Tasks: T072 Show the version from git tags in the app; T073 Work out versions with one helper script.
M15 follow-up: T074 Harden the version helper.

## E30 — Release

Goal: a human publishes a version by hand from GitHub Actions; the Docker and Proxmox scripts pass
the version; the README says how to release (ADR-027).

Tasks: T075 Publish a version with a manual Release workflow; T076 Docker builds pass the version
(includes the compose follow-up from T072); T077 Proxmox install says and passes the version; T078
Say how to release in the README.

## E31 — Default port

Goal: Mealie Manager listens on and is published on port 6325 everywhere Docker is used (ADR-028).

Tasks: T079 Make 6325 the default port.

## E32 — Community-style Proxmox installer

Goal: one command on a Proxmox VE host creates a container with the latest release running in it, and
the same script updates it, falling back if the update fails (ADR-028).

Tasks: T080 Install on Proxmox with one command; T081 Update the container, falling back if it fails.

## E33 — Installer docs and licence

Goal: the README says how to use the installer and the repository carries an MIT licence.

Tasks: T082 Document the installer and add the MIT licence.

## E34 — Plan preferences from the library

Goal: the user ticks Lower calorie, Higher protein or Lower cost, the planner follows them before
reuse, and the plan shows how well it matched (ADR-029).

Tasks: T083 Plan by Lower calorie and Higher protein using Mealie's figures; T084 Show level chips
and preference figures; T085 Give recipes levels from the AI, including cost. M18 follow-ups: T086
Steady the browser plan waits and tighten the level tests; T087 Reach the most preference points on
plans with leftovers.

## E35 — Web search follows the preferences

Goal: the web search is told the preferences and meals, previews get levels and bad matches are
dropped, and suggestions show, place and keep those levels (ADR-030).

Tasks: T088 Tell the web search the preferences and meals, and drop bad matches; T089 Show levels on
suggestion cards, place by points and keep them on import.

## E36 — Meals already in Mealie

Goal: meals already in Mealie on the plan's dates count towards reuse and no-repeat, and are never
bought, saved or changed (ADR-032).

Tasks: T090 Plan around meals already in Mealie; T091 Show counted meals in chips, swaps and the web
search.

## E37 — Describe the plan in words

Goal: the user describes a plan in words and the AI fills in the form; the words are never stored or
logged (ADR-031).

Tasks: T092 Fill in the plan form from a description.

## E7 — Web suggestions verification

Goal: prove the real providers and the critical browser flow that unit and acceptance tests cannot.

Tasks: T020 Live provider smoke tests; T021 Approve and deny browser flow.
