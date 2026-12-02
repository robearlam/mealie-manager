# ADR-013: Settings cards, kept input and confirmed removal

## Status

Accepted (RUN-2026-12-01-PROJECT-ARCHREV); amended by ADR-014: the provider form's "no model field"
and the exact status `Valid` no longer hold (Test becomes Check key, "Key accepted — choose a model",
a Model dropdown after a check, Change model on the card).

Amends ADR-008's settings UI and the design standard's route table. Routes and test ids that
existing acceptance tests use stay as they are.

## Context

PRD 003 C1, C2 and C3: Test must not lose what was typed; a saved Mealie connection and a saved
provider show as summary cards with Remove, and Remove asks first (checkpoint decision); one
"Add AI provider" form with a picker and no model field. The unchanged AT-001 and AT-009 tests post
to the existing routes and read `mealie-status` and `provider-<name>-status`.

## Decision

**Kept input.** Each Test button is an HTMX request (`hx-post` to the existing test route,
`hx-include` of its own form) whose `hx-target` is a result wrapper inside the section and whose
`hx-swap` is `outerHTML`. The response is only that wrapper (status line, and for providers the model
line). The inputs are not re-rendered, so the browser keeps what the user typed, including the key.
The key is never echoed into HTML. A non-HTMX Test (no JavaScript) returns the full section with the
URL and provider echoed and the key field empty.

**Cards.** The settings partials render either the add form or a card, never both.

- Mealie card: `mealie-card`, `mealie-url`, `mealie-key-mask` (`••••wxyz`), `mealie-remove`, and a
  "Test connection" button that posts to `/settings/mealie/test` with no body (the route tests the
  saved connection when no URL and key are posted).
- Provider card: `provider-card`, `provider-name`, `provider-key-mask`, `provider-model` (the chosen
  model, also shown in the Test response), `provider-remove`, and no add form.
- Add AI provider form: `provider-picker` (a select of Anthropic, OpenAI, Google Gemini), the key
  input, Test and Save. No model field. The form posts to `/settings/providers/<provider>` and
  `/settings/providers/<provider>/test` (the picker sets the path with `hx-post` and a small
  `hx-vals`; an unlinked route also works from a plain form with the provider in a hidden field and
  the path chosen by the server). Extra fields are ignored.
- The status element keeps its text: `provider-<name>-status` reads exactly `Valid`; the model
  appears in `provider-model`. Mealie keeps `mealie-status`.

**Confirmed Remove.** Remove is a two step HTMX flow that changes nothing until confirmed:
1. Remove (`GET /settings/mealie/remove`, `GET /settings/providers/<provider>/remove`) swaps the
   card for a prompt, "Remove this Mealie connection?" or "Remove <Provider>?" (`mealie-remove-prompt`,
   `provider-remove-prompt`), with `mealie-remove-confirm` / `provider-remove-confirm` and
   `mealie-remove-cancel` / `provider-remove-cancel`.
2. Cancel (`GET /settings/mealie`, `GET /settings/providers`) re-renders the card unchanged.
3. Confirm (`POST /settings/mealie/delete`; the existing `POST /settings/providers/<provider>/delete`)
   deletes and returns the add form.

Removing Mealie clears the URL and key only; plans and the suggestion queue are kept. Removing a
provider deletes the row (and its key) and keeps the classification cache (ADR-011).

**Plan page.** The no-provider notice (`ai-disabled-notice`) stays. New `classify-notice` carries the
classification failure text. The model 404 message uses the existing provider-error notice path for
suggestions.

## Consequences

- Settings tests pass an unchanged route for each action; the tests for the removed behaviour are
  the two AT-009 tests the PRD names.
- Without JavaScript the key is lost on Test. The app already relies on HTMX; accepted.
- `active-provider` and `POST /settings/providers/active` are removed.

## Alternatives Considered

- **Re-render the form with the key in the `value` attribute:** puts the secret in page HTML.
- **A confirm dialog via `hx-confirm`:** browser dialogs are hard to test and not styled; the PRD
  wants Remove and Cancel buttons in the page.
- **One combined settings route replacing the old ones:** the PRD allows it, but it would break
  unchanged AT-001 and AT-009 tests for no benefit.
