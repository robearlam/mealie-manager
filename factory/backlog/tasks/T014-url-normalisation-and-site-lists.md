# T014 — URL normalisation and site lists
Epic: E6
Milestone: M2
Depends on: T010
Size: M
Priority: 75
Acceptance tests: None

## Summary

The pure URL and domain rules of ADR-007, and the allow and deny lists a user manages in Settings
(PRD feature 8). Nothing consumes the lists yet; T017 and T019 do.

## Scope

In scope:
- `domain/domains.py`: `normalise_url` (lower-case scheme and host, drop fragment, drop `utm_*`,
  `fbclid` and `gclid` params, drop a trailing `/` from the path, non-http(s) returns `None`),
  `normalise_domain` (lower-case, strip a leading `www.`, reject empty or URL-shaped input), and
  `domain_matches(entry, host)` (`host == entry` or `host.endswith("." + entry)`).
- Alembic revision adding `site_rules` (`domain` PK, `rule` allow|deny) per ADR-004. One row per
  domain, so adding a domain to one list replaces its row and moves it from the other.
- `services/site_rules.py`: add, remove, list, and `rule_for(host)` returning `allow`, `deny` or
  `None` using `domain_matches`. If both an entry and a parent-domain entry match, the more specific
  (longer) entry wins.
- Routes `POST /settings/sites` (`domain`, `rule`) and `POST /settings/sites/{domain}/delete`, a
  settings section and partial listing each entry as `site-rule-<domain>` with `data-rule`. Invalid
  domain or rule returns 422 with a field error `error-domain`; both routes are login-guarded.
- Unit tests for the three domain functions (tracking params, fragments, `www.`, uppercase,
  `mailto:`, ports, subdomain and look-alike hosts such as `notbbcgoodfood.com`) and integration
  tests for the routes (add, move between lists, delete, 422, unauthenticated redirect).

Out of scope: dropping or importing anything by rule (T017, T019), denied URLs (T018).

## Acceptance Criteria

- [ ] `bbcgoodfood.com` matches `www.bbcgoodfood.com` and `m.bbcgoodfood.com` but not
      `notbbcgoodfood.com`.
- [ ] Adding a domain that is on the other list leaves exactly one row for it, on the new list.
- [ ] `normalise_url("HTTPS://WWW.Example.com/a/?utm_source=x&id=2#top")` keeps `id=2` and drops the
      rest as ADR-007 says; a unit test pins the exact output.
- [ ] `domains.py` imports nothing outside the standard library; the lists page shows each entry
      with its `data-rule`.
- [ ] `factory/validate all` passes.

## Notes

The F08 acceptance file is delivered as a whole by T019 because most of its tests need the
pipeline. `test_f08_domain_moves_between_lists` should pass locally with its marker removed, but do
not remove any marker in this task.
