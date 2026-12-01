# Mealie Manager — design

- **Design system:** https://claude.ai/artifact/RwujFSRnX7qDAu5FYdUsFJ (tokens, components, brand book)
- **Screens canvas:** https://claude.ai/artifact/SdK6DgjuFgJdEswo8nPxFv
- **Tokens:** `tokens.css` (light values on `:root`, dark values under `prefers-color-scheme: dark`). Use the tokens; never hard-code a colour, size or radius.

## Principles

- The plan is the page. The plan grid is the main view; everything else supports it.
- Colour means something. `--basil` is the brand and the action colour. `--saffron` only ever marks a shared ingredient. `--beet` only ever marks leftovers. `--danger` means an error. No colour is decoration.
- Show real food and real numbers. Servings, dates and counts use the mono "data" style: `Tue 01 Dec`, `serves 4 · cooking for 2`.
- Lines, not shadows. Slots and fields have a 1px `--line` border. Only the plan summary bar has `--shadow-card`.

## Screens

| Screen | Mockup | PRD feature | States shown |
|---|---|---|---|
| Plan review (desktop) | `screens/plan-review.png` (+ `.html`) | F04, F05, F08, F10, F12 | recipe slot with shared chips; leftover slot; empty slot; summary bar; suggestions callout |
| Plan review (phone) | `screens/plan-review-phone.png` (+ `.html`) | same | each day is a stacked card; Save is a full-width button at the bottom |
| New plan | `screens/new-plan.png` (+ `.html`) | F03 | the form, chosen options highlighted, the "How plans are made" panel |
| Web suggestions | `screens/web-suggestions.png` (+ `.html`) | F06, F07, F08 | suggestion cards (site, title, slot it fills or swaps, shared and other ingredients, ingredients saved); the auto-import success notice |
| Settings | `screens/settings.png` (+ `.html`) | F01, F02, F08, F12 | Mealie connection (connected); AI providers (one active); planning (validation error); allowed and blocked sites |

The HTML files are static versions of the mockups. Read them for exact structure, spacing and type.

## Components

- **Nav bar:** 56px high on `--surface` with a `--line` bottom border. "Mealie Manager" in the display face at 18px/700. The current page's link is `--basil` with a 2px underline. Log out is a quiet text button because it posts a form.
- **Button:** primary (`--basil` fill, white text), secondary (`--surface` with a `--line` border), quiet (`--basil` text only). Height 40px (44px on phones), `--radius-sm`, 13px/600 Inter.
- **Field:** a label (13px/600), the control (40px, `--line` border, `--radius-sm`), then a hint (`--ink-muted`) or an error (`--danger`, which also turns the border `--danger`). Checkbox and radio groups are full-width option tiles. The selected tile has a 2px `--basil` border.
- **Meal slot:**
  - recipe: `--surface`, the name 15px/600, a servings data line, shared-ingredient chips, then quiet Swap and Clear
  - leftovers: `--beet-tint`, a 3px `--beet` left edge, an uppercase "Leftovers" tag in `--beet`, the recipe name, and `from <Day> <meal>`
  - empty: `--surface-sunk` with a dashed border, "No recipe — find more or leave empty", and quiet actions
- **Ingredient chip:** a `--saffron-tint` pill with a 6px `--saffron` dot and ink text, plus an optional `×N` count. Only for ingredients shared with other meals in the plan. A non-shared ingredient on a suggestion card is a plain outlined pill.
- **Status message:** `role="status"`. Success is `--success` on `--success-tint`, error is `--danger` on `--danger-tint`, and info is `--ink` on `--surface-sunk`.
- **Summary bar:** big numbers (28px display face) with captions: ingredients to buy, shared across meals, and lunches from leftovers (the leftover count is in `--beet`). At the right, a saffron-tint callout links to the suggestions.

## Layout

- Content max width 1120px, centred. Side padding 32px on desktop and 16px on phones.
- Plan grid on desktop: a row per day, with a 120px day column, then one equal column per planned meal and a 12px gap.
- Below 640px: each day is a card with a `--surface-sunk` header (day name in the display face, the date in data style) and its meals stacked, separated by `--line`.
- Forms are one column, max 560px. Settings sections use a two-column layout (a 280px description, then a panel) that stacks on phones.
- Spacing comes from the 4px scale: 4, 8, 12, 16, 24, 32.

## Type and fonts

Inter (400, 600) for text, Bricolage Grotesque (600–800) for headings and big numbers, and IBM Plex Mono (500) for data. The app **self-hosts** them; it must not load fonts from Google, because installs are self-hosted and may be offline. The woff2 files can come from the `@fontsource` packages at an exact version, for example `https://cdn.jsdelivr.net/npm/@fontsource/inter@5.0.16/files/inter-latin-400-normal.woff2`.

## Not shown, but required

- Focus: a 2px `--basil` outline with a 2px offset on every interactive element.
- Dark mode: the `tokens.css` dark values. The structure doesn't change.
- Touch targets are at least 44px on phones.
- Keep every existing `data-testid`. Tests rely on them.
