# T049 — Check key and Save row: plan

Task: `factory/backlog/tasks/T049-check-key-and-save-row.md` (Epic E16, M6, size S)
Run: RUN-2026-12-02-T049-PLAN

## Goal

On the Add AI provider form, **Check key** and **Save** sit side by side in one row at the bottom,
below the status line and Model dropdown (PRD 005 C5, quoted in
`factory/increments/5/intake.md`). The Change model form shows the dropdown, then **Save** and
**Cancel** in one row. Layout only: no change in behaviour, routes, services or messages.

## Acceptance Criteria

- AC1: With no provider linked, `GET /settings` renders in this document order: `provider-picker`,
  the API key input, `provider-<name>-status`, `provider-check`, then `provider-save` as the very
  next element. Save is disabled.
- AC2: After a good check, the status and `provider-model-select` come before `provider-check`,
  `provider-save` is the next element after it, and Save is enabled.
- AC3: The HTMX Check key reply starts with `<div id="provider-test-result">`, contains both
  `provider-check` and `provider-save`, and has no `<form>`, no `<input>` and no key. This also
  holds for a rejected key and for the 422 blank-key reply (Save disabled, no select).
- AC4: Check key still posts the typed key to `/settings/providers/<name>/test`, including on a
  second press (the button is now part of the swapped area). Its `formaction` stays for use without
  JavaScript. Enter in the API key field still activates Check key, because it stays the first
  submit button in the form. Save still posts to `/settings/providers/<name>`.
- AC5: At 1280px and 375px, Check key and Save are on the same row (equal top edge, Check key
  left of Save). The same is true of Save and Cancel on Change model, with the dropdown above them
  on a phone. No horizontal scroll, and controls are at least 44px high at 375px.
- AC6: All `data-testid`s are unchanged.
- AC7: AT-038 is enabled and passes; AT-029 and AT-031 pass unchanged; `factory/validate all`
  passes.

PRD acceptance tests: AT-038 (turned on here); AT-029 and AT-031 (must stay green, unedited).

## Design

UI only. No API, data model or CLI change.

### Markup

`partials/provider_status.html` (the swapped wrapper) becomes, in this order:

1. status `<p>` (unchanged)
2. `{% if entry.options %}` include `provider_model_field.html` (unchanged)
3. one `<div class="actions actions-row">` holding, in order:
   - the Check key button, moved from `provider_add_form.html` with every attribute kept
     (`type="submit"`, `class="btn-secondary"`, `formaction`, `hx-post`,
     `hx-target="#provider-test-result"`, `hx-swap="outerHTML"`, `data-testid="provider-check"`),
     plus `id="provider-check-key"`
   - the Save button (unchanged)

`partials/provider_add_form.html`: delete the `<div class="actions">` that held Check key. The
include of `provider_status.html` stays as the last thing in the form.

`partials/provider_card.html`: change the Change model form's `<div class="actions">` to
`<div class="actions actions-row">`. Nothing else.

Nothing may sit between the two buttons of a row (no wrapper, `<span>` or spinner): AT-038 checks
that they are adjacent elements.

The `id` lets htmx 2 put keyboard focus back on Check key after the swap replaces it.

`entry.name` is already in the context of both renderings of the wrapper (the full section and
`PROVIDER_STATUS_PARTIAL` in `web/routes/settings.py`), so no Python changes.

### Styles (`static/app.css`, token variables only)

- `.add-form, #provider-test-result`: `display: flex; flex-direction: column;
  gap: var(--space-4)`. This gives the 16px rhythm of the mockup's panel between provider, key,
  status, model and row. `.panel form` and `.panel .field` zero the margins today.
- Zero the margins that would add to that gap: `.add-form h3`, `#provider-test-result > *`, and
  `.add-form .actions`. Check selector specificity against `.add-form h3` and
  `[role="status"]` (an `#id > *` selector beats both). Do not change `display` on
  `#provider-test-result > *`, so `[role="status"]:empty` stays hidden.
- `.actions.actions-row`: `flex-direction: row; align-items: center`. The two-class selector
  beats the phone rule `.form-actions, .actions { flex-direction: column }`.
- `.summary-actions .actions-row`: `margin-bottom: 0` only if the card shows extra space at the
  bottom; otherwise leave it.
- Inside the existing `@media (max-width: 639px)` blocks: `.actions-row > * { flex: 1 1 0; }` so
  the pair shares the width equally. This also neutralises the `width: 100%` that
  `.summary-actions button/.btn` applies to Save and Cancel on the card.

Do not change the plain `.actions` rule; other forms use it.

### Mockup

`factory/design/screens/settings.png` predates the model picker (it shows provider rows that
ADR-013 and ADR-014 replaced). It binds for panel, field and button styling: primary Save, a
bordered secondary button beside it, 8px between them (already `.actions` gap), 16px between
blocks. The row order is PRD C5's: Check key, then Save.

## Approach

Move one button from the form template into the partial that Check key already swaps, so the page
and the reply render the same markup (coding standard: pages include their partials). Add a small
CSS modifier for rows that must not stack on phones.

Files:

- `src/mealie_manager/web/templates/partials/provider_status.html`
- `src/mealie_manager/web/templates/partials/provider_add_form.html`
- `src/mealie_manager/web/templates/partials/provider_card.html`
- `src/mealie_manager/web/static/app.css`
- `tests/acceptance/test_f37_button_row.py` (remove the three skip markers only; `pytest` import
  goes too if ruff then reports it unused)
- `tests/integration/test_provider_routes.py`
- `tests/browser/test_settings_cards.py`

No ADR, dependency, route or `tokens.css` change. The "Provider forms" note in the design standard
already describes this layout.

## Slices

1. Templates: move Check key into the wrapper, add `actions-row` in both places. Remove the three
   `@pytest.mark.skip(reason="pending: F37 button row")` lines and the then-unused `import pytest`.
   Add the integration assertions. Run `uv run pytest tests/acceptance tests/integration`.
2. CSS: the rules above.
3. Browser test, then check the screen at 1280px and 375px against the mockup in these states:
   unchecked, checked with dropdown, rejected key, Change model. Run `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| AC1 | `test_f37_check_key_and_a_disabled_save_share_a_row` |
| AC2 | `test_f37_after_a_good_check_status_and_model_are_above_the_row` |
| AC3 | AC2's test; extend `test_htmx_test_returns_only_the_result_wrapper` and `test_htmx_test_without_a_key_is_a_422_wrapper` to assert `provider-check` and `provider-save` are present (and Save disabled in the 422 case) |
| AC4 | New browser test below; integration: in the full-page response, `provider-check` has `formaction` and `hx-post` equal to `/settings/providers/anthropic/test` |
| AC5 | New browser test below; existing `_check_fits` calls in `test_model_picker_flow` and `test_settings_card_states_fit_at_width` |
| AC6, AC7 | AT-038, `test_f28_model_picker.py`, `test_f30_change_model.py`, existing integration and browser tests, `factory/validate all` |

New browser test in `tests/browser/test_settings_cards.py`, parametrised over widths 1280 and 375,
using the `fake_finder` fixture (`openai`, `PROVIDER_KEY`):

1. Fill the key, click `provider-check`, wait for the accepted status.
2. `provider-check` has focus (the id restores it after the swap).
3. Bounding boxes: `provider-check` and `provider-save` have the same `y` and Check is left of
   Save; the select's bottom is above that `y`.
4. Click `provider-check` again (the swapped button). Wait until `fake_finder.key_checks` holds
   `[PROVIDER_KEY, PROVIDER_KEY]`, polling through Playwright rather than sleeping, for example by
   wrapping the click in `page.expect_response`.
5. Focus the key input and press Enter inside `page.expect_response` for the `/test` URL; a third
   check is recorded and no provider card appears.
6. Click `provider-save`; the card shows. Open Change model: `provider-model-save` and
   `provider-model-cancel` share a `y`; at 375px the select's bottom is above it.

## Risks

- The swapped button must be processed by htmx and still send the enclosing form's key. htmx does
  this for POSTs from a button inside a form; the second press in the browser test proves it.
- If Save ever came before Check key in tree order, Enter would change behaviour. Keep the order.
- At 375px, "Check key" and "Save" in a row must not force sideways scroll; `_check_fits` covers it.
- The wrapper is now also where Check key lives, so any reply that swaps it must render the whole
  partial. Only `provider_status.html` does.
- T052 also verifies the row in a browser; it may reuse the test added here.

## Decisions

- Check key moves into `provider_status.html` rather than being moved by CSS: document order, tab
  order and AT-038 then all agree with the screen.
- The button gets `id="provider-check-key"` so htmx restores keyboard focus after replacing it;
  without it, moving the button into the swapped area would drop focus.
- Both provider button rows stay side by side on phones, overriding the general stacked `.actions`
  rule: PRD C5 says one row, and two short buttons fit at 375px.
- On phones the two buttons in a row share the width equally: keeps large touch targets.
- The Change model form's desktop arrangement is left as it is: the task asks only to check that it
  keeps dropdown, then Save and Cancel in one row, and it does.
- The Add form gets a `--space-4` gap between its blocks: the mockup has it and the row needs to
  read as separate from the dropdown.
- A focused browser test is added in this task, not left to T052: "Check key still posts the typed
  key" and Enter cannot be proved without JavaScript running.
