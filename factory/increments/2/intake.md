# Change Intake — Increment 2

PRD: factory/prds/002-mealie-restyle.md
Date: 2026-12-01

## Summary

Restyle every existing screen to the agreed design in `factory/design/` (tokens, self-hosted fonts, designed nav bar, plan grid, new-plan form, settings, suggestion cards, dark mode, focus outlines, phone layout). Behaviour, routes, forms, validation messages, `data-testid`s and stored data stay as they are. Five small read-only displays are added: the plan summary bar (`summary-to-buy`, `summary-shared`, `summary-leftovers`), shared-ingredient chips (`shared-<ingredient>` with `×N`), a servings line on every recipe slot, and an "ingredients saved" line on suggestion cards (`suggestion-saving`). The suggestion review queue stays a section of the plan page. The summary bar's "Review" link scrolls to it. Fonts are vendored with `factory-fetch`. Whether Pico.css is removed is left to the architecture review.

## Behaviour Changes

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| None | None | None |

The PRD's *Changes to Existing Features* section says "None. Every existing behaviour, route, form field, validation message and `data-testid` stays as it is, and every existing acceptance test (AT-001 to AT-013) keeps passing unchanged." No test may be superseded in this increment.

## New Behaviour

Each item needs new acceptance tests, in a new file per feature. The existing tests must not be edited.

1. **Designed look and page frame.**
   - A base stylesheet that defines `--basil: #2d7a4e` and `--saffron: #e8a91f` on `:root`, with dark values under `prefers-color-scheme: dark`. It comes from `factory/design/tokens.css`.
   - Fonts served from `/static/fonts/*.woff2`, with no reference to `fonts.googleapis.com` or `fonts.gstatic.com` in any response. This needs five woff2 files fetched with `factory-fetch` at the exact versions the PRD lists.
   - Nav bar: "Mealie Manager", Plan, Settings, Log out. The current page's link has `aria-current="page"`.
   - A 2px visible keyboard focus outline. This can only be checked in the browser tests, or by checking the stylesheet text.
2. **Plan summary bar.**
   - Three counts above the grid, with test ids `summary-to-buy`, `summary-shared` and `summary-leftovers`.
   - To buy is the distinct ingredients, staples excluded.
   - Shared is the ingredients used by two or more cooked meals.
   - Leftovers is the number of leftover-filled slots.
   - This needs a new read-only computation. It should reuse the planner's existing ingredient and staples logic, not duplicate it. The PRD examples are 5 / 3 / 0 for the shared-ingredients library, and 1 for `people=2, leftovers=same_meal` with `servings=4`.
3. **Shared-ingredient chips.**
   - One chip per ingredient of a recipe slot that is used by two or more cooked meals in the plan, with `×N` as the count of cooked meals.
   - Test id `shared-<ingredient>`. Staples never get a chip, and slots that share nothing show none.
4. **Servings line on every recipe slot.**
   - `serves S · cooking for P`, or `cooking for P` when Mealie has no servings.
   - The existing `slot-note` ("serves 2, cooking for 4", shown when S is less than P) keeps its test id and text.
5. **Ingredients saved on suggestion cards.**
   - `data-testid="suggestion-saving"` shows `+N ingredient(s) to buy`, `−N ingredient(s) to buy` or `no change to the shopping list`.
   - This is the change in the plan's distinct ingredient count if the suggestion were used in its slot. It needs a new read-only computation per suggestion, using its placement and its ingredients.

Assets and markup that are new but carry no behaviour: the vendored fonts, the base stylesheet, and the static "How plans are made" panel on the new-plan form, which the mockup shows.

## Conflicts

Each is resolved by keeping the existing behaviour.

1. **Mockup text versus asserted text on leftover slots.**
   - The design shows an uppercase "Leftovers" tag, the recipe name and `from <Day> <meal>`.
   - AT-004 and AT-006 assert the slot element's text contains `Leftovers: <recipe name>`.
   - Chosen: keep the literal text `Leftovers: <name>` inside the `slot-<date>-<meal>` element. The tag, styling and `from …` line are added around it. The tag may be styled uppercase with CSS only.
2. **Date style.**
   - `design.md` shows dates as `Tue 01 Dec`. Today the plan heading and row headers show ISO dates (`plan-heading`, the row `<th>`).
   - The PRD says text and test ids stay unchanged.
   - Chosen: keep ISO text wherever it exists today. The data font may be applied to it, but the format is not changed. Any `Tue 01 Dec` form would be additional text (for example the phone card header), not a replacement.
3. **Suggestion cards versus `suggestion-ingredients`.**
   - The mockup splits shared and other ingredients into chips and plain pills.
   - AT-010 reads one `suggestion-ingredients` element per card and expects it to contain every ingredient name.
   - Chosen: keep a single `suggestion-ingredients` element per card that contains all the ingredient names. The chip and pill styling goes inside it. The existing `suggestion-url`, `suggestion-servings` and `suggestion-state` elements and their text also stay.
4. **Suggestions as a separate page.**
   - The mockup shows a separate page. The PRD says to keep the queue as a section of the plan page.
   - Chosen: keep the section (`suggestions`), styled as cards. The "Review" link is an in-page anchor, not a new route.
5. **Design path.**
   - The PRD refers to `mealie-restyle.design/`. The design actually lives in `factory/design/`.
   - Chosen: `factory/design/` is the binding source, as the PRD's own User Interface section says.
6. **Plan table versus design layout.**
   - The design describes a grid with a card-per-day layout on phones. Today the plan is a `<table class="plan-grid">` with `data-label` cells.
   - Chosen: the markup may change, but every `data-testid` and the form and HTMX targets (`#plan-grid`, `outerHTML` swaps) must stay.

## Assumptions

- "Cooked meals" for the chips, `×N` and the summary's shared count means recipe slots only. Leftover and empty slots don't count, so a leftover isn't counted twice.
- A recipe used in two slots counts as two cooked meals.
- Ingredient matching and staples use the same normalisation as the planner (ADR-006). Staples are excluded from to-buy, shared, chips and suggestion savings alike.
- The `suggestion-saving` figure compares distinct non-staple ingredients with the suggestion in its slot against the current plan. A suggestion with `placement == "none"` ("extra option") shows `no change to the shopping list`, since it isn't placed in a slot. A suggestion that replaces a slot's recipe counts the ingredients only that recipe needed as removed.
- Singular and plural follow the examples (`+1 ingredient to buy`, `−2 ingredients to buy`). The minus sign is U+2212, as in the PRD.
- The "How plans are made" panel is static copy taken from the mockup and carries no behaviour.
- The summary and chips update when the grid is re-rendered after swap, clear, regenerate or approve, because they are part of the `#plan-grid` partial.
- No new Alembic revision and no new dependency are needed.
- Pico.css removal is an architecture decision (a new ADR or an amendment). Either way the tests don't depend on it.

## Risks

- The five new displays are computed in the plan page's render path. The computation must stay pure, in `domain/`, and not change planning, saving or suggestion behaviour. Otherwise AT-003 to AT-013 could regress.
- Existing acceptance tests read slot text and `data-testid`s. Extra content inside `slot-*` elements (servings line, chips, tags) could break equality-style assertions. The helpers use `in` matching today, but the delivering task must run all of AT-001 to AT-013 unchanged.
- `serves S · cooking for P` appears in the slot next to the existing `serves 2, cooking for 4` note. Tests that search slot text for `serves` must still match only `slot-note`.
- Removing Pico.css could unstyle elements the design doesn't cover, such as the `<small>` and `role="status"` messages, and HTMX-swapped partials and the options list. Keeping it avoids that, but it may fight the tokens.
- Fonts need network access at build time through `factory-fetch`. Wrong versions or paths would leave broken `@font-face` rules that fail silently at runtime. A test should check that each declared font file exists and is served.
- Visual fidelity (phone width, dark mode, focus outlines) can't be fully asserted through HTML tests. The browser tests (Playwright) must cover some of it, or acceptance rests on review of screenshots against `factory/design/screens/*.png`.
- Locale and the minus sign (U+2212) in `suggestion-saving` are easy to get wrong. The tests should assert the exact string.
- The Mealie-style `data-testid` for chips, `shared-<ingredient>`, needs a defined slug for ingredient names with spaces (`soy sauce`). The PRD's example uses the plain name. This is assumed to be the normalised ingredient name unchanged.
