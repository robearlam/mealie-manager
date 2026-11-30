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
