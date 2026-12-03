# T062 — Block or allow a site from the card
Epic: E23
Milestone: M8
Depends on: None
Size: M
Priority: 80
Acceptance tests: AT-052, AT-053

## Summary

A pending suggestion card can block its site while denying, or always allow it while approving
(PRD 007 C2 and C3, ADR-022).

Design: factory/design/screens/web-suggestions.png

## Scope

In scope:
- Unticked checkboxes `block_site` and `allow_site` inside the Deny and Approve forms, labelled
  "Block <site>" and "Always allow <site>", with `data-testid` `block-site-<id>` and
  `allow-site-<id>`, on pending cards only.
- `SuggestionService.deny(id, block_site=False)` and `approve(id, allow_site=False)`; the site comes
  from the stored URL.
- "Denied <title> and blocked <site>"; the plan's other pending suggestions from the site are denied.

Out of scope: undoing from the card; suggestions in other plans; removing narrower or broader list
entries.

## Acceptance Criteria

- [ ] AT-052 and AT-053 are enabled and pass.
- [ ] The checkboxes are sent with and without JavaScript.
- [ ] A host that is not a valid list entry has no checkbox.
- [ ] "Already imported", "Already denied" and "Already imported, so it can't be denied" change no
      list and no other suggestion.
- [ ] A ticked Deny leaves a suggestion that is imported and waiting for read-back as it is, and
      also denies subdomain matches.
- [ ] A failed read-back still keeps the allow entry.
- [ ] The approve/deny browser flow covers a ticked checkbox.
- [ ] The screen matches its mockup's layout, components and states at desktop and phone width.
- [ ] `factory/validate all` passes.

## Notes

The mockup predates the checkboxes. Style each one with the existing tokens beside its button, with
a touch target of at least 44px on phones.
