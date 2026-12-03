# T062 — Block or allow a site from the card (plan)

Run: RUN-2026-12-03-T062-PLAN

## Goal

A pending suggestion card gets two unticked checkboxes. "Block <site>" beside **Deny** also puts the
site on Always deny and denies the plan's other pending suggestions from it. "Always allow <site>"
beside **Approve and import** also puts the site on Always allow (PRD 007 C2 and C3, ADR-022).
Unticked behaviour does not change.

## Acceptance Criteria

`<site>` is `normalise_domain(url_host(url))` of the suggestion's stored URL.

1. Each pending card with a site has, inside its Deny form, an unticked
   `<input type="checkbox" name="block_site" data-testid="block-site-<id>">` labelled
   "Block <site>", and inside its Approve form the same with `allow_site`, `allow-site-<id>` and
   "Always allow <site>". Decided cards have neither.
2. A card whose host is not a valid list entry (for example `localhost` or `my_host.example.com`)
   has neither checkbox. Approve and Deny work as before, and a posted flag changes no list.
3. The flags are ordinary form fields, so they are sent by a plain form post and by HTMX.
4. Ticked Deny on a deniable suggestion: the status reads "Denied <title> and blocked <site>"; the
   site is `deny` (moved off allow); this suggestion and every other pending suggestion of the same
   plan with no `imported_slug` whose host `domain_matches` the site (subdomains included) become
   `denied`, and each URL goes into `denied_urls`. Nothing is written to Mealie.
5. Ticked Deny leaves unchanged: suggestions imported and awaiting read-back, suggestions already
   decided, suggestions of other sites, suggestions of other plans.
6. Unticked Deny: "Denied <title>. It will not be suggested again"; lists and other suggestions
   unchanged.
7. Ticked Approve on a pending suggestion: the site is `allow` (moved off deny), committed before
   the import, so it stays when the import or the read-back fails. Import, placement and messages
   are as today. Other pending suggestions stay pending.
8. "Already imported", "Already denied" and "Already imported, so it can't be denied" change no
   list and no other suggestion, ticked or not.
9. Only the exact `<site>` entry is added or moved; narrower or broader entries stay.
10. The browser approve/deny flow ticks both checkboxes and sees the effect.
11. At 1280 px and 390 px each checkbox sits beside its button inside the card with no horizontal
    overflow; at 390 px its clickable label and the buttons are at least 44 px high.
12. `factory/validate all` passes.

PRD acceptance tests: AT-052 (`tests/acceptance/test_f51_deny_block_site.py`), AT-053
(`tests/acceptance/test_f52_approve_allow_site.py`). AT-011 and AT-012 must keep passing.

## Design

### UI

In `partials/plan_grid.html`, the `item.status == "pending"` branch only. Keep both forms and all
their attributes and `data-testid`s. Add after each button, inside the form:

```html
{% if item.list_site %}
<label class="card-check"><input type="checkbox" name="allow_site" data-testid="allow-site-{{ item.id }}"> Always allow {{ item.list_site }}</label>
{% endif %}
```

and the same in the Deny form with `block_site`, `block-site-{{ item.id }}`, "Block {{ item.list_site }}".
No `value` (the browser sends `on`), no `checked`, no `|safe`.

`app.css`, using token variables only for colours, spacing and radii:

- `.card-actions`: `flex-direction: column` (replaces the wrapping row; keep `gap` and
  `margin-top: auto`). Each form is one row: Approve above Deny.
- `.card-actions form`: `display: flex; align-items: center; gap: var(--space-2); margin: 0`.
- `.card-actions .btn`: `flex: none`.
- `.card-check`: `display: flex; flex: 1 1 0; min-width: 0; align-items: center;
  gap: var(--space-2); min-height: 40px; margin: 0; font-weight: 400; overflow-wrap: anywhere`
  (40px matches `.btn`).
- `.card-check input`: `flex: none; width: 18px; height: 18px; margin: 0` (as `.option input`).
- In the existing `@media (max-width: 639px)` block holding `.card-actions .btn`, add
  `.card-check { min-height: 44px; }`.

The global `:focus-visible` rule already gives the checkbox its outline. Everything else on the card
stays as in `factory/design/screens/web-suggestions.png`. The one intended difference is that the
two actions are stacked rows, not side by side, to make room for the checkbox beside each button.
The mockup's page header and footer are not part of this task.

### HTTP routes

- `POST /suggestions/{id}/approve`: optional `allow_site: Annotated[str, Form()] = ""`.
- `POST /suggestions/{id}/deny`: optional `block_site: Annotated[str, Form()] = ""`.
- The route passes `allow_site == "on"` / `block_site == "on"`. No 422 and no new status codes. No
  domain is read from the request.

### Data model

No schema change and no migration. Writes use `site_rules`, `denied_urls` and
`suggestions.status`.

### Service

- `domain/domains.py`: new pure `list_site(url: str) -> str | None`, returning
  `normalise_domain(url_host(url) or "")`. The card and the service both use it.
- `messages.py`: `SUGGESTION_DENIED_BLOCKED = "Denied {title} and blocked {site}"`.
- `approve(suggestion_id: int, allow_site: bool = False)`: after the two "already" returns, if
  `allow_site` and `list_site(row.url)` is not None, call `self._sites.add(site, "allow")` (it
  commits), then `_import_and_apply(row, "approved")`. Do not put this inside `_import_and_apply`,
  which auto-import shares.
- `deny(suggestion_id: int, block_site: bool = False)`: all three "already / imported" returns stay
  first. Then `site = list_site(row.url) if block_site else None`.
  - `site is None`: today's path, unchanged.
  - Otherwise: targets are `row` plus every `other` in `self._suggestions.for_plan(row.plan_id)`
    with `other.id != row.id`, `other.status == "pending"`, `other.imported_slug is None` and
    `domain_matches(site, url_host(other.url) or "")`. For each, add
    `normalise_url(url) or url` to `denied_urls` and set status `denied`. Call
    `self._sites.add(site, "deny")` **last**; its commit is the single commit for the whole action
    (same session, see `build_suggestion_service`). Do not call `self._session.commit()` before it.
  - Read `title`, `plan_id` before the commit; return `ReviewOutcome.DENIED` with the new message.
  - Put the per-row "add to denied and set status" in a small private helper used by both paths.
- `services/planning.py`: `SuggestionView` gets `list_site: str | None = None`, filled with
  `list_site(row.url)` in the builder (pass by keyword; the existing arguments are positional).

## Approach

Extend the two existing forms, routes and service methods; list changes go through
`SiteRulesService.add`. The existing deny filtering and allow auto-import then cover later plans
with no further change.

Files:

- `src/mealie_manager/domain/domains.py`
- `src/mealie_manager/messages.py`
- `src/mealie_manager/services/suggestion.py`
- `src/mealie_manager/services/planning.py`
- `src/mealie_manager/web/routes/pages.py`
- `src/mealie_manager/web/templates/partials/plan_grid.html`
- `src/mealie_manager/web/static/app.css`
- tests listed below

## Slices

1. `list_site` with unit tests.
2. Message, `deny(block_site)` and `approve(allow_site)` with service integration tests.
3. Route fields with route integration tests.
4. `SuggestionView.list_site`, template checkboxes and CSS.
5. Remove only the `@pytest.mark.skip` lines in `test_f51_deny_block_site.py` and
   `test_f52_approve_allow_site.py` (drop an `import pytest` left unused only if ruff requires it).
   Mark AT-052 and AT-053 enabled in `factory/backlog/acceptance.toml` as earlier tasks did.
6. Browser test, screenshots checked at both widths, `factory/validate all`.

## Test Plan

| Criterion | Tests |
|---|---|
| 1, 3 | AT-052 and AT-053 (attributes, labels, plain posts); `tests/integration/test_suggestion_routes.py`: decided cards have no `block-site-`/`allow-site-`; browser test (HTMX post) |
| 2 | `tests/unit/test_domains.py` for `list_site` (`www.` stripped, port dropped, subdomain kept, `localhost`, underscore host, non-http give the expected value or None); route test: a pending card with a `_` host has no checkbox, and posting `block_site=on` denies with the plain message and adds no rule |
| 4 | AT-052; service test: `x.com` blocked also denies a `m.x.com` suggestion and records its URL; `notx.com` stays pending; `fake_mealie.writes == []` |
| 5 | service test: a suggestion with `imported_slug` and a suggestion in another plan on the same site stay `pending` and are not in `denied_urls` |
| 6 | `test_f51_unticked_deny_leaves_the_site_lists_alone` |
| 7 | AT-053; service test: with `fake_mealie.fail_detail_on(...)` a ticked Approve returns `READBACK_FAILED` and the allow rule exists |
| 8 | service tests, parametrised: ticked approve on approved and denied rows; ticked deny on approved, denied and read-back-waiting rows (with a second pending row from the site) — message as today, site lists empty, other row still pending |
| 9 | service test: an existing `www`-less narrower entry (`m.x.com` = allow) survives blocking `x.com` |
| 10, 11 | `tests/browser/test_suggestions.py::test_approve_one_suggestion_and_deny_another`: tick `allow-site-<first>` before Approve and `block-site-<second>` before Deny, assert the status text and both `site-rule-` entries on `/settings`; at 1280 and 390 assert `assert_no_overflow`, each label box vertically overlaps its button and starts to its right, and at 390 label and button heights are at least 44 |
| 12 | `factory/validate all` |

Route tests also cover the unauthenticated redirect with the flags posted, if not already covered
for these two routes. In the browser test the two URLs are on different hosts
(`cooking.example.com`, `kitchen.example.org`), so blocking one does not touch the other.

## Risks

- `SiteRulesService.add` commits the shared session. Calling it before the denies in Ticked Deny
  would split the action into two commits; keep it last.
- Stacking the actions changes every pending card. The read-back browser test asserts button
  positions and heights and must still pass unchanged.
- The Playwright and acceptance selectors `suggestion-<id>` must not match the new test ids; the
  `block-site-`/`allow-site-` prefixes do not.
- A more specific entry on the other list still overrides the new one (accepted in ADR-022).

## Decisions

- A flag counts only when the field equals `on` — that is what the checkbox sends, and other values
  need no new validation error.
- A flag posted for a URL with no valid site is ignored and the action runs as unticked — ADR-022
  gives such cards no checkbox, so only a hand-made request can send it.
- The two card actions are stacked, each button with its checkbox beside it — both labelled pairs do
  not fit side by side in a card, and the task asks for "beside its button".
- A pending card waiting for read-back shows both checkboxes — it is pending; ticked Deny on it
  answers "Already imported, so it can't be denied" and changes nothing.
- `list_site` lives in `domain/domains.py` — the card label and the service must derive the same
  value.
