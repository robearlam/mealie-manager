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
