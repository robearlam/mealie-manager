# T049 — Check key and Save row
Epic: E16
Milestone: M6
Depends on: None
Size: S
Priority: 60
Acceptance tests: AT-038

## Summary

**Check key** and **Save** sit side by side at the bottom of the Add AI provider form, below the
status line and Model dropdown (PRD 005 C5).

Design: factory/design/screens/settings.png

## Scope

In scope: the provider templates and CSS. The Check key HTMX reply replaces the area holding the
row, so it includes `provider-check` and `provider-save` and still has no `<form>` or key field.
Check the Change model form keeps dropdown, then Save and Cancel in one row. `data-testid`s stay.

Out of scope: any change in behaviour or routes.

## Acceptance Criteria

- [ ] AT-038 is enabled and passes; AT-029 and AT-031 still pass unchanged.
- [ ] Pressing Check key still posts the typed key, and Enter and Save behave as before.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width
      (the row order follows PRD 005 C5 where the mockup differs).
- [ ] `factory/validate all` passes.

## Notes
