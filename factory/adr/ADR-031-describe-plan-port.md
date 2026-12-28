# ADR-031: A third AI port that reads a plan description

Date: 2026-12-28

## Status

Accepted (RUN-2026-12-28-PROJECT-ARCHREV)

Amends ADR-007 and ADR-011 (two ports become three) and ADR-008 (the plan form).

## Context

PRD 014 N3: the user describes a plan in words and the AI fills in the form. The AI returns
settings only. The description is never stored or logged.

## Decision

**Port** (`clients/llm/base.py`): `PlanDescriber.describe_plan(description: str, today: date) ->
PlanDescription`. One request with no tools, carrying the description (marked as data), today's
date and weekday. `LlmAdapter` includes it; a mixin over `_complete_text` implements it.
`PlanDescription` (domain) is `settings` (only the keys `start`, `days`, `people`, `meals`,
`leftovers`, `lower_calorie`, `higher_protein`, `lower_cost`, as raw JSON values, nulls left out)
and `unsupported: bool`. Reply shape: `{"settings": {...}, "unsupported": false}`. No `settings`
object raises `LlmUnavailableError`. Every other key and all text is discarded.

**Wiring.** `registry.create_describer`; `ProviderService` takes an optional `describer_factory`
(last parameter) and offers `describer()`; `Overrides.describer_factory`.

**Service** (`services/describe.py`): builds the describer, calls it, returns the description or
`None` on any `LlmError`, logging provider, model and error class only.

**Limits** (`web/forms.py`). Each value is checked by the same rules as `PlanForm`. A passing value
goes into the form; an absent or failing one keeps the form's value; a failing one, or
`unsupported`, adds the "left out" sentence. If the result has `next_day_lunch` without lunch,
leftovers becomes `none`; that counts as left out only when the AI gave both.

**Route.** `POST /plans/describe` with `description` and every plan field. HTMX returns the form
partial; without HTMX the whole page. It plans nothing and writes nothing. The description is cut
to 500 characters.

**Form.** The description box and **Fill in** sit at the top of the plan form, inside the one
`<form>` in `section#plan-form`, so a plain post carries the fields the user has edited.

- The form has `hx-params="not description"`; only Fill in overrides it (`hx-params="*"`). The
  text never reaches a URL.
- The form's `hx-trigger` ignores `change` from the description box, and the box has
  `hx-preserve`, so a re-render keeps the text.
- Fill in is `type="submit"` with `formaction="/plans/describe"` and `formnovalidate`. So that
  Enter still makes the plan, the form's first element is a visually hidden submit button
  (`tabindex="-1"`, `aria-hidden="true"`) with the same attributes as **Make plan**.
- Without a provider with a model the box and button are disabled and the hint is shown.

**Fake.** `FakeDescriber` scripts the reply, runs it through the real parser, records calls and
can fail.

## Consequences

- Nothing about the description is persisted; there is no schema change.
- The hidden default button duplicates Make plan's attributes; keep the two the same.

## Alternatives Considered

- **A second `<form>`:** without JavaScript it cannot send the plan form's edited values.
- **Add the method to `RecipeClassifier`:** it labels recipes; this is a different job, and every
  classifier stand-in would have to change.
- **Parse the words in the app:** the PRD asks for the AI.
