# ADR-022: Block or allow a site from the suggestion card

Date: 2026-12-03

## Status

Accepted (RUN-2026-12-03-PROJECT-ARCHREV)

Amends ADR-007 (Approve and Deny).

## Context

PRD 007 C2 and C3 add an unticked checkbox beside Deny and Approve that also puts the page's site on
a list.

## Decision

- `<site>` is `normalise_domain(url_host(url))`. When that is None (not a valid list entry) the card
  has no checkbox.
- The checkboxes are fields `block_site` and `allow_site` inside the existing Deny and Approve forms,
  with `data-testid` `block-site-<id>` and `allow-site-<id>`, on pending cards only.
- The form sends a flag only. The service derives the site from the stored URL.
- `SuggestionService.deny(id, block_site=False)` and `approve(id, allow_site=False)`. The existing
  "already ..." answers come first and then change nothing.
- Ticked Deny denies this suggestion and every other pending suggestion of the same plan with no
  `imported_slug` whose host `domain_matches` the site, adds each URL to `denied_urls`, adds the
  site as `deny` and commits once. Message: "Denied <title> and blocked <site>".
- Ticked Approve adds the site as `allow` before importing, so it stays when the import or read-back
  fails. Other pending suggestions are not touched.
- List entries go through `SiteRulesService.add`, so a site is on one list. Narrower or broader
  entries are left as they are, and the most specific one still wins.

## Consequences

- A more specific entry on the other list can still override the new one.
- Suggestions in other plans stay pending.

## Alternatives Considered

- **Post the site name from the form:** lets the request choose any domain.
- **Separate "Block site" buttons:** the PRD asks for checkboxes.
