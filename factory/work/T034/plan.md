# T034 Plan: Settings cards and input retention

Run: RUN-2026-12-01-T034-PLAN. Task: `factory/backlog/tasks/T034-settings-cards-and-input-retention.md` (Epic E10, Milestone M4, depends on T033). Binding: ADR-013 (cards, kept input, confirmed Remove), ADR-011 (one provider, chosen model), ADR-008 (HTMX settings), the coding, testing and design standards, PRD 003 C1, C2 and C3.

## Goal

A saved Mealie connection and a linked AI provider show as summary cards (name or URL, `••••` plus last 4, and Remove). Remove first shows a prompt ("Remove this Mealie connection?" / "Remove <Provider>?") with Remove and Cancel, and changes nothing until confirmed. With nothing saved the sections show a form: the Mealie URL and key form, and one "Add AI provider" form with a provider picker (no model field, no second provider while one is linked). The HTMX Test response (Mealie and provider) replaces only the status wrapper, so typed values stay in the browser and the key is never rendered. T033's `provider-picker` bridge on the providers panel is replaced by the real picker.

## Acceptance Criteria

PRD acceptance tests turned on: AT-019 (`tests/acceptance/test_f18_input_retention.py`, 5 tests), AT-020 (`test_f19_mealie_card.py`, 5), AT-021 (`test_f20_single_provider.py`, 5): only the `@pytest.mark.skip` lines removed, assertions untouched, and `enabled = true` for AT-019, AT-020 and AT-021 in `factory/backlog/acceptance.toml`. AT-001 and AT-009 (unchanged tests in `test_f01_*`, `test_f02_*`), AT-022 and the other enabled acceptance tests keep passing.

- [ ] Mealie saved (URL and a readable key): `mealie-card` holds `mealie-url` (the URL), `mealie-key-mask` (exactly `••••` + last 4), `mealie-remove`, a "Test connection" button and `mealie-status`; there is no `base_url` or `api_key` input in the section, and the key is in no response body.
- [ ] Mealie not saved, or the stored key unreadable: the form renders (`mealie-form`, inputs `base_url` and `api_key` with `type=password`, always empty value). A rejected key or an unreachable URL on Save keeps the form and stores nothing.
- [ ] `GET /settings/mealie` returns the card (or the form when nothing is saved). `GET /settings/mealie/remove` returns the section with `mealie-remove-prompt` ("Remove this Mealie connection?"), `mealie-remove-confirm` and `mealie-remove-cancel`, and writes nothing. Cancel is `GET /settings/mealie`. `POST /settings/mealie/delete` clears the saved URL and key (nothing else), returns 200 with the empty form, and plan generation then gives `Connect Mealie in Settings first` and creates no plan. Stored plans and suggestions are unchanged.
- [ ] `POST /settings/mealie/test` with no `base_url` and no `api_key` tests the saved connection (no 422 when one is saved); with nothing saved it still gives the existing 422 `Enter the Mealie URL`.
- [ ] HTMX `POST /settings/mealie/test` (header `HX-Request: true`) returns only the status wrapper `<p id="mealie-test-result" role="status" data-testid="mealie-status">`: no `<input`, no `<form`, no `<html`, no key. Success reads `Connected — Mealie vX, N recipes`; 401 and unreachable keep their existing messages (200); a validation failure is a 422 whose wrapper holds the message in the error state. The non-HTMX Test still re-renders the whole page (URL echoed, key empty, `error-<field>` as now).
- [ ] No provider linked: `provider-picker` (a `<select name="provider">` with Anthropic, OpenAI, Google Gemini) sits in the add form with `api_key` (`type=password`, empty), Save and Test. No `model`, `chosen_model` or `active` input or select, no "Make active", no `active-provider`, no `provider-card`. The form posts to `/settings/providers/<selected>` and `/settings/providers/<selected>/test`.
- [ ] Provider linked and key readable: `provider-card` with `provider-name` (exactly the display name, for example `Anthropic`), `provider-key-mask` (exactly `••••1234`), `provider-model` (the chosen model alone, when present), `provider-remove`, and `provider-<name>-status`; no `provider-picker`, no add form. A post to link another provider returns 422 with `error-provider` (`Remove Anthropic before linking another provider`) and changes nothing.
- [ ] `GET /settings/providers` returns the card (or the add form with the provider from `?provider=` preselected). `GET /settings/providers/<provider>/remove` returns `provider-remove-prompt` (`Remove Anthropic?`), `provider-remove-confirm`, `provider-remove-cancel`, and writes nothing; unknown provider 404. Confirm is the existing `POST /settings/providers/<provider>/delete`, which returns the add form with `providers-status` `Removed`; the plan page then shows `ai-disabled-notice`. Classification cache rows are kept.
- [ ] HTMX `POST /settings/providers/<p>/test` returns only the provider result wrapper (`provider-<p>-status`, reading exactly `Valid` on success, and `provider-model` holding the picked model): no `<input`, no `<form`, no key. A rejected key reads `Anthropic rejected the API key`. A missing key in an HTMX Test gives the wrapper with `Enter the API key` and status 422.
- [ ] Cancel on both prompts changes nothing (integration tests compare database rows and rendered card before and after). Each new route has an integration test for success and for the unauthenticated redirect (303 to `/login` or `/setup`).
- [ ] The settings screen keeps the mockup's section layout (`.sec` two-column on desktop, one column below 640 px; panel; token colours, spacing and radii; dark mode through tokens), with cards and prompts built from existing components. Touch targets are at least 44 px on phones. No colour, size or radius literal in `app.css`.
- [ ] `factory/validate all` passes.

## Design

Only UI and the HTTP route surface change. There is no data-model or integration-contract change.

**UI (mockup `factory/design/screens/settings.png`, `settings.html`).** The mockup shows the pre-increment forms and provider rows, with no card, so the cards are composed from existing parts: the `.sec` grid with `.sec-intro`, the `.panel`, `.field`, `.btn`, `.btn-secondary`, `.btn-quiet`, `.hint`, `[role="status"]` and the tokens. The Mealie and AI sections stay `<section id="mealie-settings" class="sec">` and `<section id="ai-providers" class="sec">`, and every HTMX response for them starts with that `<section>` (an existing test asserts it).

Summary card, new component classes in `app.css`, tokens only:

- `.summary-card` (flex row, wraps; `--surface`, `1px --line` border, `--radius-sm`, `--space-3` padding) with `.summary-main` (title line: the URL in `--font-mono`, or the provider name in `--font-body` semibold; below it a `.hint` line holding `Key ••••wxyz`, and for providers `Model: <span data-testid="provider-model">…</span>`) and `.summary-actions` (the Test connection button for Mealie, and Remove as `btn btn-quiet`).
- `.confirm-prompt` for the Remove prompt: same box, `1px --danger` border, `--danger-tint` background, a `<p>` with the question and two buttons (Remove is `btn`, Cancel is `btn btn-secondary`). Colours only through `--danger` and `--danger-tint`.
- Below 640 px `.summary-card` stacks and `.summary-actions` buttons go full width at `min-height: 44px`, as `.actions` already does. Anchors with `btn` get `text-decoration: none`.
- The old `.provider`, `.provider-head`, `.provider-grid` and `.provider[data-active]` rules (unused after this task) are removed.

Mealie section (`partials/mealie_settings.html`), three states chosen by `mealie.saved` (a URL and a readable key are stored) and `mealie.confirm_remove`:

1. Form (not saved, or key unreadable): as now (`mealie-form`, `#mealie-base-url`, `#mealie-api-key`, Save, Test connection) minus the "Saved key" hint. Save keeps `hx-post="/settings/mealie" hx-target="#mealie-settings" hx-swap="outerHTML"`. The Test button has `hx-post="/settings/mealie/test" hx-target="#mealie-test-result" hx-swap="outerHTML"`; htmx includes the enclosing form's fields, so the typed values travel and stay on screen. The status line is the shared partial below.
2. Card: `mealie-card` with `mealie-url`, `mealie-key-mask` (the view's `masked_key`, which is already `••••` plus last 4), `mealie-remove` (`<a class="btn btn-quiet" href="/settings/mealie/remove" hx-get="/settings/mealie/remove" hx-target="#mealie-settings" hx-swap="outerHTML">Remove</a>`, working without JavaScript as a link to the full page), and the Test connection button inside an empty `<form method="post" action="/settings/mealie/test">` with `hx-post` and `hx-target="#mealie-test-result"`. The status wrapper sits in the card.
3. Prompt: `mealie-remove-prompt` (`Remove this Mealie connection?`), `mealie-remove-confirm` (a `<form method="post" action="/settings/mealie/delete" hx-post="/settings/mealie/delete" hx-target="#mealie-settings" hx-swap="outerHTML">` with a submit button `Remove`) and `mealie-remove-cancel` (`<a class="btn btn-secondary" href="/settings" hx-get="/settings/mealie" hx-target="#mealie-settings" hx-swap="outerHTML">Cancel</a>`).

New `partials/mealie_status.html`, the one status element used in every state, and the whole body of an HTMX Test response: `<p id="mealie-test-result" role="status" data-testid="mealie-status" data-status="success|error">{{ mealie.status }}</p>` (the `data-status` attribute only when a state is set, as now).

AI section (`partials/ai_providers.html`), states chosen by `providers.card` (a linked provider with a readable key), `providers.confirm_remove`:

1. Add form (nothing linked, or the linked key is unreadable): `provider-<selected>-form` (test id kept so existing browser tests work), heading "Add AI provider", a `.field` with label "Provider" and `<select name="provider" data-testid="provider-picker" hx-get="/settings/providers" hx-trigger="change" hx-target="#ai-providers" hx-swap="outerHTML">` (options in registry order, `selected` marks `providers.selected`), a `.field` with the key input (`id="provider-<selected>-api-key"`, `name="api_key"`, `type="password"`, `autocomplete="off"`, `value=""`, `error-api_key` when set), and Save and Test buttons. The form action and the buttons' `hx-post`/`formaction` use `/settings/providers/<selected>` and `/settings/providers/<selected>/test`. Test has `hx-target="#provider-test-result" hx-swap="outerHTML"`. Choosing another provider re-renders the form for that provider via `GET /settings/providers?provider=<name>` (the typed key is lost on that swap, by design: it is the only way to re-point the form without script). `providers.selected` is the acted-on provider, else the `provider` query value when it is registered, else the linked one (unreadable key), else the first registry provider. If the stored key is unreadable the status line shows `STORED_KEY_UNREADABLE`.
2. Card: `provider-card` with `provider-name` (display name only), `provider-key-mask`, `Model: <span data-testid="provider-model">` (omitted when `chosen_model` is NULL, with the existing plain hint `MODEL_PICKED_LATER` instead), `provider-remove` (anchor like the Mealie one, `href="/settings/providers/<name>/remove"`, `hx-get`, `hx-target="#ai-providers"`), and a status line `provider-<name>-status` (`Key saved` initially, or the acted result). No form and no picker.
3. Prompt: `provider-remove-prompt` (`Remove <Display>?`), `provider-remove-confirm` (form posting to the existing `/settings/providers/<name>/delete`, `hx-target="#ai-providers"`), `provider-remove-cancel` (anchor with `hx-get="/settings/providers"`).

The `providers-status` line (`Removed`, from delete) and the `error-provider` alert stay at the top of the panel in every state.

New `partials/provider_status.html`, the whole body of an HTMX provider Test response and the status block of the add form: `<div id="provider-test-result">` holding `<p role="status" data-testid="provider-<name>-status" data-status=…>` and, when a model was picked, `<p class="hint">Model: <span data-testid="provider-model">…</span></p>`. The wrapper `div` is present (possibly with an empty status) in the form so there is always a swap target. Status text is unchanged: exactly `Valid`, `Saved`, or the failure message.

**HTTP routes (all HTML, guarded; added to `web/routes/settings.py`).**

| Route | Behaviour |
|---|---|
| `GET /settings/mealie` | section partial (HTMX) or full page: card, or form when nothing readable is saved |
| `GET /settings/mealie/remove` | same section with `confirm_remove` (card replaced by prompt); form when nothing is saved; writes nothing |
| `POST /settings/mealie/delete` | `MealieSettingsService.delete()`, then the form with status `Mealie connection removed` (success state); 200; idempotent |
| `POST /settings/mealie/test` | blank URL and blank key with a saved URL means test the saved connection. HTMX: only `mealie_status.html` (200, or 422 for a validation failure with the message in error state). Non-HTMX: unchanged full page |
| `GET /settings/providers` | the AI section: card, or add form with `?provider=` preselected (unknown value ignored) |
| `GET /settings/providers/{provider}/remove` | prompt for the linked provider; the add form when `{provider}` is not the linked one; 404 for an unregistered name; writes nothing |
| `POST /settings/providers/{provider}/test` | HTMX: only `provider_status.html` (200 results, 422 for a missing key). Non-HTMX: unchanged full page |
| `POST /settings/providers/{provider}` and `/delete` | unchanged contracts; the section they render is now card or form |

`_render_section` keeps choosing partial (HTMX) or full page. Static `GET /settings/providers` and `/settings/mealie` do not clash with the `{provider}` routes (a different method or path depth).

**Data.** No schema change. `SettingsRepository.clear_mealie_connection()` sets `mealie_base_url` and `mealie_api_key_enc` to NULL.

## Approach

Keep the layering: handlers parse the form, make one service call, and render. The only new logic is presentation state and one service method.

Files affected:

- `src/mealie_manager/db/repositories.py`: `SettingsRepository.clear_mealie_connection()`.
- `src/mealie_manager/services/settings.py`: `MealieSettingsService.delete()` (clear, commit). `view()` gains no field; "saved" is `base_url and masked_key` in the route context.
- `src/mealie_manager/messages.py`: `MEALIE_REMOVED = "Mealie connection removed"`, `REMOVE_MEALIE_PROMPT = "Remove this Mealie connection?"`, `REMOVE_PROVIDER_PROMPT = "Remove {name}?"` (PRD wording, asserted by tests).
- `src/mealie_manager/web/routes/settings.py`: `_settings_context` gains `confirm_mealie_remove`, `confirm_provider_remove`, `selected_provider`; `mealie` gains `saved` and `confirm_remove`; `providers` becomes `{status, errors, card, form, options, selected, confirm_remove}` (the old `entries` list goes). Add the four GET routes and `delete_mealie`. `_handle`/`check_mealie_connection` substitute the saved URL for a bodyless test and return the wrapper-only partials for HTMX Test. `check_provider_key` and `_provider_response` return `provider_status.html` for HTMX Test, and the full section otherwise. `_provider_entry` is kept for the card and form status, and loses the `linked`/`entries` loop.
- `src/mealie_manager/web/templates/partials/`: rewrite `mealie_settings.html` and `ai_providers.html`; add `mealie_status.html`, `provider_status.html`, `provider_card.html`, `provider_add_form.html`, `provider_remove_prompt.html`; delete `provider_section.html` (T033's bridge `data-testid="provider-picker"` on the panel goes with it). `pages/settings.html` is unchanged.
- `src/mealie_manager/web/static/app.css`: the card and prompt classes, mobile rules, removal of dead `.provider*` rules.
- `factory/backlog/acceptance.toml`: `enabled = true` for AT-019, AT-020, AT-021.
- Tests: the three acceptance files (remove skips), `tests/integration/test_settings_routes.py`, `tests/integration/test_provider_routes.py`, one-line change in `tests/browser/test_suggestions.py` (`provider-anthropic-key-masked` becomes `provider-key-mask`), and a new `tests/integration/test_settings_cards.py` for the new routes.

Mealie unreadable-key and unsaved states both render the form, so the "enter it again" flow of the existing `test_changed_secret_key_...` test keeps working (Save replaces the key; the page then shows the card with `Connection saved`). The same rule applies to a linked provider with an unreadable key: the add form shows, preselected to that provider, and a re-save of that provider is allowed by the T032 service.

No new dependency. `FakeMealie` and `MealieClient` are untouched (no new Mealie endpoint).

## Slices

1. **Service and repository.** `SettingsRepository.clear_mealie_connection`, `MealieSettingsService.delete`, the three messages. Integration tests in `test_settings_service.py` (delete clears URL and key only, leaves plans and suggestions, is idempotent, `connection()` is None after).
2. **Status partials and kept input.** `mealie_status.html` and `provider_status.html`; the HTMX Test branches in `_handle`, `check_mealie_connection`, `_provider_response`, and the bodyless Mealie test. Enable `test_f18_*` (AT-019). At this point the existing forms still render, so run the settings tests to confirm nothing else moved.
3. **Mealie card, prompt, routes.** Rewrite `mealie_settings.html`; routes `GET /settings/mealie`, `GET /settings/mealie/remove`, `POST /settings/mealie/delete`; context flags. Enable `test_f19_*` (AT-020). Update the Mealie integration tests.
4. **AI section.** Add form with picker, card, prompt, `GET /settings/providers`, `GET /settings/providers/{provider}/remove`, context rewrite, delete of `provider_section.html`. Enable `test_f20_*` (AT-021). Update `test_provider_routes.py` and the browser test line.
5. **CSS.** Card, prompt and mobile rules; remove dead `.provider*` rules; check light, dark and a 375 px width by eye against the mockup's sections and in a Playwright screenshot run by hand.
6. **Finish.** Flip `enabled` in `acceptance.toml`; `grep -rn "key-masked\|provider_section\|provider-grid\|entries" src tests` to confirm no stale references; `factory/validate all`.

## Test Plan

| Criterion | Proof |
|---|---|
| AT-019 | `test_f18_input_retention.py`, 5 tests enabled: wrapper-only HTMX responses for Mealie (success, 401, unreachable) and provider (Valid, rejected), no key in any body, Save after Test shows `••••wxyz` and no key |
| AT-020 | `test_f19_mealie_card.py`, 5 tests enabled: card fields, no `base_url` input, prompt and Cancel, confirmed remove gives the empty form, plan pages say `Connect Mealie in Settings first`, invalid key keeps the form |
| AT-021 | `test_f20_single_provider.py`, 5 tests enabled: picker, no model/active field, card with `••••1234`, second provider refused, prompt and Cancel, confirmed remove restores picker and `ai-disabled-notice`, Gemini is the provider used |
| AT-001, AT-009, AT-022 unchanged | `test_f01_*`, `test_f02_*`, `test_f21_*` run without edits (these read `mealie-status`, `provider-<name>-status`, `provider-model`, `provider-picker`) |
| Mealie card/form states | `test_settings_cards.py`: not saved renders the form; saved renders the card with no `<input`; unreadable stored key (second app with a different secret) renders the form with the unreadable message; the card never holds the key |
| Cancel changes nothing | `test_settings_cards.py`: snapshot `app_settings` Mealie columns, the `llm_providers` rows and the plan count; GET remove, GET cancel; compare the rows and the card HTML before and after, for both Mealie and the provider |
| Remove keeps plans | `test_settings_cards.py`: create a plan and a suggestion, `POST /settings/mealie/delete`, assert they still exist; the provider delete keeps `recipe_classifications` and `ingredient_classifications` rows |
| Bodyless Mealie test | `test_settings_routes.py`: with a saved connection, `POST /settings/mealie/test` with no data (non-HTMX and HTMX) is 200 `Connected …`; with nothing saved it is the existing 422 |
| HTMX Test responses | `test_settings_routes.py`, `test_provider_routes.py`: body starts with the wrapper element, has no `<input`, `<form` or `<html`, 422 for missing key/URL carries the message in the wrapper, and a non-HTMX Test still returns the full page |
| Provider routes | `test_provider_routes.py`: `GET /settings/providers` card and form (with `?provider=gemini` preselected, `?provider=nope` falls back), `GET .../remove` for linked, unlinked and unknown (404), delete returns the form and `Removed`, a stray `model` field is still ignored, one picker option per registry provider |
| Unauthenticated redirect | `test_settings_cards.py`: guest GET and POST on `/settings/mealie`, `/settings/mealie/remove`, `/settings/mealie/delete`, `/settings/providers`, `/settings/providers/anthropic/remove` give 303 to `/login` or `/setup` and write nothing |
| Existing tests updated | `test_settings_routes.py`: `test_save_success_...` (card `mealie-url` and `mealie-key-mask` replace the input value and `mealie-key-masked`), `test_logged_in_client_has_saved_connection`, `test_settings_sections_keep_ids_and_test_ids` (card ids; `mealie-form` and `provider-anthropic-form` asserted on a fresh app), `test_htmx_gets_partial_...` (the Test partial is the wrapper; the full-page branch still has the section ids), `test_htmx_section_responses_are_the_sec_section` (the Mealie case uses `GET /settings/mealie` with the HTMX header), `test_password_inputs_stay_empty_and_key_is_masked`. `test_provider_routes.py`: the unlinked-page test (no `Not linked` per provider; one picker, no model/active fields), the masked-key tests (`provider-key-mask`, `provider-name`), `test_only_the_linked_provider_section_is_shown` (card for Gemini, no picker), `test_delete_...` (form and `Removed` instead of three sections), `test_provider_sections_do_not_break_other_forms` (asserts the picker) |
| Browser | `tests/browser/test_suggestions.py` and the three Mealie-save browser flows still pass; the only edit is `provider-anthropic-key-masked` to `provider-key-mask`. T039 owns the new browser flow |
| Layout and states | by hand: Playwright screenshots of `/settings` in each state (form, card, prompt) at 1280 px and 375 px, light and dark (`prefers-color-scheme`), compared with `settings.png`; no automated visual test (the testing standard has none) |
| Whole | `factory/validate all` |

## Risks

- **Test keeps typed values only with htmx.** Without JavaScript a non-HTMX Test re-renders the page with the key empty, as ADR-013 accepts. The anchors and forms degrade to full-page navigation otherwise.
- **Picker without script.** Changing the provider re-renders the add form through `hx-get`, so a key typed before changing the picker is lost, and without JavaScript the form keeps posting to the preselected provider (Anthropic) whatever the select shows. Accepted: the app already requires htmx, and re-pointing the action without script is not possible. Recorded as a decision.
- **htmx and 422.** `base.html` already swaps 422 responses and leaves 4xx/5xx errors unswapped, so the wrapper-only 422 shows. A new 4xx status elsewhere would not swap.
- **Section re-render on failed Save.** A failed Save (rejected key, none available) still re-renders the whole section with the key field empty (PRD C1 covers Test only). Not changed.
- **Existing tests read removed elements** (`mealie-key-masked`, `provider-<name>-key-masked`, three provider sections). All are listed in the Test Plan; the build greps for stale references.
- **`provider-model` placement.** AT-021 needs `provider-name` to be exactly the name, and T033's AT-022 needs `provider-model` to be the model alone. The card puts the labels outside those elements.
- **Mockup drift.** The mockup predates these states; the cards follow the section look (panel, spacing, tokens) rather than a drawn design. Mitigation: the by-hand screenshot comparison above.
- **Empty `<form>` in the Mealie card.** It exists so the Test button degrades without JavaScript. The AT-020 check for no input fields passes because the form has no inputs.

## Decisions

Also recorded in `factory/decisions.md` under "T034 Plan".

- Remove prompts, cancel and the Mealie Test button are anchors or buttons with both an `href`/`action` and an htmx attribute, so each works as a plain link or form without JavaScript — graceful degradation costs nothing.
- Both prompts and cards render inside the same `<section>` partial (a `confirm_remove` flag), not a separate fragment — one swap target per section, and the HTMX and full-page paths share markup.
- A saved Mealie connection with an unreadable key, and a linked provider with an unreadable key, render the form (not the card) with the unreadable message — the user must re-enter the key, which the existing flow and tests rely on.
- A bodyless `POST /settings/mealie/test` (blank URL and key, one saved) tests the saved connection — the route has to serve the card's button, and a bodyless request with nothing saved keeps its 422.
- HTMX Test validation failures return the wrapper with status 422 and the message in the error state, while non-HTMX Test keeps `error-<field>` — the wrapper-only rule applies to HTMX, existing tests pin the non-HTMX output.
- The add form's picker re-renders the form via `GET /settings/providers?provider=<name>`; the typed key is lost on that swap — re-pointing the post URL needs script otherwise, and the inline-script rule forbids it.
- The add form keeps the test ids `provider-<selected>-form` and the input id `provider-<selected>-api-key`; the card adds `provider-card`, `provider-name`, `provider-key-mask`, `provider-remove` and the prompt ids from ADR-013 — existing browser flows keep working.
- The provider card has no Test button — the task lists only Remove; the Mealie card's Test is PRD C2's assumption.
- Message wording `Mealie connection removed` for the delete status — the PRD gives none.
- Dead `.provider*` CSS (`data-active`, `provider-grid`, `provider-head`) is removed with the template that used it — it stayed only until this task (T032 plan).
- T033's `provider-picker` bridge on the panel is deleted; the test id moves to the real `<select>`.
- `factory/backlog/acceptance.toml` is updated for AT-019 to AT-021 in this task, as T033 did for AT-022.
