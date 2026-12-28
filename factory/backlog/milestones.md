# Milestones

## M1 — Library planner

Goal: connect to Mealie, generate a varied plan with shared ingredients and leftovers from the
existing library, edit it, and save it to Mealie as meal-plan entries plus a shopping list,
behind an admin password. Usable on its own, with no AI.

PRD features: 1 (Mealie connection), 3 (plan configuration), 4 (shared ingredients),
5 (leftovers), 9 (never invent recipes, library part), 10 (save), 11 (admin password),
12 (variety).

Exit criteria: AT-001 to AT-008 enabled and passing, plus the 500-recipe performance test and
the browser flows (setup and login, generate and save).

Size: L (10 tasks).

## M2 — Web suggestions

Goal: link an LLM provider, get web recipe suggestions validated by Mealie, review and import
them, and manage the site allow and deny lists.

PRD features: 2 (LLM providers), 6 (web suggestions), 7 (import approval), 8 (site lists),
9 (never invent recipes, web part).

Exit criteria: AT-009 to AT-013 enabled and passing, plus the approve/deny browser flow, the
contract suite passing against the pinned real Mealie in CI (carried from M1, T022), and the
live provider smoke tests written (a human runs them with real keys before release, T020).

Size: L (15 tasks: 11 for the feature and its verification, 4 follow-ups from M1).
Planned at the end of M1; tasks T011 to T025.

## M3 — Designed look (increment 2)

Goal: every existing screen matches the agreed design in `factory/design/` (tokens, self-hosted
fonts, designed nav, plan grid, new-plan form, settings, suggestion cards, phone layout, dark
mode, focus outlines), plus the small read-only displays the mockups add: plan summary bar,
shared-ingredient chips, a servings line on every recipe slot and ingredients saved on suggestion
cards. Behaviour, routes, forms and data do not change. Usable on its own: the app is the same
app, restyled. Follows the change PRD's single milestone unchanged.

PRD features (change PRD 002): 1 (designed look and page frame), 2 (plan summary bar),
3 (shared-ingredient chips), 4 (servings line), 5 (ingredients saved on a suggestion card).

Exit criteria: AT-014 to AT-018 enabled and passing, AT-001 to AT-013 still passing unchanged,
the restyle browser checks (focus outline, phone width, dark mode, no external requests), and
each screen compared with its mockup at desktop and phone width.

Size: M (6 tasks, T026 to T031).

## M4 — Fixes from first real use (increment 3)

Goal: the app works against the owner's real Mealie library. Settings keep what was typed on Test,
and a saved Mealie connection or AI provider is a summary card with a confirmed Remove. One AI
provider at a time, picked from a list, with a light model the app chooses. The linked provider
classifies recipes by meal and ingredients by perishability, so plans are made of real meals that
reuse ingredients (perishables weighted), Regenerate gives a different plan, and Anthropic web
search works with clear model errors. Planning with no AI provider still works as before. Follows
the change PRD's single milestone unchanged (no change to its Delivery Milestones).

PRD features (change PRD 003): C1 (input retention), C2 (Mealie card), C3 (one provider), C4
(meal fit), C5 (reuse planner), C5b (suggestion swaps and canonical figures), C6 (Regenerate),
C7 (model errors), C8 (stored classifications), N1 (model choice), N2 (classification).

Exit criteria: AT-019 to AT-028 enabled and passing, the unchanged examples of AT-001 to AT-018
still passing (AT-009 minus its two removed examples), the migration upgrade test, the 500-recipe
planner performance test, the settings browser flow, and the live smoke tests written (a human
runs them with real keys before release).

Size: L (8 tasks, T032 to T039).

## M5 — Choose the model from the key's own list (increment 4)

Goal: linking an AI provider no longer depends on model names fixed at build time. Check key asks
the provider which chat models the key can use and shows them in a Model dropdown, newest first,
with a recommended light model (picked by family, not by name) selected. The user saves a model
and can change it later from the provider card without removing the provider. A model that was
removed or can't do web search gets a message that says to choose another, and the plan still
shows. Tags that were on recipes before the meal-fit upgrade take effect on the first plan after
this release, without editing each recipe. Follows the change PRD's single milestone unchanged (no
change to its Delivery Milestones).

PRD features (change PRD 004): C1 (Check key and the model dropdown), C2 (provider card: show and
change the model), C3 (model error messages), N1 (recommended model), N2 (one-time tag re-read).

Exit criteria: AT-029 to AT-033 enabled and passing, the unchanged examples of AT-001 to AT-028
still passing (AT-019, AT-022 and AT-027 minus their superseded tests), the migration test for
`0008_tags_reread_flag`, the model-picker browser flow, and the live smoke tests updated (a human
runs them with real keys before release).

Size: M (5 tasks, T040 to T044).

## M6 — Make plan works end to end and shows its progress (increment 5)

Goal: on a real library, web suggestions appear and the app works towards the chosen number,
ingredient classification finishes (or says what failed), the useless "Approximate plan" notice is
gone, Make plan and Regenerate show their progress, and Check key and Save sit together. Follows
the change PRD's single milestone unchanged (no change to its Delivery Milestones).

PRD features (change PRD 005): C1 (plain-string ingredient lines), C2 (suggestion target), C3
(classification batches, failure message, logging), C4 (no approximate notice), C5 (button row),
N1 (progress overlay and plan list).

Exit criteria: AT-034 to AT-040 enabled and passing, AT-001 to AT-033 still passing as before, the
migration test for revision `0009`, the browser flows (Make plan through the overlay, button row),
the contract tests in CI as they are, and the live smoke test that a Make plan run adds a web
suggestion (written; a human runs it with real keys).

Size: L (8 tasks, T045 to T052).

## M7 — Code review fixes (increment 6)

Goal: the ten defects found by the 2026-12-03 code review are fixed against what real Mealie and
real data do: web cards show servings and clean ingredient names, the planner finds the most reuse,
auto-imports fill the slots that are left, Find more is always there with AI on, the start date is
local, odd keys get a message, a completed import or a missed shopping-list recipe can be finished,
and cards highlight shared ingredients. No new features. Follows the change PRD's single milestone
unchanged (no change to its Delivery Milestones).

PRD features (change PRD 006): C1 (preview servings), C2 (best reuse), C3 (auto-import slots), C4
(Find more), C5 (ingredient names), C6 (local start date), C7 (key characters), C8 (resumable
import), C9 (shopping-list retry), C10 (card highlighting).

Exit criteria: AT-041 to AT-050 enabled and passing, AT-001 to AT-040 still passing as before
(AT-034 superseded by AT-045), the 3,000-library brute-force unit test, the recorded-reply servings
unit test, the migration tests for revisions `0010` and `0011`, and the 500-recipe planner
performance test.

Size: M (7 tasks, T053 to T059).

## M8 — Web recipe feedback (increment 7)

Goal: web suggestions no longer offer dishes the library already has, Deny can block a site and
Approve can always allow it from the card, and every recipe the app imports has its ingredients
parsed in Mealie. Follows the change PRD's single milestone unchanged (no change to its Delivery
Milestones).

PRD features (change PRD 007): C1 (same dish), C2 (block the site on Deny), C3 (allow the site on
Approve), C4 (parsed ingredients).

Exit criteria: AT-052 to AT-054 enabled and passing, AT-001 to AT-050 still passing as before, the
migration test for revision `0012`, and the parser and recipe-update contract tests passing against
Mealie v2.8.0 in CI.

Size: M (3 tasks, T060 to T062). T061 (C1, same dish) and its AT-051 were dropped by hand on
2026-12-04 after T061 parked on a conflict with AT-044's finder stand-in; C1 moves to its own
follow-up PRD, delivered after the factory upgrade.

## M9 — Skip dishes the library already has (increment 8)

Goal: web suggestions no longer offer a dish the library already holds, whatever the site or title,
and the search asks for other dishes. Follows the change PRD's single milestone unchanged (no change
to its Delivery Milestones).

PRD features (change PRD 008): C1 (same dish).

Exit criteria: AT-055 and AT-056 enabled and passing, AT-001 to AT-054 still passing as before, and
the migration test for revision `0012`.

Size: S (2 tasks, T063 and T064).

## M10 — Ready for the factory's sandbox (increment 9)

Goal: the project installs and tests inside the factory's OS sandbox. The browser tests launch a
browser the sandbox can run, and the stack names the hosts it downloads from. The app does not
change. Follows the change PRD's single milestone unchanged (no change to its Delivery Milestones).

PRD features (change PRD 009): 1 (sandbox-safe browser), 2 (sandbox hosts).

Exit criteria: AT-057 and AT-058 enabled and passing, AT-001 to AT-056 still passing as before, and
`uv run --locked pytest tests/browser` passing without `FACTORY_SANDBOX`. The run with it set is
proven by the first sandboxed factory run (ADR-024).

Size: S (1 task, T065).

## M11 — Tests skip .env files (increment 10)

Goal: the test suite can start inside the factory's OS sandbox, because pytest no longer looks at
`.env` files. The app does not change. Follows the change PRD's single milestone unchanged (no change
to its Delivery Milestones).

PRD features (change PRD 010): 1 (pytest skips .env files).

Exit criteria: AT-059 enabled and passing, AT-001 to AT-058 still passing as before, and
`uv run --locked pytest` passing with the same number of tests collected with and without the option.
The run inside the sandbox is proven by the factory's next sandboxed run (ADR-025).

Size: S (1 task, T066).

## M12 — Published image and Docker host deploy (increment 11)

Goal: a ready-made image is published to GHCR, and one script creates or upgrades a Mealie Manager
container on any Docker host. The app does not change. Follows the change PRD's first delivery
milestone unchanged.

PRD features (change PRD 011): 1 (CI publishes the image), 2 (Docker host script).

Exit criteria: AT-060 and AT-061 enabled and passing, and AT-001 to AT-059 still passing as before.
The publish to GHCR and a run on a real Docker host are checked by hand.

Size: M (2 tasks, T067 and T068).

## M13 — Proxmox LXC install (increment 11)

Goal: one script on a Proxmox VE host creates an LXC with Mealie Manager running as a service and
upgrades it later, and the README says how to deploy all three ways. Follows the change PRD's second
delivery milestone unchanged.

PRD features (change PRD 011): 3 (Proxmox script), 4 (README deployment sections).

Exit criteria: AT-062 and AT-063 enabled and passing, and AT-001 to AT-061 still passing as before.
A run on a real Proxmox host is checked by hand.

Size: M (3 tasks, T069 to T071: the Proxmox script, one follow-up from M12 on the Docker script, then
the README). Planned at the end of M12.

## M14 — Version source (increment 12)

Goal: the app knows and shows which version it is. The version comes from `vX.Y.Z` git tags through
`hatch-vcs` (nothing commits a bump), the footer on every page and `/healthz` show it, the Docker
build takes it as `APP_VERSION`, and `deploy/release/version.py` is the one place versions are worked
out. Follows the change PRD's first delivery milestone unchanged.

PRD features (change PRD 012): 1 (version from git tags, shown in the app), 2 (the version helper),
and change 1 (`/healthz` reports the version).

Exit criteria: AT-064 and AT-065 enabled and passing, AT-001 to AT-063 still passing as before
(AT-060 and AT-061 are superseded in M15, not yet), and `uv sync --locked` and `factory/validate all`
passing in a checkout with no tags.

Size: M (2 tasks, T072 and T073).

## M15 — Release (increment 12)

Goal: a human publishes a version by hand from GitHub Actions. The manual Release workflow replaces
publish-on-every-merge, the Docker and Proxmox scripts pass the version, and the README says how to
release. Follows the change PRD's second delivery milestone unchanged.

PRD features (change PRD 012): 3 (the Release workflow), 4 (README Releases), and changes 2 to 4
(publishing moves to a manual release, `deploy.sh --build` and `create-lxc.sh` carry the version).

Exit criteria: AT-066 to AT-069 enabled and passing, AT-060 and AT-061 superseded by AT-066 and
AT-067, and the other tests of AT-001 to AT-063 still passing. The first real run (`bump: minor`,
which makes `v0.1.0`) is a human step after this ships.

Size: M (5 tasks, T074 to T078: a helper-hardening follow-up from M14, the Release workflow, the Docker
and Proxmox scripts, then the README). Planned at the end of M14.

## M16 — One-command Proxmox installer (increment 13)

Goal: pasting one command into the Proxmox shell creates a container with Mealie Manager running in
it and prints its URL; running the script in the container updates it, falling back if the update
fails. The default port is 6325 everywhere, the README says how, and the repository has an MIT
licence. The app's behaviour does not change. The change PRD has no Delivery Milestones section.

PRD features (change PRD 013): 1 (one-command install), 2 (installed in the container), 3
(updating), 4 (README Proxmox section), 5 (MIT licence), and changes 1 to 3 (old script removed,
README, port 6325).

Exit criteria: AT-070 to AT-075 enabled and passing, the unchanged tests of AT-001 to AT-069 still
passing (AT-062, AT-063, AT-067, AT-068 and AT-069 superseded), and the `proxmox-install` CI job
passing. A real install on Proxmox is the maintainer's step and is not waited for.

Size: M (4 tasks, T079 to T082).

## M17 — Preferences from the library (increment 14)

Goal: the user ticks Lower calorie, Higher protein or Lower cost and gets a plan chosen from the
library to match, still reusing ingredients, with each meal's levels shown. Levels come from
Mealie's nutrition figures, otherwise from the AI. Usable on its own, with or without a provider.
Follows the change PRD's first delivery milestone, except that N2's chips on suggestion cards move
to M18 with the preview levels they need.

PRD features (change PRD 014): C1 (preferences on the form), C2 (planner follows them), C3 (levels
from classification), C5 (nutrition wording), N1 (levels for library recipes), N2 (chips and
figures on slots).

Exit criteria: AT-076 to AT-080 enabled and passing, AT-001 to AT-075 still passing as before, the
migration test for revision `0013`, the 500-recipe planner performance test with and without
preferences, and the nutrition contract test passing against Mealie v2.8.0 in CI.

Size: M (3 tasks, T083 to T085).

## M18 — Web, words and existing meals (increment 14)

Goal: the web search asks for recipes that match the preferences and meals and drops bad matches,
the user can describe a plan in words to fill the form, and meals already in Mealie count towards
ingredient reuse. Follows the change PRD's second delivery milestone, plus the suggestion-card
chips from the first.

PRD features (change PRD 014): C4 (web search), N1 (web preview levels), N2 (suggestion card
chips), N3 (describe the plan), N4 (reuse meals already in Mealie).

Exit criteria: AT-081 to AT-083 enabled and passing, AT-001 to AT-080 still passing as before, and
the migration tests for the new revisions (`0014` and the one after it). There is no test-scrape
nutrition contract test: Mealie v2.8.0 refuses to scrape local addresses (ADR-017), so the live smoke
test reports whether real previews carry nutrition.

Size: L (7 tasks, T086 to T092: two follow-ups from M17, two for the web search, two for meals
already in Mealie, and one for the description box). Planned at the end of M17.
