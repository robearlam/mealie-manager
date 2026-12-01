# T030 Plan: Suggestion cards and ingredients saved

Run: RUN-2026-12-01-T030-PLAN. Task: `factory/backlog/tasks/T030-suggestion-cards-and-saving.md` (Epic E8, Milestone M3, depends on T027 and T028). Binding: ADR-009 (visual design system), ADR-010 (plan displays), `factory/design/design.md`, the design standard. Mockup: `factory/design/screens/web-suggestions.png` and `.html` (structure only; its colours map to tokens).

## Goal

Style the suggestion review queue, which stays the `#suggestions` section inside `#plan-grid`, as the cards in the mockup. Each pending card shows how many fewer or more ingredients the plan needs if the suggestion took its slot, using `suggestion_saving` and `format_saving` from `domain/insights.py` (T027). Discovery, placement, approval, deny and import behave exactly as before.

## Acceptance Criteria

- [ ] Every pending suggestion card has one element `data-testid="suggestion-saving"` whose text is exactly `+N ingredient to buy` / `+N ingredients to buy`, `−N ingredient(s) to buy` (U+2212) or `no change to the shopping list`, produced only by `format_saving(suggestion_saving(...))`. No template or service code builds those strings or does the arithmetic.
- [ ] A suggestion with `placement == none` shows `no change to the shopping list`. Staples never count towards the figure.
- [ ] The figure is measured against the current plan on every `#plan-grid` render (create, reload, edit, regenerate, find more, approve, deny). After an approval that fills a slot, the remaining cards show recomputed figures.
- [ ] Approved, auto-imported and denied cards show their state in `suggestion-state` with the existing text and no saving line and no Approve or Deny forms.
- [ ] Card layout follows `web-suggestions.png`: site (mono), title link, placement line, ingredients, a data line `serves S · <saving>`, then Approve and Deny buttons at the bottom of the card. Cards sit in a responsive grid (about 320px minimum, one column on phones). The queue section keeps Find more and `suggestion-status`. A `placement == none` card carries the "extra option" tag.
- [ ] All of a suggestion's ingredient names are inside the single `suggestion-ingredients` element. Names that the current plan already uses (non-staple keys of its cooked recipes) are `chip`s; every other name, including staples, is a plain pill.
- [ ] `suggestion-url`, `suggestion-servings`, `suggestion-state`, `suggestion-title`, `suggestion-site`, `data-status`, `data-placement`, `data-placement-kind`, `approve-<id>`, `deny-<id>`, `find-more` and every `hx-*` attribute are unchanged.
- [ ] Cards were looked at against the mockup at 1280px and 375px, in light and dark mode, in every state (pending fill, pending swap, extra option, approved, auto-imported, denied, with and without servings). No horizontal scroll at 375px, buttons at least 44px high on phones, a visible 2px `--basil` focus outline, and no fixed colours in `app.css`.
- [ ] AT-018 (`tests/acceptance/test_f17_suggestion_saving.py`, four tests) is enabled by deleting the `@pytest.mark.skip` lines only, and passes. AT-010, AT-011, AT-012, AT-013 and the approve and deny browser test pass unchanged. `factory/validate all` passes.

PRD acceptance tests this task turns on: AT-018 (F17: `test_f17_filling_an_empty_slot_with_one_new_ingredient`, `test_f17_replacing_a_recipe_removes_two_ingredients`, `test_f17_extra_option_shows_no_change`, `test_f17_staples_do_not_count_towards_the_saving`). Guarded as regressions: AT-006/F06 (`test_f06_web_suggestions.py`), AT-010 to AT-013 and the browser flow in `tests/browser/test_suggestions.py`.

## Design

### UI

Section markup in `templates/partials/plan_grid.html` replaces the current `<ul class="suggestions">` rows. Heading `h3` "Recipes from the web" stays. Structure (the `li` is the card; the list becomes a grid):

```
<section id="suggestions" data-testid="suggestions">
  <h3>Recipes from the web</h3>
  <ul class="suggestions">
    <li class="card" data-testid="suggestion-{id}" data-status data-placement data-placement-kind>
      <span class="site mono" data-testid="suggestion-site">www.example.com</span>
      <a class="card-title" data-testid="suggestion-title" href=... rel="noopener noreferrer" target="_blank">Title</a>
      <small class="data" data-testid="suggestion-url">https://...</small>
      <span class="place" data-testid="suggestion-placement">Would fill <b>Fri 04 Dec · dinner</b> (empty)</span>
                                              | Swap for <b>Sat 05 Dec · lunch</b> (Greek salad)
                                              | Shares ingredients · no slot to improve
      <small class="tag">extra option</small>                (placement none only)
      <span class="ingredients" data-testid="suggestion-ingredients">
        <span class="chip">peppers</span> <span class="pill-plain">black beans</span> ...
      </span>
      <p class="data card-figures">
        <span data-testid="suggestion-servings">serves 4</span> · <span data-testid="suggestion-saving">−1 ingredient to buy</span>
      </p>
      <div class="card-actions"> approve form + deny form  |  <small data-testid="suggestion-state">...</small> </div>
    </li>
  </ul>
  suggestion-status paragraph, Find more form
</section>
```

Points Build must keep exact:

- `suggestion-servings` keeps its text `Serves N` (existing wording, capital S, unchanged by this task) and is rendered only when servings is set. The mockup's lowercase `serves 4` is not adopted for that element (see Decisions). When servings is missing, the data line shows only the saving.
- `suggestion-saving` is a separate element holding only the saving text, so `doc.text("suggestion-saving")` equals the exact string. It is rendered only for `status == "pending"`.
- Chips use the existing `.chip` (saffron: shared ingredients only, per the design standard). Plain pills get a new `.pill-plain` (token border `--line`, `--ink-muted`, pill radius). Ingredient names are separated by whitespace only, no commas. `suggestion-ingredients` text is therefore `chicken rice` after whitespace collapse.
- Buttons: Approve reads "Approve and import" (mockup wording; the browser test finds it by substring `Approve`, which still matches) with `btn`; Deny reads "Deny" with `btn btn-secondary`. Forms, actions, `hx-*` attributes and `data-testid` stay on the same elements. Find more button stays "Find more" styled `btn btn-secondary`.
- Placement line is new text and gets the new test id `suggestion-placement` (added to the vocabulary, not renamed). The strings are static copy from the mockup; the slot label is `Fri 04 Dec · dinner` (strftime `%a %d %b`).
- Approved, auto-imported and denied cards keep the existing `suggestion-state` text; they are dimmed with `--surface-sunk` and a `--ink-muted` title, status carried by text and `data-status`, not colour alone.

Layout and tokens (all in `static/app.css`, tokens only for colour, radius and the 4px spacing scale; structural literals such as the 320px grid minimum allowed, same rule as T026 and T029):

- `.suggestions`: `display: grid; grid-template-columns: repeat(auto-fill, minmax(min(320px, 100%), 1fr)); gap: var(--space-4)`. This replaces the existing flex rule on `.suggestions li`.
- `.suggestions .card`: `--surface`, 1px `--line`, `--radius-md`, 20px padding, flex column, gap `--space-3`, `--shadow-card`. Title in `--font-display` 18px/24px 650. Site and data lines in `--font-mono` 13px `--ink-muted`. `.card-actions` is `margin-top: auto` with `--space-2` gap so buttons align at the card bottom.
- Phone (`max-width: 639px`): one column; `.card-actions .btn` is at least 44px high and may wrap. `#plan-grid > *` already resets margins; `#suggestions` spans the grid (`grid-column: 1 / -1`, already set).
- Tag "extra option": small pill using `--surface-sunk` and `--ink-muted` (not saffron, not beet).
- Dark mode follows from the tokens; nothing in `app.css` is conditional on colour scheme (the T026 guard test forbids `prefers-color-scheme`).
- Existing global `.btn`, `.btn-secondary` and the single `:focus-visible` rule give the focus outline; Build adds no second focus rule.

Not adopted from the mockup (see Decisions): the separate page heading, back link, "N waiting · found with …" line and "Denied recipes are never suggested again" footer. The task keeps the queue as a section of the plan page and out-of-scope routes are not added.

### HTTP routes

No new routes, paths, methods, fields or status codes. `POST /plans/{id}/suggestions/find`, `POST /suggestions/{id}/approve` and `/deny` keep returning the `#plan-grid` partial, which now carries recomputed saving lines.

### Data model

None. No migration. Savings and chip membership are derived at render time from stored rows; nothing is persisted.

### Integration contracts

None. No Mealie or LLM call changes. No `FakeMealie` change.

## Approach

Compute everything in `PlanService.get` (the single view builder used by every render path) and keep the template dumb.

1. `services/planning.py`: extend `SuggestionView` with `saving_text: str = ""`, `shared_keys: frozenset[str] = frozenset()`, and `placement_label: str = ""` (empty when no target). In `PlanService.get`:
   - `states` is the `SlotState` list already built for `plan_insights`; reuse it.
   - `staples = self._settings.get().staples`; `plan_keys` = `union_keys(cooked states, recipe_keys, staple_set(staples))` (existing public domain helper from T027).
   - For each suggestion row: `delta = suggestion_saving(states, recipe_keys, staples, row.ingredients, Placement(row.placement), target_key)`; `saving_text = format_saving(delta)`; `shared_keys = frozenset(row.ingredients) & plan_keys`. Only pending rows need a saving, but computing for all rows is cheap and the template decides what to show.
   - `placement_label`: `"{%a %d %b} · {meal}"` for the target slot key, plus the target slot's recipe name when it is a swap, built in a small helper in the service (presentation text, no planning logic). The three sentences themselves live in the template.
2. `domain/insights.py` is not changed. If `suggestion_saving`'s signature does not fit the call (it takes `Sequence[SlotState]`, `Mapping`, staples, keys, `Placement`, `SlotKey | None`), adapt the call, not the function.
3. `templates/partials/plan_grid.html`: replace the suggestion `<li>` markup as in Design. No other part of the file changes.
4. `static/app.css`: replace the `.suggestions` and `.suggestions li` rules with the card rules; add `.pill-plain`, `.tag`, `.card-actions`, `.card-figures`, the state-dimming rule and the phone overrides. Remove the old flex rule so nothing double-applies.
5. `tests/acceptance/test_f17_suggestion_saving.py`: delete the four `@pytest.mark.skip(reason="pending: F17 suggestion saving")` lines. Nothing else in the file changes. If `tests/acceptance/acceptance.toml` tracks enabled files (T017 flipped entries there for AT-009 and AT-010), set the F17 entry to enabled in the same change.
6. `tests/integration/test_plan_discovery_routes.py` line 64: the existing assertion `doc.text("suggestion-ingredients") == "chicken, rice"` depends on the old comma-joined text and must become `"chicken rice"` (the design shows pills, not a comma list). This is the only existing assertion changed; it is an integration test, not an acceptance test, and the names stay all present.

Files affected: `src/mealie_manager/services/planning.py`, `src/mealie_manager/web/templates/partials/plan_grid.html`, `src/mealie_manager/web/static/app.css`, `tests/acceptance/test_f17_suggestion_saving.py`, `tests/integration/test_plan_discovery_routes.py`, one new integration test file (below), `factory/design/design.md` is not touched. The design standard's `data-testid` vocabulary gains `suggestion-placement` and `suggestion-saving` stays as listed; Build adds the new id to `.claude/skills/design-standard` only if the orchestrator permits it, otherwise it is noted in the build report.

Unchanged: `domain/`, `db/`, `clients/`, `services/suggestion.py`, routes, `forms.py`, `messages.py`, `base.html`.

## Slices

1. **View model.** Extend `SuggestionView` and fill the new fields in `PlanService.get`. Add the service-level integration tests (saving text for fill, swap, none, staples; recompute after approval). Run `uv run pytest tests/integration -k "plan or suggestion"`.
2. **Template.** Rewrite the suggestion `<li>` in `plan_grid.html` with the card markup, saving line, chips and pills, state text. Run `tests/acceptance/test_f06_*`, `test_f07_*`, `test_f09_*`, `test_f10_*` and `tests/integration/test_suggestion_routes.py` plus the one updated assertion.
3. **Enable AT-018.** Remove the four skip markers (and the manifest flip if there is one). Run `uv run pytest tests/acceptance/test_f17_suggestion_saving.py`.
4. **Styles.** Add the card, pill, tag, actions, state and phone rules to `app.css`; remove the old `.suggestions li` rule. Run `factory/validate lint` and the T026 `app.css` guard test (no hex, `rgb(`, `hsl(`, `--pico`, `prefers-color-scheme`; one `:focus-visible`).
5. **Visual pass.** At 1280px and 375px, light and dark, load a plan with three pending cards (fill, swap, extra option), then approve one and deny one, then find more; plus approved, auto-imported (allow-listed site) and denied cards, and a card without servings. Compare with `web-suggestions.png`. Check no horizontal scroll at 375px, 44px buttons on phones and the keyboard focus outline on Approve, Deny and Find more. Record viewport and mode in the build notes.
6. **Validate.** `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| Fill shows `+1 ingredient to buy` | `tests/acceptance/test_f17_suggestion_saving.py::test_f17_filling_an_empty_slot_with_one_new_ingredient` (enabled) |
| Swap shows `−2 ingredients to buy` with U+2212 | `test_f17_replacing_a_recipe_removes_two_ingredients` (enabled) |
| Extra option shows no change | `test_f17_extra_option_shows_no_change` (enabled) |
| Staples excluded | `test_f17_staples_do_not_count_towards_the_saving` (enabled) |
| Figures recompute on every `#plan-grid` render, after approve | new `tests/integration/test_suggestion_saving_routes.py::test_saving_recomputes_after_an_approval_fills_a_slot`: two suggestions, approve the first via `POST /suggestions/{id}/approve` and read the partial; the remaining card's `suggestion-saving` equals `format_saving` of the figure against the new plan (asserted as an explicit string). Also covers find-more and deny partials carrying the line |
| Non-pending cards show state, no saving, no forms | new test in the same file: after approve and deny, `suggestion-state` has the existing text, `suggestion-saving` is absent for those cards, `approve-<id>` and `deny-<id>` are absent |
| Chips for plan-shared names, pills for the rest, all names present, one element | new test: `suggestion-ingredients` text contains every ingredient name (collapsed whitespace, no commas); chips (found by `class` parsed only to count, via `bs4` select on `.chip` inside the testid element) equal the names the plan uses; staples render as pills. HTML structure is asserted through the testid element, not layout |
| Servings and no-servings variants | new test: `suggestion-servings` text `Serves 4` when servings is set; absent when not; `suggestion-saving` present either way |
| Placement line | new test: `suggestion-placement` text for fill (`Would fill`), swap (`Swap for`), none (`Shares ingredients`) |
| Existing ids and attributes unchanged | new test: each card has `data-status`, `data-placement`, `data-placement-kind`, `suggestion-url`, `suggestion-title` (href and `rel="noopener noreferrer"`), `suggestion-site`; `approve-<id>` and `deny-<id>` forms keep `hx-post`, `hx-target="#plan-grid"`, `hx-swap="outerHTML"` |
| Saving text is only produced by the domain | existing `tests/unit/test_insights.py` for `suggestion_saving` and `format_saving` (T027) stay green; no new domain code, so no new unit test. A grep-style assertion is not added |
| Updated old assertion | `tests/integration/test_plan_discovery_routes.py` (`chicken rice`) |
| AT-010, AT-011, AT-012, AT-013, F06 | existing `tests/acceptance/test_f06_*`, `test_f07_*`, `test_f09_*`, `test_f10_*` pass unchanged |
| Approve and deny browser flow | existing `tests/browser/test_suggestions.py` passes unchanged (clicks buttons by name `Approve` and `Deny`) |
| `app.css` token-only, one focus rule | existing T026 guard test |
| Layout matches mockup, 375px no overflow, 44px targets, dark mode | manual visual pass in slice 5, recorded in build notes; not automated because the standard limits browser tests to critical flows and T031 owns restyle browser checks |
| `factory/validate all` | run before finishing |

New integration tests use `logged_in_client`, `fake_mealie`, `fake_finder`, `FixedClock` and the acceptance helpers' `add_page`, `link_provider`, `post_plan`; HTML is read with `bs4`/`data-testid`, never CSS classes for assertions except to count chips inside the ingredients element (the chip/pill distinction has no testid; if QA objects, Build adds `data-shared="true"` to chips and asserts on that instead).

## Risks

- **Chip meaning.** The mockup shows chips for names shared with the plan, but the PRD change text for F5 only fixes the saving line. "Shared" is defined as the key being in the current plan's non-staple ingredients. After a swap, a name only the replaced recipe used still shows as a chip. Accepted; the saving line is authoritative.
- **Existing test coupled to comma text.** `test_plan_discovery_routes.py` asserts `chicken, rice`. The single assertion is updated and this is called out so QA does not read it as weakened.
- **"Approve and import" label.** The browser test uses a substring name match, so it still passes. If a test uses `exact=True`, keep the plain "Approve" label and record the mockup difference.
- **Saving shown only for pending cards.** After an approval, a card's saving would measure a plan that already includes it and read as zero or misleading, so it is hidden for non-pending cards.
- **Recomputation staleness.** Figures are computed per render against stored placement; a pending FILL card whose target slot was filled by the user (swap or choose) still computes as a fill. Placement logic is out of scope; the figure is still correct relative to the plan as it is.
- **`#plan-grid` grid rules.** `#plan-grid > *` sets grid-column and margin on direct children; the card grid is nested inside `#suggestions`, so it is not affected. Check `min-width: 0` so long URLs wrap (`overflow-wrap: anywhere` on the URL and title).
- **Long URLs and titles.** `suggestion-url` can be long; it must wrap inside the card at 375px.
- **Visual verification is manual.** There is no screenshot test; the build notes must record viewports and modes.

## Decisions

- Show the saving only for pending cards — an approved or denied card no longer represents a choice, and a figure computed against a plan that already includes it would mislead.
- Put the saving in its own `suggestion-saving` element beside `suggestion-servings` rather than in one combined `serves S · −N …` string — the AT reads the element text and expects the exact saving string, so the text cannot include `serves`; the visible line still reads like the mockup with the middle dot.
- Keep `suggestion-servings` text as `Serves N` — the task says to keep it exactly as is; the mockup's lowercase is a style difference only.
- Compute chip membership and the saving in `PlanService.get`, passing ready values to the template — ADR-010 forbids template logic for figures, and `get` already builds the `SlotState` list and `recipe_keys`.
- Chips mean "already used by the current plan (non-staple)"; all other names, including staples, are plain pills — matches the mockup and the design rule that saffron is for shared ingredients only.
- Render ingredient names without commas and update the one integration assertion that expected `chicken, rice` — pills have no separators in the mockup, and the AT and F06 tests only check that names are present.
- Rename the Approve button text to "Approve and import" — it matches the mockup and the browser test's substring match still finds it; a purely cosmetic label change with no new behaviour.
- Add `suggestion-placement` as a new test id for the "Would fill / Swap for / Shares ingredients" line — additive to the vocabulary, as the design standard allows; the line is static copy built from existing data, with no new behaviour.
- Do not add the mockup's standalone page header, back link, "N waiting" line or the denied-recipes footer — the task keeps the queue as a section of the plan page and rules out a separate page or route; the existing `h3` and `suggestion-status` remain.
- Do not change `domain/insights.py` — T027 delivered `suggestion_saving` and `format_saving`; this task only wires them in.
- Keep the "extra option" tag text as is and style it neutral (`--surface-sunk`) — the task names the tag but gives no colour, and saffron and beet are reserved by ADR-009.
