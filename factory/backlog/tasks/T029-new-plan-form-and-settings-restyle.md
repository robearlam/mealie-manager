# T029 — New-plan form and settings restyle
Epic: E8
Milestone: M3
Depends on: T026
Size: M
Priority: 30
Acceptance tests: None

## Summary

Style the new-plan form and the settings page and its sections to the mockups, including the
static "How plans are made" panel, at desktop and phone width.

## Scope

In scope:
- Design: factory/design/screens/new-plan.png (`new-plan.html` for structure) and
  factory/design/screens/settings.png (`settings.html`). The phone layout follows `design.md`.
- `plan_form.html`, `plan_new.html` and `settings.html` with their partials (`mealie_settings`,
  `ai_providers`, `provider_section`, `planning_settings`, `site_settings`, `denied_urls`): the
  designed fields, option tiles for meals and leftovers, validation and error messages
  (`error-<field>`, `<section>-status`), the disabled next-day-lunch option, secret display
  (`••••` plus last four), allow and deny lists.
- The static "How plans are made" panel from the mockup: fixed copy, no behaviour.
- The plan form still re-renders with the HTMX `hx-get` on change; check the swapped form keeps
  its styling and focus.
- Check both pages at desktop and phone width and in dark mode against the mockups.

Out of scope: the plan page (T028), the suggestion cards (T030), any change to form fields,
validation or messages.

## Acceptance Criteria

- [ ] The new-plan form and settings page match their mockups at desktop and phone width in
      layout, components and states; dark mode follows the tokens.
- [ ] No horizontal scroll at 375px width; touch targets are at least 44px on phones.
- [ ] Field names, validation messages, routes, `data-testid`s and HTMX attributes are unchanged.
- [ ] AT-001, AT-002, AT-007, AT-009 and AT-014 still pass; `factory/validate all` passes.

## Notes

Every error and success state on the settings page needs a look, not only the default view; the
fake provider and Mealie fixtures can produce them.
