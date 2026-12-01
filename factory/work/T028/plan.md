# T028 Plan: Plan page restyle

Run: RUN-2026-12-01-T028-PLAN. Task: `factory/backlog/tasks/T028-plan-page-restyle.md` (Epic E8, Milestone M3, depends on T027). Binding: ADR-009 (visual design), ADR-010 (plan displays), `factory/design/design.md`, the design standard. Mockups: `factory/design/screens/plan-review.png` and `.html` (desktop), `plan-review-phone.png` and `.html` (phone).

## Goal

Give the plan page (`/plans/{id}` and the `#plan-grid` HTMX partial that every edit, save, regenerate and approve/deny swaps) the designed look at desktop and phone width, in light and dark mode. That covers the heading and its Regenerate and Save to Mealie actions, the summary bar, the day-by-meal grid with recipe, leftover and empty slots, shared chips, the swap options list, and every status message. It is markup and CSS, plus one small read-only addition to `SlotView` so a leftover slot can say `from Tue dinner`. Behaviour, routes, messages, `data-testid`s, ids and HTMX attributes do not change. Suggestion cards (T030) and the new-plan form and settings (T029) are untouched.

## Acceptance Criteria

- [ ] Desktop (>= 640px): the heading row shows the ISO-date `plan-heading` in the data style, with Regenerate (secondary) then Save to Mealie (primary) at its right. The summary bar is a bordered `--radius-md` card with `--shadow-card` (the only shadow on the page) and three stat blocks (28px display-face number over a caption); the leftovers number is `--beet`. The grid is a header row (empty, then one label per planned meal) followed by one row per day: a 120px day column (day name in the display face, ISO date in the data style), then one equal column per planned meal, 12px gap.
- [ ] Recipe slot: `--surface`, 1px `--line` border, `--radius-md`, name 15px/600, servings line in the data font (`serves S · cooking for P`, or `cooking for P`), shared chips (saffron-tint pill, 6px saffron dot, text `name ×N`), and quiet Swap and Clear along the bottom. `slot-note` text keeps its own text and is styled as muted small text.
- [ ] Leftover slot: `--beet-tint`, 3px `--beet` left edge, an uppercase "Leftovers" tag in `--beet` produced by CSS only, the name, and a data-font line `from <Day> <meal>` (for example `from Tue dinner`). The slot text still reads `Leftovers: <name>` (AT-005 and the helpers join text nodes with a space). Its source comes from the slot's stored `leftover_of_slot_id`.
- [ ] Empty slot: `--surface-sunk`, dashed `--line` border, the PRD text `No recipe — find more or leave empty` in muted text, and a quiet Choose action.
- [ ] `save-result-*` shows as a small status line inside the slot: `--success` when saved, `--danger` when failed.
- [ ] After each HTMX swap (options, swap, clear, regenerate, save, approve, deny, find more) the page is fully styled. The swap options list is a bordered list of full-width quiet buttons with no bullets, and the no-options message is muted. `edit-status`, `save-status`, `save-warning`, `plan-approximate`, `ai-disabled-notice` and `discovery-status` are styled as status messages (info on `--surface-sunk`; `save-warning` and failures use the danger or warning styles); they appear under the heading row, above the summary, so they sit next to the buttons that cause them.
- [ ] Phone (< 640px): no horizontal scroll at 375px width. Each day is a card with a `--surface-sunk` header (day name in the display face, date in the data style) and its meals stacked, separated by `--line`, each preceded by an uppercase meal label (`Lunch`, or `Lunch · leftovers` in `--beet` for a leftover). Swap and Clear are at least 44px tall. Save to Mealie is a sticky full-width 48px bar at the bottom, with Regenerate beside or above it.
- [ ] Dark mode follows the tokens: no fixed colour, size or radius in the new CSS (tokens only; 1px, 2px and 3px edge widths and the 11/13/15px type sizes already used in `app.css` are the only literals).
- [ ] Every `data-testid`, the `#plan-grid` id and target, and every `hx-*` attribute are unchanged. Every control is keyboard-reachable with the 2px `--basil` focus outline.
- [ ] AT-001 to AT-018 outcomes are unchanged (AT-014 to AT-017 pass; AT-018 stays pending until T030). `factory/validate all` passes, including the existing browser tests.

PRD acceptance tests this task turns on: none newly enabled. The ones that must keep passing and render through this template are AT-004/F04 (grid and slots), AT-005/F05 (`Leftovers: <name>`), F06 to F08 slot placement, F10 (save results, edit), and AT-014 to AT-017 (summary, chips, servings line). AT-018 stays pending.

## Design

### UI

Markup (`partials/plan_grid.html`; `pages/plan.html` is unchanged).

```
<section id="plan-grid" class="plan">
  <header class="plan-head">
    <h2 data-testid="plan-heading" class="data">{iso} to {iso}, N people</h2>   (text unchanged)
  </header>
  <p role="status" ...edit-status / save-status> , <p class="warning" save-warning>   (moved here)
  <div class="summary" data-testid="plan-summary">
    <p class="stat"><span class="stat-num" data-testid="summary-to-buy">11</span> <span class="stat-label">ingredients to buy</span></p>
    <p class="stat"> ... summary-shared ... </p>
    <p class="stat stat-leftovers"> ... summary-leftovers ... </p>
    {% if plan.suggestions %}<div class="summary-callout"><span>N web suggestions</span> <a href="#suggestions" data-testid="summary-review">Review</a></div>{% endif %}
  </div>
  <table class="plan-grid" data-testid="plan-grid"> ...                             (see below)
  ai-disabled-notice, discovery-status, plan-approximate                           (same place, now styled)
  <section id="suggestions"> ... unchanged markup (T030) ...
  <div class="plan-actions">
    <form regenerate ...><button class="btn btn-secondary">Regenerate</button></form>
    <form save ...><button type="submit" class="btn">Save to Mealie</button></form>
  </div>
</section>
```

- The plan actions stay last in the DOM (tab order follows the grid) but sit at the top right on desktop and at the bottom on phone through CSS grid placement. Order in the DOM is Regenerate then Save, matching the mockup. The form attributes, `data-testid="regenerate"` and button texts do not change, so the browser test's `get_by_role("button", name="Save to Mealie")` and `clear-*` lookups still resolve to exactly one element.
- The `Review` callout text counts all `plan.suggestions` (`N web suggestion(s)`); it does not claim anything about shared ingredients, because T030 owns the savings wording.
- Table: keep `<table class="plan-grid">`, `thead`, `th scope`, `td data-label`. Row header becomes `<th scope="row"><span class="day-name">{{ day.strftime("%A") }}</span> <time class="data" datetime="{iso}">{iso}</time></th>`. ISO date stays; the weekday is extra text.
- Slot cell: `<td data-label="Lunch">` holds one wrapper `<div class="slot slot-recipe|slot-leftover|slot-empty">` containing, in order, the existing `data-testid="slot-…"` div (name, `slot-note`, servings line, chips, save-result) and then the existing `.slot-actions` div. The slot test-id div keeps `data-kind` and `data-recipe-id`.
  - Recipe: `<span class="name">{{ name }}</span>`, `slot-note` small, `<small class="slot-servings data">`, `<ul class="chips">` with `<li class="chip" data-testid="shared-{{ key }}">`.
  - Leftover: `<span class="visually-hidden">Leftovers:</span> <span class="name">{{ name }}</span>` then `<span class="data slot-from">from {{ src.strftime("%a") }} {{ meal }}</span>` when `slot.leftover_from` exists. The visible "LEFTOVERS" tag is `.slot-leftover::before` with `content: "Leftovers" / ""` (the empty alt text keeps it from being read twice). Two separate text nodes joined by a space gives `Leftovers: <name>`, which is what the helper and AT-005 read.
  - Empty: the `no_recipe_text` in a `<span class="slot-empty-text">`.
- Actions: Swap/Choose link gets `class="btn btn-quiet"`; Clear button gets `class="btn-quiet"`. Labels stay `Swap`, `Choose`, `Clear`. The options `<ul data-testid="slot-options" class="slot-options">` with `<li data-testid="option-…">` and each option button `class="btn btn-quiet"`.

CSS (`web/static/app.css`, tokens only):

- Replace the current `.plan-grid`, `.save-result`, `.slot-actions` and the phone `.plan-grid` rules with the new ones. Leave the unrelated sections and the `.suggestions` rules alone (T030).
- `.plan`: `display:grid; grid-template-columns:minmax(0,1fr) auto; gap:var(--space-4) var(--space-4)`. Children default to `grid-column:1 / -1`; `.plan-head` is `grid-column:1; grid-row:1`; `.plan-actions` is `grid-column:2; grid-row:1; align-self:end; display:flex; gap:var(--space-2)`. The forms inside have `margin:0`.
- `.plan-head h2` and `plan-heading` use the data font (muted, 13px) for the date line. `h1` already uses the display face.
- `.summary`: flex wrap, gap `--space-8`, padding `--space-4 20px`, `--surface`, 1px `--line`, `--radius-md`, `--shadow-card`. `.stat` is a column with margin 0; `.stat-num` is display face 28px/32px 700; `.stat-label` 13px muted; `.stat-leftovers .stat-num` is `--beet`. `.summary-callout` has `margin-left:auto`, saffron-tint fill, `--radius-sm`, padding `--space-2 --space-3`, and is centred vertically. The callout uses `--saffron-tint` for the "shared ingredient" association only as in the mockup.
- Desktop grid: `.plan-grid` is `display:block`; `thead tr` and `tbody tr` are `display:grid; grid-template-columns:120px; grid-auto-columns:minmax(0,1fr); grid-auto-flow:column; gap:var(--space-3)`, so the meal-column count needs no inline style. `tbody tr` gets `margin-bottom:var(--space-3)`. `td` has no padding or borders (the `.slot` draws the box). `th` header cells are the muted 13px/600 labels. The `th[scope=row]` is flex column with the day name in the display face 16px and the date in the data style.
- `.slot`: flex column, gap `--space-2`, padding `--space-3`, 1px `--line`, `--radius-md`, `--surface`, `min-height:112px`, `height:100%`. `.slot-actions` has `margin-top:auto`, flex wrap, gap `--space-1`, and its forms are `margin:0`. `.slot-actions .btn-quiet` has `min-height:32px` on desktop and 44px on phone, padding `0 --space-2`.
- `.slot-leftover`: `--beet-tint`, `border-left:3px solid var(--beet)`; the `::before` tag is 11px/16px 600, letter-spacing .06em, uppercase, `--beet`. `.slot-empty`: `--surface-sunk`, dashed border, muted 13px text, justify centre.
- `.chips`: flex wrap, gap `--space-1`, no list style, margin 0, padding 0. `.chip`: inline-flex, gap 6px, padding `2px 10px`, `--radius-pill`, `--saffron-tint`, `--ink`, 13px/18px; `::before` is a 6px `--saffron` dot.
- `.save-result`: 13px, `--success`; `[data-status="failed"]` is `--danger`. `.visually-hidden`: the standard clip rule.
- `.slot-options`: `list-style:none; padding:0; margin:var(--space-1) 0 0; border:1px solid var(--line); border-radius:var(--radius-sm); background:var(--surface)`; `li + li` has a top border; option buttons are `width:100%; justify-content:flex-start`; the no-options `li` is muted padding.
- Status messages in the plan reuse the existing `[role="status"]` rules (info, plus the `data-status` error variant). `.warning` stays as is, with `margin:0` inside the grid. `plan-approximate` and `ai-disabled-notice` need no new rule beyond zero margin in the grid.
- Phone (`max-width:639px`, merge with the existing phone block): `.plan` is a single column; `.plan-head` and `.plan-actions` are `grid-column:1`; `.plan-actions` becomes `position:sticky; bottom:0; grid-row:auto; order:99; padding:var(--space-3) 0; background:var(--ground); z-index:1`, with Save `flex:1; min-height:48px`. `thead` is hidden. `tbody tr` is a card (`display:block; --surface; 1px --line; --radius-md; overflow:hidden; margin-bottom:var(--space-4)`); `th[scope=row]` is the `--surface-sunk` header, flex, space-between, baseline; `td` is `display:block; padding:var(--space-3) var(--space-4); border-top:1px solid var(--line)`, with `td::before { content: attr(data-label); }` styled as the 11px uppercase muted label. `td:has(.slot-leftover)` gets `--beet-tint` and an inset 3px `--beet` left edge, with its label content `attr(data-label) " · leftovers"` in `--beet`; `.slot-leftover::before` is hidden. `td:has(.slot-empty)` gets `--surface-sunk`. Inside a card, `.slot` loses its border, background, radius, padding and min-height. Tables must not force width: `min-width:0` on the grid children and `overflow-wrap:anywhere` on `.name` so long recipe names cannot widen the page.

### Data

`services/planning.py`: add a field `leftover_from: tuple[dt.date, str] | None = None` at the end of `SlotView`. In `PlanService.get`, build `targets = {row.id: (row.date, row.meal) …}` before the slots tuple, and pass `targets.get(row.leftover_of_slot_id)` when the row's kind is leftover and `leftover_of_slot_id` is not None. No schema change (`leftover_of_slot_id` already exists in `db/models.py`), no new query, and the `SlotView` constructor is only called here.

### API contract / CLI

No route, form or message changes. No CLI.

## Approach

The simplest sound route is to keep the table-based semantic markup and the one `plan_grid.html` partial that both the page and every HTMX response render, restyle with classes, and rewrite only the plan-page parts of `app.css`. Only the leftover source line needs data the view does not have, so `SlotView` gains one optional field filled from the existing foreign key. Plan figures still come from `domain/insights.py` through `plan.insights` (ADR-010); nothing is computed in the template apart from formatting a date and counting `plan.suggestions`.

Files touched: `src/mealie_manager/web/templates/partials/plan_grid.html`, `src/mealie_manager/web/static/app.css`, `src/mealie_manager/services/planning.py`, and tests listed below. `base.html`, `pages/plan.html`, routes, `tokens.css` and `fonts.css` are not changed. The suggestion section markup is left as is so T030 can restyle it; it only inherits the new page grid (full-width row).

## Slices

1. Service: add `SlotView.leftover_from`, fill it in `PlanService.get`, with an integration test (leftover slot has the source date and meal; recipe and empty slots have None; clearing the source makes the leftover empty and `None`).
2. Markup: rework `plan_grid.html` as designed (header, summary stats and callout, row headers, `.slot` wrapper and kinds, chips, actions classes, options list, messages moved under the heading, actions block last). Keep every `data-testid`, `hx-*` attribute and text; run `tests/integration` and `tests/acceptance` to confirm nothing moved that they read.
3. Desktop CSS: page grid, summary, table grid, slots, chips, actions, options list, status messages. Remove the superseded `.plan-grid` and `.slot-actions` rules.
4. Phone CSS: day cards, meal labels, leftover and empty variants, sticky Save bar, 44px targets, no horizontal overflow.
5. Browser check by hand, then a test: with Playwright at 1120px and 375px, light and dark (`color_scheme`), screenshot a generated plan with a leftover, an empty slot, chips, an open options list, a save failure and a save success, and compare with the two mockups. Add the 375px no-overflow test (below). Fix what differs.
6. `factory/validate all`.

## Test Plan

| Criterion | Proof |
|---|---|
| `leftover_from` data | New integration test in `tests/integration/test_plan_routes.py` (or the planning service test file): generate a plan with `leftovers=next_day_lunch` on `FakeMealie`; the leftover slot's `leftover_from` is the cooked dinner's date and `dinner`; the page contains `from <Day> dinner` inside `slot-<date>-lunch`. |
| Leftover text and AT-005 | `tests/acceptance/test_f05_leftovers.py` still passes unchanged (`Leftovers: Monday stew` in the slot text). |
| Test ids, `#plan-grid`, partial shape | Existing integration and acceptance tests; `tests/integration/test_suggestion_routes.py` still sees the partial starting with `<section id="plan-grid"`. A new assertion in a plan-route test that the HTMX response and the full page both contain `plan-summary`, `plan-grid`, `regenerate` and each slot's `swap-` and `clear-` ids. |
| Chips, servings, summary (AT-014 to AT-017) | Existing tests for `summary-*`, `shared-*` and the servings line pass unchanged. |
| Options and edit status after swap | Existing edit-route tests; the options partial renders `slot-options` with `option-<id>` for the chosen slot only. |
| Browser flows | `tests/browser/test_plan_and_save.py` and `test_suggestions.py` run unchanged: the Clear button inside `clear-*`, the Save to Mealie button, `save-status` and `save-result-*` all still resolve. |
| No horizontal scroll at 375px | New browser test `tests/browser/test_plan_layout.py` (`@pytest.mark.browser`): set viewport 375x800, generate a plan with a long recipe name, assert `document.documentElement.scrollWidth <= clientWidth`. T031 will build on this file for further restyle checks. |
| Look matches mockups, dark mode | Manual screenshots at desktop and phone width in light and dark (slice 5), recorded in the build notes; the CSS contains no fixed colours (a grep of the new rules for `#` and `rgb` returns nothing). |
| Whole suite | `factory/validate all` (lint, typecheck, tests). |

## Risks

- Moving the Regenerate and Save forms in the DOM could break a test that depends on order. Mitigation: all lookups are by test id or role and name; the only DOM change is order between the two buttons. Slice 2 runs the full test directories.
- Splitting the leftover text into a hidden prefix and the name risks breaking the `Leftovers: <name>` assertions if the whitespace between the nodes is lost. Mitigation: a literal space between the two spans, and AT-005 plus the new integration test.
- `display:grid` on table rows is fine in current browsers and keeps `<table>` semantics for screen readers only partly (some engines drop table roles when rows are `display:grid`). Mitigation: keep `th scope` and add `role` attributes only if a check shows the roles dropped; this is recorded as a decision.
- The sticky Save bar can cover the last card or the suggestion section on phones. Mitigation: bottom padding on the section equal to the bar height, and checked in the 375px screenshots.
- A long recipe name or many chips could overflow a narrow column. Mitigation: `minmax(0,1fr)` columns, `overflow-wrap:anywhere` on names, wrapping chips, and the 375px test.
- T030 restyles the suggestion cards in the same file and template; the suggestion section is left untouched here, so the merge surface is limited to the stylesheet's `.suggestions` block, which this task does not edit.
- The mockup's summary callout text (`share ingredients with this plan`) is not reproduced; the figure it needs is T030's.

## Decisions

- Keep the visible heading text and `plan-heading` as ISO dates (`2026-12-01 to 2026-12-05, 2 people`), styled in the data font, instead of the mockup's "This week's plan" and `Tue 01 Dec – Sat 05 Dec` line: tests and the task fix the ISO text, and the mockup title is wrong for any other week.
- Add `SlotView.leftover_from` from the existing `leftover_of_slot_id`: the design needs `from Tue dinner`, the page has no other source for it, and no schema change is needed.
- Render the "Leftovers" tag as `::before` with an empty alt, and keep the literal `Leftovers: <name>` in a visually hidden prefix: satisfies "tag by CSS only" while the slot text assertions keep passing.
- Keep the labels `Swap`, `Choose` and `Clear` (not the mockup's `Choose a recipe` and `Find on the web`): the second action would be new behaviour, and the task forbids a behaviour change.
- Put the page header and actions in one CSS grid and keep the actions last in the DOM: top-right on desktop, sticky bottom on phone, without duplicating the buttons (the browser tests locate the Save button by role and name).
- Order Regenerate before Save in the DOM to match the mockup and put the primary action last.
- Move `save-warning`, `save-status` and `edit-status` above the summary: with the buttons at the top on desktop, the result should appear next to them; test ids and text are unchanged.
- The summary callout shows `N web suggestion(s)` plus the Review link: the "share ingredients" figure belongs to T030's insights, and this task must not invent a count.
- Use `grid-auto-flow:column` on table rows for the meal columns: avoids an inline style carrying the meal count and keeps the markup identical.
- Phone meal label comes from `td::before` with `data-label`, and leftover cells swap it to `<Meal> · leftovers` in CSS: matches the mockup without extra markup.
- The only new test files are `test_plan_layout.py` (375px overflow) and the `leftover_from` integration test: the full restyle browser checks are T031's.
