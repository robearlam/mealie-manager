# T029 Plan: New-plan form and settings restyle

Run: RUN-2026-12-01-T029-PLAN. Task: `factory/backlog/tasks/T029-new-plan-form-and-settings-restyle.md` (Epic E8, Milestone M3, depends on T026). Binding: ADR-009 (visual design system), `factory/design/design.md`, the design standard. Mockups: `factory/design/screens/new-plan.png` and `.html`, `settings.png` and `.html`.

## Goal

Give the new-plan form (`/`) and the settings page the designed look at desktop and phone width, in light and dark mode. The plan form gets option tiles for meals and leftovers, a three-field row, and the static "How plans are made" panel beside it. Settings becomes five sections, each a two-column block (a description, then a panel), with provider cards, site rule rows with Allow/Deny pills, and designed status and error states. This is markup and CSS only: field names, validation, messages, routes, `data-testid`s, element ids and HTMX attributes do not change.

## Acceptance Criteria

- [ ] `GET /` renders the form as in `new-plan.png`: heading and intro, a row of Start date, Days and People, Meals as three option tiles, Leftovers as three full-width option tiles with a hint, the primary "Make plan" button, and the "How plans are made" panel with its four fixed lines and a "Change planning settings" link to `/settings`. A checked tile has the 2px `--basil` border. The disabled "Next day's lunch" tile is muted (`--surface-sunk`, `--ink-muted`) and still `disabled` in the HTML when lunch is not chosen.
- [ ] After the `hx-get` change swap (tick or untick Lunch), the replaced `#plan-form` carries the same styling, and keyboard focus is still on the control that was changed (htmx restores focus by element id, so every control keeps its id).
- [ ] Validation errors (422 re-render, including the `error-start`, `error-days`, `error-people`, `error-meals`, `error-leftovers` ids) show in `--danger`, and the invalid control gets a `--danger` border. The `plan-status` message shows as a status message.
- [ ] `GET /settings` renders Mealie connection, AI providers, Planning, Sites and Denied URLs as `.sec` blocks (280px description column, panel column, stacked below 640px) with the layout, components and states of `settings.png`: connected and error `role="status"` messages, the masked key line (`••••` plus last four), the planning field error with a `--danger` border, provider cards with an Active pill and the active card outlined, allow and deny rows with pills, and the denied-URLs section.
- [ ] Every settings state has been looked at, not only the default: Mealie connected, invalid key, unreachable URL, no key saved and key saved; each provider valid, invalid and unlinked; planning with each field error and after a successful save; site list empty, with allow and deny rows, and with a domain error; denied URLs with count 0 (button disabled) and with a count.
- [ ] Both pages have no horizontal scroll at 375px, every button, input, select and option tile is at least 44px high at phone width, and dark mode follows the tokens with no fixed colour in `app.css`.
- [ ] Field names, validation messages, routes, `data-testid`s, element ids, button labels and HTMX attributes are unchanged (the diff of `templates/` shows only added wrapper elements, classes, static copy and reordering inside a form).
- [ ] AT-001, AT-002, AT-007, AT-009 and AT-014 still pass unchanged; `factory/validate all` passes.

PRD acceptance tests this task turns on: none (task says "None"). Guarded as regressions: AT-001 (F01 Mealie connection), AT-002 (F02 providers), AT-007 (F07 review, browser flow that saves Mealie and a provider through these forms), AT-009 (F09 site lists) and AT-014 (F13 designed look, including the `app.css` rules).

## Design

### UI

Structure and exact values come from `new-plan.html` and `settings.html`. Where the mockups use fixed colours they map to tokens (`--muted` is `--ink-muted`, `--sunk` is `--surface-sunk`, `#fff` is `--on-basil`). `design.md` gives the layout: forms max 560px, settings sections 280px description plus panel, phone stacks.

**New-plan page.** `plan_new.html`:

```
<h1>Plan your meals</h1>   (inside the left column)
<div class="plan-layout">
  <div class="plan-main">
    <p class="lede">Recipes come from your Mealie library. Plans favour recipes that share ingredients, so the shopping list stays short.</p>
    {% include "partials/plan_form.html" %}
  </div>
  <aside class="panel how-plans" aria-labelledby="how-heading">...</aside>
</div>
```

The h1 sits in the left column above the lede, as in the mockup (the aside starts level with the h1). Build may put the `h1` and lede inside `.plan-main` and make `.plan-layout` a flex-wrap row (`flex: 1 1 520px; max-width: 560px` for main, `flex: 1 1 320px; max-width: 400px; align-self: flex-start` for the aside; gap 48px as the mockup, built from `--space-8` plus `--space-4`, or a literal 48px recorded as structural). The lede and aside are static, outside the `#plan-form` partial, so the `hx-get` swap does not touch them.

The aside copy (fixed, from the mockup):
- h2 "How plans are made"
- "Fewest distinct ingredients to buy. Salt, pepper and oils don't count."
- "No recipe repeats within <span class="data">14 days</span> of when it was last cooked." The mockup shows 14 days literally. It is fixed copy by the task ("fixed copy, no behaviour"); see Decisions on why it says 14 and not the stored setting.
- "Recipes that serve more than you need fill the next day's lunch."
- "Web recipes are suggested, never invented. You approve each one."
- link "Change planning settings" to `/settings`.

`plan_form.html` keeps the `<section id="plan-form">`, the `<form ... data-testid="plan-form" hx-get="/" hx-trigger="change" hx-include="this" hx-target="#plan-form" hx-swap="outerHTML">`, every `id`, `name`, `type`, `min`, `max`, `value`, `checked`, `disabled` and `data-testid` as today. Markup changes:
- the three `<p>` wrappers become `<div class="field">`, and the three fields sit in `<div class="field-row">` (CSS grid, 3 equal columns at desktop, one column below 640px). A field in error gets `class="field has-error"`, and the control gets `aria-invalid="true"` and `aria-describedby="error-<field>-<n>"`. Keep `role="alert"` and `data-testid="error-<field>"` on the message; add an `id` to it for `aria-describedby`. (Wrapper class and ARIA additions only.)
- meals: `<fieldset class="choice-group">` with `<legend>`; the options wrapper `<div class="options options-3">` (3 columns, one column below 640px). Each `<label for="plan-meal-x" class="option">` keeps the checkbox inside it, as today, so `<label for>` and the nested input both stay valid, and the label text stays `{{ meal | capitalize }}`. Selected state is CSS only: `.option:has(input:checked)` gets a 2px-looking `--basil` border (1px border plus `box-shadow: inset 0 0 0 1px var(--basil)` as the mockup does). Disabled state: `.option:has(input:disabled)` is `--surface-sunk`, `--ink-muted`, `cursor: not-allowed`. The real `<input>` stays visible, 18px, `accent-color: var(--basil)`; no hiding, because Playwright and keyboard users use it.
- leftovers: same fieldset and `.option` labels in a single column (`.options` stacked, gap `--space-2`), then `<small class="hint">"Next day's lunch" needs lunch to be one of the meals.</small>` always shown (static, as in the mockup). Option labels keep today's text ("No leftovers", "Same meal the next day", "Next day's lunch").
- the actions row: `<div class="form-actions">` with the submit button. The mockup's "10 slots · about 5 recipes to cook" hint is not rendered (it needs a computation the page does not have, and the task rules out behaviour changes); see Decisions. The `plan-status` message stays after the button as a `role="status"` paragraph, and the block is `:empty`-safe.
- `fieldset` in `app.css` is a bordered box today (T026). For the two choice groups it is overridden with `.choice-group { border: 0; padding: 0; margin: 0 0 var(--space-6); }` and the legend gets `margin-bottom: var(--space-2)`; other fieldsets are untouched.
- Inputs: `app.css` already gives text, number, date, password, url, select and textarea 40px with `--line` borders. In `.field` they are 44px high on the plan form as in the mockup (`new-plan.html` uses 44px inputs and a 44px button). The settings mockup uses 40px. Build keeps one rule: 40px on desktop and 44px on phones, per `design.md` ("Height 40px, 44px on phones"), and records the 44px new-plan mockup difference as a visual note, not a defect. The "Make plan" button is the same 40px/44px primary button.
- Error control border: `.field.has-error input, .field.has-error select, .field.has-error textarea { border-color: var(--danger); }`. For the date input `[aria-invalid="true"]` is also enough; one selector (`[aria-invalid="true"]`) is used for all forms so no per-form logic is needed.

**Settings page.** `settings.html` renders `<h1>Settings</h1>` then the five partials, with no extra wrapper beyond the main column. Each partial's root `<section id="...">` becomes the grid block, since the HTMX `hx-target` replaces that section by id (`hx-swap="outerHTML"`), so the description column must live inside the section:

```
<section id="mealie-settings" class="sec" aria-labelledby="mealie-heading">
  <div class="sec-intro">
    <h2 id="mealie-heading">Mealie connection</h2>
    <p>Where your recipes live. The API key is stored encrypted and only its last four characters are shown.</p>
  </div>
  <div class="panel"> ...the form... </div>
</section>
```

`.sec`: `display: grid; grid-template-columns: minmax(0, 280px) minmax(0, 1fr); gap: var(--space-8); padding: var(--space-6)... 28px 0; border-top: 1px solid var(--line)` (the mockup's 28px is structural; use `--space-6` plus `--space-1` or a literal, build's choice). Below 640px: one column, gap `--space-4`. `.sec-intro h2` is 20px/26px 600 display, `.sec-intro p` is 14px `--ink-muted`. `.panel`: `--surface`, 1px `--line`, `--radius-md`, padding 20px (`--space-4` plus `--space-1`, or a literal), column flex with gap `--space-4`. The mockup panel has no shadow (lines, not shadows).

Sections and their static descriptions (fixed copy from the mockup; new text, no behaviour):
- Mealie connection (`#mealie-settings`): the description above. Panel: URL field, API key field (password, empty, `autocomplete="off"`), then the masked line `<p class="hint" data-testid="mealie-key-masked">Saved key: ••••abcd</p>` (unchanged text and testid), an actions row with Save (primary) and "Test connection" (`btn btn-secondary`), then `<p role="status" data-testid="mealie-status">`. The status is styled success or error. Today the status is a plain paragraph without a state attribute; the success and error look needs a state. See "State styling for status messages" below.
- AI providers (`#ai-providers`): description "Optional. Used only to find real recipes on the web. Planning from your library works without one." Panel: the `active-provider` line (`data-testid="active-provider"`) as an info line, the `providers-status` status and `error-provider` alert (unchanged), then one card per provider. A card is `<div class="provider" data-testid="provider-<name>">` (add `data-active="true"` when active, for the outlined card; the template already has `provider.active`). Card header row: `h3` name, hint line with the key mask paragraph (`provider-<name>-key-masked`, unchanged text), and the "Active" control. The existing active form's button text stays "Active" (disabled) or "Make active"; a disabled one is styled as the mockup's pill (`class="pill pill-active"` on that button, `--success-tint` on `--success`, 11px/600 uppercase, `--radius-pill`) so the label is not duplicated. The save form (API key, Model, Save, Test, status) stays one form, laid out as a compact panel under the header; Remove is a `btn btn-quiet`. Because the save form is a real form with inputs, the card is taller than the mockup's compact row; the card, header and outline match, the inputs sit under the header in a two-column grid (key, model) that stacks on phones.
- Planning (`#planning-settings`): description "How plans are built from your library." Panel: `.field-row` with two columns for No repeat and Web suggestions (stack on phones); hints are `<small>` in `--ink-muted` (existing "Weeks are entered as multiples of 7" stays, the field error replaces the look with `--danger` text and a `--danger` border); staples textarea in `--font-mono` 13px/20px (`textarea { font-family: var(--font-mono); }` in `#planning-settings` only, via a `.mono` class) with the "One per line" hint added as static copy; Save primary; the `planning-status` message.
- Sites (`#site-settings`): heading stays "Sites" (existing wording; see Decisions), description "Allowed sites import without review. Blocked sites are never suggested." Panel: first the list (`<ul class="rules">`, `li.rule` with `data-testid="site-rule-<domain>"` and `data-rule`, the domain in `--font-mono`, a `pill pill-allow` or `pill pill-deny` with the existing text "Always allow" or "Always deny", and the Remove form with a quiet button); the "No sites listed" paragraph is a hint; the `sites-status` message; then the add form (`Domain` input, `List` select, Save) in a wrapped row, with the domain field taking the free width (`flex: 1 1 240px`).
- Denied URLs (`#denied-urls`): description "URLs you denied are never suggested again." Panel: the `denied-urls-count` line, the form with the `btn btn-secondary` "Clear denied URLs" (disabled at 0, 0.5 opacity), and the `denied-urls-status`.

The page's `h2` headings keep their text. `aria-labelledby` is added to each `section`. Heading ids (`mealie-heading` and so on) are new and unique.

**State styling for status messages.** The status elements are `role="status"` with `data-testid="<section>-status"`; the message text is the PRD's. Success versus error is not stored in the template context today. Options considered and chosen: `app.css` already styles `[role="status"]` as the info look and `[role="status"][data-status="success"]` as success. Build adds `data-status` to each status element where the service result already says which it is: check `routes/settings.py` and the section view-models for a success flag; if one exists (for example `ok`), render `data-status="success"` or `"error"`. If none exists, the view-model gets a derived boolean in `routes/settings.py` (set by the same branch that picks the message), never by matching message text. Error status uses `--danger` on `--danger-tint` (`[role="status"][data-status="error"]`), which T026 did not define, so it is added to `app.css`. This is presentation of existing state, not a change to messages, and it is listed under Risks.

**Pills and rows (new component classes in `app.css`):** `.pill` (11px/16px 600, uppercase, 0.06em tracking, padding 2px 8px, `--radius-pill`), `.pill-allow` (`--success-tint`, `--success`), `.pill-deny` (`--danger-tint`, `--danger`), `.pill-active` as `.pill-allow`; `.rule` (flex row, gap `--space-3`, padding 10px 12px, 1px `--line`, `--radius-sm`, mono 13px); `.provider` (1px `--line`, `--radius-sm`, padding `--space-3`; `[data-active="true"]` gets the `--basil` border with `box-shadow: inset 0 0 0 1px var(--basil)`). Colour meaning is kept: allow and active use `--success`, deny uses `--danger`, saffron and beet are not used.

**Phone (below 640px).** One column everywhere: `.field-row`, `.options-3`, `.plan-layout`, `.sec` and the provider key/model grid stack. Buttons and inputs go to 44px (already in T026's media rule; the new `.option` tiles get `min-height: 44px` at all widths, as the mockup shows 44px tiles). Pills and quiet text buttons (Remove, Test) get a 44px tap height at phone width. `body > main` padding is 16px (T026). Buttons in an actions row wrap, and the form actions stack full width where a row of two buttons is wider than 375px minus padding. No fixed widths wider than the viewport: `max-width: 560px` is used only with `width: 100%`.

**Dark mode.** Nothing in `app.css` beyond token variables. Check once that pills, status backgrounds, the `.option` selected border (`--basil`, which is lighter in dark) and disabled tiles stay readable.

**Slot where `data-testid` or HTMX is touched.** `plan-form`, `error-*`, `plan-status`, `mealie-form`, `mealie-status`, `mealie-key-masked`, `error-base_url`, `error-api_key`, `active-provider`, `providers-status`, `error-provider`, `provider-<name>`, `provider-<name>-form`, `provider-<name>-status`, `provider-<name>-key-masked`, `planning-form`, `planning-status`, `error-no_repeat_days`, `error-suggestion_count`, `site-form`, `error-domain`, `error-rule`, `sites-status`, `site-rule-<domain>`, `denied-urls-count`, `denied-urls-form`, `denied-urls-status` all remain on the same element types and carry their `data-*` attributes. All `hx-*` attributes and the section ids `plan-form`, `mealie-settings`, `ai-providers`, `planning-settings`, `site-settings`, `denied-urls` stay on the same elements.

### HTTP routes

No new routes, no changed paths, methods, form fields or status codes. `GET /` and `GET /settings` render the same partials. The only possible Python change is in `web/routes/settings.py` (and the section view-model it builds): adding a status-state flag if one does not already exist (see "State styling for status messages"). Nothing about `PlanForm` or `forms.py` changes.

### Data model

None. No migration.

### Integration contracts

None. No Mealie or LLM call changes.

## Approach

CSS and templates only, on the T026 base. Reuse T026's `app.css` rules (buttons, fields, status, focus, phone rules) and add components for the new layout. No new dependency, no JavaScript. Selected option tiles use CSS `:has()`, so no script is needed; the selected state follows the real input, including after an HTMX swap and after a browser form restore. `:has()` is supported by all current browsers (the project has no older-browser requirement in the PRD).

Files affected:
- `src/mealie_manager/web/static/app.css`: add `.lede`, `.plan-layout`, `.plan-main`, `.panel`, `.how-plans`, `.field-row`, `.options`, `.option`, `.choice-group`, `.form-actions`, `.hint`, `.sec`, `.sec-intro`, `.provider`, `.rules`, `.rule`, `.pill*`, `.mono`, `[role="status"][data-status="error"]`, `[aria-invalid="true"]`, and the phone overrides. Keep exactly one `:focus-visible` rule and no fixed colours, no `--pico`, no `prefers-color-scheme` (the T026 guard test checks this).
- `templates/pages/plan_new.html`, `templates/partials/plan_form.html`.
- `templates/pages/settings.html`, `templates/partials/mealie_settings.html`, `ai_providers.html`, `provider_section.html`, `planning_settings.html`, `site_settings.html`, `denied_urls.html`.
- `src/mealie_manager/web/routes/settings.py` (and the `services/settings.py` view-model only if it already holds the status): a `status_ok`-style flag, only if needed. Build reads the file first; if the template can already tell success from error, no Python changes.
- Tests: new integration tests described below. No acceptance test file changes.
- Unchanged: `forms.py`, `messages.py`, `base.html`, all `services/`, `domain/`, `db/`, `clients/`.

The partials stay shared between the full page and the HTMX path (`partials/*.html` are included by the page and returned alone by the HTMX routes), so both render the same markup and the same styling.

## Slices

1. **Components in `app.css`.** Add the component classes and phone rules listed above (panel, field row, option tile, hint, pill, rule, provider, `.sec`, error and `aria-invalid` states, error status). No template change yet; run `factory/validate lint` and the T026 `app.css` guard test.
2. **Plan form and page.** Rewrite `plan_form.html` and `plan_new.html` (field row, option tiles, hint, actions row, `aria-invalid`, aside). Run the plan route and acceptance tests (AT-003-related `tests/acceptance/test_f03_*`, `tests/integration/test_plan_routes.py`, `tests/unit/test_forms.py`).
3. **Settings sections.** Rewrite the six settings templates into `.sec` blocks with descriptions and panels; add the status-state flag in `routes/settings.py` if needed. Run the settings integration and acceptance tests (AT-001, AT-002, AT-009).
4. **New tests.** Add the integration tests in the Test Plan (structure, ids and test ids unchanged, swapped partial markup, status state attribute).
5. **Visual pass.** At 1280px and 375px, light and dark, load `/` (default, with errors for each field, with Lunch unticked so the next-day option is disabled, after an `hx-get` swap with the keyboard) and `/settings` in each state listed under Acceptance Criteria; compare with the PNGs; check there is no horizontal scroll at 375px and 44px targets at phone width; record viewport and mode in the build notes. Fix anything that falls back to a browser default.
6. **Validate.** `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| Plan form structure and layout classes present, ids and test ids unchanged | new `tests/integration/test_plan_routes.py::test_plan_form_keeps_ids_names_and_test_ids` (bs4: `plan-start`, `plan-days`, `plan-people`, `plan-meal-*`, `plan-leftovers-*`, `name=` values, `data-testid="plan-form"`, hx attributes `hx-get="/"`, `hx-trigger="change"`, `hx-target="#plan-form"`, `hx-swap="outerHTML"`) |
| Static panel present on the page, not in the swapped partial | new test: `GET /` contains "How plans are made" and the four fixed lines; the same request with `hx-request: true` returns the form partial without them |
| Disabled next-day-lunch still disabled without lunch | existing `tests/acceptance/test_f03_plan_configuration.py::test_f03_next_day_lunch_is_disabled_without_lunch` (must pass unchanged); new test that the swapped partial for `meals=dinner` has `plan-leftovers-next_day_lunch` disabled and for `meals=lunch` does not |
| Errors show and keep test ids | existing `test_plan_routes.py` 422 tests (unchanged); new test: invalid submit has `aria-invalid="true"` on the control and `error-<field>` with the PRD message |
| Settings sections keep ids, test ids and hx attributes | new `tests/integration/test_settings_routes.py::test_settings_sections_keep_ids_and_test_ids` over the six section ids and every test id listed in Design; one assertion per section id and per `hx-target` |
| Section partials render alone with the description and panel | new test: each HTMX settings POST response root is the `<section class="sec">` with its id |
| Secret display unchanged | existing `tests/acceptance/test_f02_llm_providers.py::test_f02_saved_key_is_masked`, `test_f01_*` (must pass unchanged); new assertion that password inputs have empty `value` and masked text is `••••` plus four characters |
| Status state attribute | new test: a successful Mealie test renders `data-status="success"` and an invalid key renders `data-status="error"` on `mealie-status`; same for planning save |
| Allow and deny rows | existing `tests/acceptance/test_f09_*` (AT-009) unchanged; new assertion that each rule row has `data-rule` and the pill text "Always allow" or "Always deny" |
| `app.css` token-only, one focus rule | existing T026 guard test (no `#hex`, `rgb(`, `hsl(`, `--pico`, `prefers-color-scheme`; exactly one `:focus-visible`) must pass |
| AT-001, AT-002, AT-007, AT-009, AT-014 | run unchanged: `tests/acceptance/test_f01_*`, `test_f02_*`, `test_f07_*`, `test_f09_*`, `test_f13_designed_look.py`, and `tests/browser/*` (the browser flows click "Save" in `mealie-form`, "Make active", "Make plan" by role and name, so the labels and the real inputs stay) |
| No horizontal scroll at 375px, 44px targets, dark mode, HTMX swap keeps focus | manual visual pass in slice 5 (recorded in build notes with viewport and mode); not automated, the standard keeps browser tests to critical flows |
| `factory/validate all` | run before finishing |

HTML assertions use `data-testid` and element attributes, never CSS classes (testing standard); the new tests assert ids, names, test ids and attributes, not the new class names.

## Risks

- **Selected tile relies on `:has()`.** If a browser lacks it the tile loses only its highlight; the checkbox or radio is still visible and works. Accepted.
- **HTMX swap and focus.** `hx-swap="outerHTML"` replaces the whole `#plan-form`; htmx restores focus by element id, so every control must keep its id (stated in the criteria; checked in the visual pass with the keyboard). If focus is lost, the fix is `hx-swap="outerHTML focus-scroll:false"`-style options, which is a change to HTMX attributes and would need an escalation instead of a silent edit.
- **Status state may not exist in the view-models.** If the sections do not carry a success flag, Build adds one in `routes/settings.py`; that is a small Python change outside "templates only" and must not alter messages or status codes. The unit and integration tests above cover it.
- **Provider card is richer than the mockup's row.** The mockup shows a compact row, but each provider needs its key and model inputs, Save, Test, Make active and Remove. The card keeps the mockup's look (outline, pill, name and hint) and adds the inputs below. Review compares the header, not the whole card height.
- **Mockup differences in copy** ("People eating", "Don't use leftovers", "Always block", "Recipe sites", the slots hint). Not adopted, because the existing wording is tested or PRD-fixed (see Decisions); QA should not count these as drift.
- **Browser tests locate controls by role and name.** Wrapping inputs in labels and renaming nothing keeps them working; if the pill-styled "Active" button changes the accessible name, `test_suggestions.py` fails. The button text is unchanged.
- **Phone tap targets for text-only buttons** (Remove, Test) need explicit 44px height; missed in the T026 media rule, which covers only `button, .btn`. They are `button`s, so they are covered; check `.pill` buttons.
- **Disabled tile contrast** in dark mode (`--ink-muted` on `--surface-sunk`); checked once.

## Decisions

- Keep the existing labels and headings ("People", "No leftovers", "Always deny", "Sites", "Denied URLs") rather than the mockup's wording ("People eating", "Don't use leftovers", "Always block", "Recipe sites") — the task forbids message changes, "Always deny" is PRD wording, and tests and browser flows locate controls by those labels.
- Adopt the mockup's h1 "Plan your meals" and the intro line as static copy outside `#plan-form` — it is new fixed text with no behaviour, and no test reads the h1; the swapped form partial stays free of it.
- Do not render the mockup's "10 slots · about 5 recipes to cook" hint — it needs a calculation (and the "about 5 recipes" figure is planner logic) that the task's "no behaviour" scope and ADR-010 (figures come from `domain/insights.py`) rule out here.
- The "How plans are made" panel says "14 days" as in the mockup, as fixed copy — the task says "fixed copy, no behaviour"; a live value would need the stored setting in the plan route, which is a behaviour change.
- Add static description paragraphs and a "One per line" hint on settings from the mockup — they are new fixed copy needed to match the design, with no behaviour.
- Selected option tiles are CSS-only through `:has(input:checked)` and the real inputs stay visible — no JavaScript is allowed beyond HTMX config, and hidden inputs would break keyboard use and Playwright.
- Each settings section partial's root `<section id=...>` becomes the two-column `.sec` grid — the HTMX swap target is that section by id, so the layout must live inside it for the swapped markup to match the full page.
- The disabled "Active" button on a linked provider becomes the mockup's Active pill by class, and the label stays "Active" — keeps one control and its accessible name, and avoids repeating the text.
- Status success and error states are driven by a `data-status` attribute set from existing state, never by matching message text — messages are exact PRD wording and tests assert them; if no flag exists one is derived where the message is chosen.
- Heights follow `design.md` (40px, 44px on phones) rather than the new-plan mockup's 44px inputs — one rule across both pages, and the phone target is met.
- The aside and intro are outside the `#plan-form` partial — keeps the HTMX swap small and the static copy out of the swapped markup.
- Structural literals the tokens lack (28px section padding, 20px panel padding, 48px layout gap, 18px control size, 11px pill type) may be used in `app.css` — same rule as T026: colours, radii and the 4px spacing scale use tokens, other dimensions are literals taken from the mockups.
