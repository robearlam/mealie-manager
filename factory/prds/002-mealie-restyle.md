# Change PRD — Mealie Manager: Restyle to the design

## Goal

Make Mealie Manager look and feel like the agreed design. Today the UI works but is near-unstyled: Pico.css's defaults over plain markup. This change rebuilds the presentation of every existing screen to match the design system and mockups in `mealie-restyle.design/`, and adds the small read-only displays the mockups introduce: a plan summary bar, shared-ingredient chips, a servings line on every recipe slot and "ingredients saved" on suggestion cards. Behaviour, routes, forms and data stay exactly as they are.

## User Interface

Design: factory/design/

The design is binding. Use the tokens in `tokens.css`, build each screen to its mockup (`screens/*.png`, with the static `.html` for exact structure) at desktop and phone width, and follow `design.md` for the components, layout, type and the states the mockups don't show (focus, dark mode).

## Changes to Existing Features

None. Every existing behaviour, route, form field, validation message and `data-testid` stays as it is, and every existing acceptance test (AT-001 to AT-013) keeps passing unchanged. Only presentation changes: markup structure, classes and styles. Where a mockup shows the suggestion review queue as its own page, keep it where it is today (a section of the plan page) and style it as the cards in `screens/web-suggestions.png`. The summary bar's "Review" link scrolls to that section.

## New Features

### 1. Designed look and page frame

Every page uses the design tokens, the self-hosted fonts and the designed navigation bar.

- Example: `GET /` includes a stylesheet that defines `--basil: #2d7a4e` and `--saffron: #e8a91f` on `:root`, with dark values under `prefers-color-scheme: dark`.
- Example: the page's fonts are served by the app itself (`/static/fonts/*.woff2`). No response references `fonts.googleapis.com` or `fonts.gstatic.com`.
- Example: the nav shows "Mealie Manager", then Plan and Settings, then Log out. On `/settings` the Settings link has `aria-current="page"`.
- Example: every focusable element gets a visible 2px outline when focused with the keyboard.

### 2. Plan summary bar

The plan page shows three counts above the grid: the distinct ingredients to buy (staples excluded), the ingredients shared by two or more cooked meals, and the slots filled by leftovers.

- Example, with the shared-ingredients library (A "Chicken stir-fry": chicken, peppers, rice, soy sauce; D "Pepper fried rice": rice, peppers, egg, soy sauce), a plan of 2 dinners with `leftovers=none` that picks A and D shows `5` to buy, `3` shared (peppers, rice, soy sauce) and `0` from leftovers. Each count has its own `data-testid`: `summary-to-buy`, `summary-shared` and `summary-leftovers`.
- Example: `people=2, leftovers=same_meal`, with a dinner that `servings=4` → `summary-leftovers` shows `1`.

### 3. Shared-ingredient chips

Each recipe slot shows a chip for each of its ingredients that's shared with another cooked meal in the plan, with a `×N` count of how many cooked meals use it.

- Example: in the plan above, slot A shows the chips `peppers ×2`, `rice ×2` and `soy sauce ×2`, and no chip for `chicken`. Chips have `data-testid="shared-<ingredient>"`.
- Example: a recipe that shares nothing shows no chips.
- Example: staples (salt, olive oil…) never get a chip.

### 4. Servings line on every recipe slot

Every recipe slot shows `serves S · cooking for P` in the data style, not only when S is less than P (the existing "serves 2, cooking for 4" note keeps its `slot-note` test id and text).

- Example: `people=2` with a recipe of `servings=4` → the slot shows `serves 4 · cooking for 2`.
- Example: a recipe with no servings in Mealie → `cooking for 2`.

### 5. Ingredients saved on a suggestion card

Each web suggestion card shows how many fewer distinct ingredients the plan would need if it were used in its slot.

- Example: a suggestion that fills an empty slot and needs one ingredient the plan doesn't already have shows `+1 ingredient to buy`.
- Example: a suggestion that replaces a slot's recipe and so removes two ingredients only that recipe needed shows `−2 ingredients to buy`.
- Example: no change shows `no change to the shopping list`. The text sits in `data-testid="suggestion-saving"`.

## Compatibility

No breaking changes. No routes, form fields, test ids or stored data change, and no data migration is needed.

## Stack Changes

- The design's tokens become the app's base stylesheet. Pico.css may be removed if it fights the design; the architecture review decides, and the screens must match the mockups either way.
- Self-hosted fonts, vendored with `factory-fetch` from the `@fontsource` packages at exact versions:
  - `https://cdn.jsdelivr.net/npm/@fontsource/inter@5.0.16/files/inter-latin-400-normal.woff2` and `…inter-latin-600-normal.woff2`
  - `https://cdn.jsdelivr.net/npm/@fontsource/bricolage-grotesque@5.2.8/files/bricolage-grotesque-latin-600-normal.woff2` and `…-700-normal.woff2`
  - `https://cdn.jsdelivr.net/npm/@fontsource/ibm-plex-mono@5.0.8/files/ibm-plex-mono-latin-500-normal.woff2`

## Delivery Milestones

One milestone: the frame and tokens first, then the plan page, the new-plan form, settings, and the suggestion cards.

## Out of Scope

- New routes or a separate suggestions page.
- Changes to planning, saving, the suggestion pipeline or authentication.
- A theme switcher. Dark mode follows the OS setting.
- Icons. The design uses words for now.
- The auth hardening noted after M2.

## Environment

None new.
