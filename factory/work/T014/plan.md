# Plan: T014 — URL normalisation and site lists

Run: RUN-2026-11-30-T014-PLAN

## Goal

Deliver the pure URL and domain rules of ADR-007 (`normalise_url`, `normalise_domain`,
`domain_matches`), the `site_rules` table, a `SiteRulesService` (add, remove, list, `rule_for`), and
the Settings "Sites" section where the user manages the allow and deny lists (PRD feature 8). Nothing
consumes `rule_for` yet; T017 and T019 do. No marker is removed from any acceptance test.

## Acceptance Criteria

- [ ] `domain_matches("bbcgoodfood.com", h)` is true for `bbcgoodfood.com`, `www.bbcgoodfood.com`
      and `m.bbcgoodfood.com`, and false for `notbbcgoodfood.com` and `bbcgoodfood.com.evil.net`.
- [ ] `normalise_url("HTTPS://WWW.Example.com/a/?utm_source=x&id=2#top")` returns exactly
      `"https://www.example.com/a?id=2"` (a unit test pins it). `www.` is kept in a URL: ADR-007
      only lower-cases the host, and stripping `www.` is for domain entries.
- [ ] `normalise_url` also: drops `utm_*` (any case), `fbclid` and `gclid`; keeps the order of the
      other params; drops the fragment; turns path `/` into an empty path
      (`https://example.com/` becomes `https://example.com`); keeps a port; returns `None` for
      `mailto:`, `ftp:`, scheme-less text, empty input and a URL with no host.
- [ ] `normalise_domain` lower-cases, trims whitespace, strips one leading `www.`, and returns
      `None` for empty input or URL-shaped input (contains `://`, `/`, `?`, `#`, `@`, `:` or
      whitespace). A bare host with a dot is required (`localhost` is rejected).
- [ ] `domains.py` imports nothing outside the standard library (a unit test asserts it by
      inspecting the module's imports).
- [ ] Alembic revision `0005` creates `site_rules` (`domain` PK, `rule` string) and the ORM model
      matches it (autogenerate shows no diff; the existing migration test stays green).
- [ ] `POST /settings/sites` with a valid `domain` and `rule` (`allow` or `deny`) stores the
      normalised domain (`https://` not accepted, `WWW.BBCGoodFood.com` becomes `bbcgoodfood.com`).
      Adding a domain already on the other list leaves exactly one row, on the new list.
- [ ] `POST /settings/sites/{domain}/delete` removes the row; deleting an unknown domain is a
      harmless 200 with the list unchanged.
- [ ] `GET /settings` lists every entry as an element `data-testid="site-rule-<domain>"` with
      `data-rule="allow|deny"`.
- [ ] An invalid domain, or a rule other than allow/deny, returns 422 and re-renders the section
      with `data-testid="error-domain"` (invalid domain) or `error-rule` (invalid rule); nothing is
      stored.
- [ ] Both routes redirect an unauthenticated request to `/login` (or `/setup` before a password
      exists), via the existing guarded settings router.
- [ ] `SiteRulesService.rule_for(host)` returns `allow`, `deny` or `None`; when a host matches both
      an entry and a parent-domain entry, the longer (more specific) entry wins.
- [ ] `factory/validate all` passes.

PRD acceptance tests turned on: none. Of the F08 file, `test_f08_domain_moves_between_lists` should
pass locally with its marker removed (verify, then restore the marker); the rest need T017/T019.

## Design

### HTTP routes

| Method + path | Form fields | Success | Failure |
|---|---|---|---|
| `POST /settings/sites` | `domain`, `rule` | 200 (partial for HTMX, full settings page otherwise) with the updated list and `sites-status` text | 422 same render, `error-domain` / `error-rule` |
| `POST /settings/sites/{domain}/delete` | none | 200 as above | none |

Both live in the existing `web/routes/settings.py` router, which `main.py` already includes with
`require_login`. That is the design standard's own route table, and it follows the existing
convention of full page for plain posts and partial for `hx-request`.

### UI

New partial `partials/site_settings.html`, included by `pages/settings.html` after planning:

- `<section id="site-settings">`, h2 "Sites".
- Add form (`hx-post="/settings/sites"`, `hx-target="#site-settings"`, `hx-swap="outerHTML"`,
  `data-testid="site-form"`): `<input name="domain" id="site-domain">` with label, a `<select
  name="rule">` with options Always allow (`allow`) and Always deny (`deny`), a Save button.
  `error-domain` / `error-rule` spans with `role="alert"`; the submitted values are re-rendered
  on 422.
- Status `<p role="status" data-testid="sites-status">`.
- Entries: a `<ul>` of `<li data-testid="site-rule-{{ domain }}" data-rule="{{ rule }}">` holding
  the domain, the label "Always allow" or "Always deny", and a small per-entry form
  `hx-post="/settings/sites/{{ domain }}/delete"` with a Remove button. Entries sorted by domain.
  When empty, a "No sites listed" line (no testid).
- Jinja autoescape handles the domain; no `|safe`.

### Messages (`web/messages.py`, new constants)

- `INVALID_DOMAIN = "Enter a domain such as bbcgoodfood.com"`
- `INVALID_SITE_RULE = "Choose Always allow or Always deny"`
- `SITE_SAVED = "Site list updated"` (used for add and for delete). The PRD gives no wording, so
  these are new and are asserted by tests.

### Data model

Alembic `0005_site_rules.py` (revision `0005`, down `0004`): table `site_rules` with `domain`
String PK, `rule` String not null. ORM `SiteRule(Base)` in `db/models.py` with the same columns.
Domain is stored normalised (lower-case, no `www.`). No DB check constraint (consistent with other
enum-like columns validated in services).

### Domain API (`domain/domains.py`, stdlib only)

```python
def normalise_url(url: str) -> str | None: ...
def normalise_domain(value: str) -> str | None: ...
def domain_matches(entry: str, host: str) -> bool: ...
def url_host(url: str) -> str | None: ...   # lower-case hostname of a normalised URL, no port
```

`url_host` is a small addition so T017 and T019 get a host without re-parsing; it is trivial and
unit tested. `domain_matches` compares as given (callers pass normalised values); it does not
normalise, per the task's definition. A new `SiteRuleKind(StrEnum)` (`ALLOW="allow"`,
`DENY="deny"`) goes in `domain/models.py` (vocabulary: "site rule").

## Approach

**`domain/domains.py`.** Use `urllib.parse.urlsplit` (stdlib). `normalise_url`:
strip input; `urlsplit`; scheme lower-cased must be `http` or `https`, else `None`; `hostname` must
be non-empty (catches `mailto:`, `http://`); `urlsplit` raising `ValueError` returns `None`.
Rebuild netloc as `[userinfo@]host[:port]` with host lower-cased (userinfo and port kept as
written; wrap IPv6 hosts in brackets). Query: split the raw query on `&`, drop segments whose key
(text before `=`, lower-cased) starts with `utm_` or is `fbclid` or `gclid`, rejoin the rest in the
original order without re-encoding. Path: `rstrip("/")` of one trailing slash only (`/a//` becomes
`/a/`; only a single trailing `/` is dropped, per the task). Fragment dropped. Returns
`urlunsplit`.

`normalise_domain`: strip and lower-case; reject if empty or containing any of `"://"`, `/`, `?`,
`#`, `@`, `:`, whitespace; strip one leading `www.`; require at least one `.`, no empty labels
(`a..b`, leading or trailing dot) and labels of `[a-z0-9-]` only (or `xn--` punycode, which fits
that set; no IDNA conversion). Else `None`.

`domain_matches(entry, host)`: `host == entry or host.endswith("." + entry)`; an empty entry never
matches.

**`db/repositories.py`.** `SiteRuleRepository(session)`: `all()` (ordered by domain), `set(domain,
rule)` using `session.merge(SiteRule(...))` then `flush` (replace-on-PK moves between lists),
`delete(domain) -> bool`.

**`services/site_rules.py`.** `SiteRulesService(session)`, constructor-injected, no singletons:
- `list() -> list[SiteRuleEntry]` (`SiteRuleEntry` is a frozen slots dataclass of `domain`,
  `rule: SiteRuleKind`, defined in the service module, or domain models if T017 wants it).
- `add(domain, rule) -> SiteRuleEntry`: raises `InvalidSiteRuleError` (subclass `ValueError`) with a
  `field` of `domain` or `rule` when invalid; normalises with `normalise_domain`; sets; commits.
- `remove(domain)`: normalises (an unnormalisable value is a no-op), deletes, commits.
- `rule_for(host) -> SiteRuleKind | None`: lower-cases the host, strips a trailing `.` and any
  port, loads entries, filters with `domain_matches`, returns the rule of the longest matching
  entry. (Reads all rows; the list is small.)

**Web.** Following the existing pattern: a `SiteRulesDep` in `web/deps.py`
(`get_site_rules_service`); a `SiteForm` is not needed because validation is domain logic, but the
route maps `InvalidSiteRuleError.field` to the error key. In `settings.py`, `_settings_context`
gains a required `sites: SiteRulesService` argument and optional `sites_status`, `sites_values`,
`sites_errors`, adding a `sites` key to the context (`entries`, `fields`, `status`, `errors`); the
existing three call sites in that module pass it through. Two new handlers, `add_site` and
`remove_site`, use `_render_section(request, code, SITES_PARTIAL, ...)`. Path param `{domain}` is
passed to `remove` and normalised there. Domains contain dots; FastAPI path params accept them.

**Files.** New: `src/mealie_manager/domain/domains.py`, `services/site_rules.py`,
`db/migrations/versions/0005_site_rules.py`, `web/templates/partials/site_settings.html`,
`tests/unit/test_domains.py`, `tests/integration/test_site_rules_service.py`,
`tests/integration/test_site_rules_routes.py`. Edited: `db/models.py`, `db/repositories.py`,
`domain/models.py`, `web/deps.py`, `web/messages.py`, `web/routes/settings.py`,
`web/templates/pages/settings.html`, `static/app.css` only if the list needs layout.

No new dependency and no change to `FakeMealie`/`MealieClient` (no Mealie call).

## Slices

1. `domain/domains.py` plus `SiteRuleKind`, with `tests/unit/test_domains.py` (pure, first).
2. Migration `0005`, ORM `SiteRule`, `SiteRuleRepository`; confirm the existing migrations test
   (autogenerate no diff) passes.
3. `SiteRulesService` with integration tests (add, move, remove, `rule_for` precedence, invalid).
4. Messages, dependency, route handlers, partial and page include, with route integration tests.
5. Locally remove the marker on `test_f08_domain_moves_between_lists`, run it, then restore the
   marker byte-for-byte (the task says not to remove markers). Run `factory/validate all`.

## Test Plan

Unit (`tests/unit/test_domains.py`, no DB):
- `normalise_url`: the pinned example; each of `utm_source`, `UTM_Medium`, `fbclid`, `gclid`
  dropped, `id` kept; only-tracking query leaves no `?`; fragment dropped; uppercase scheme and
  host; `www.` kept; trailing slash dropped for `/a/` and for root; `mailto:a@b.com`,
  `ftp://x.com/a`, `example.com/a`, `""`, `http://` give `None`; port kept; param order kept;
  idempotent (`normalise_url(normalise_url(x)) == normalise_url(x)`).
- `normalise_domain`: `WWW.BBCGoodFood.com` gives `bbcgoodfood.com`; `m.bbcgoodfood.com` unchanged;
  `""`, `"  "`, `https://x.com`, `x.com/path`, `x.com:8080`, `a@b.com`, `two words.com`,
  `localhost`, `a..com`, `.com` give `None`.
- `domain_matches`: exact, `www.`, `m.`, deep subdomain, `notbbcgoodfood.com` no,
  `bbcgoodfood.com.evil.net` no, empty entry no, entry longer than host no.
- `url_host`: lower-case, port removed, `None` for non-http.
- Purity: parse `domains.py` with `ast` and assert every import root is in
  `sys.stdlib_module_names` (covers the stdlib-only criterion).

Integration (`tests/integration/`, real temp SQLite):
- Service: add then list; adding the same domain with the other rule leaves one row on the new
  list; `remove`; `rule_for` for exact, subdomain, look-alike (`None`), no rows, and precedence
  (`bbcgoodfood.com` allow plus `recipes.bbcgoodfood.com` deny: host `recipes.bbcgoodfood.com` is
  deny, `www.bbcgoodfood.com` is allow); case-insensitive host and port tolerated.
- Routes (`logged_in_client`, bs4 and `data-testid`): add allow shows `site-rule-<domain>` with
  `data-rule="allow"` on `GET /settings`; add deny for the same domain gives exactly one element,
  `deny`; `WWW.Example.COM` is stored as `example.com`; delete removes it; delete unknown is 200;
  invalid domain (`https://x.com`, empty) gives 422 with `error-domain` text `INVALID_DOMAIN`,
  nothing stored; invalid rule gives 422 with `error-rule`; HTMX request (`HX-Request: true`)
  returns the partial (no `<html>`); unauthenticated POSTs to both routes redirect to `/login`
  (and `/setup` before setup, if the existing tests cover that for other routes).
- Migration: existing migrations test confirms head schema equals the ORM metadata; add an
  assertion that `site_rules` has columns `domain`, `rule` if the test lists tables.

Acceptance: the local pass of `test_f08_domain_moves_between_lists` described in Slice 5; no
marker change committed.

## Risks

- **Strict mypy and ruff.** New code is annotated; `rowcount` needs a justified `type: ignore` like
  the existing one, so use `scalar` or `session.get` and `delete` instead to avoid it.
- **Rule-name drift.** T017 and T019 will consume `rule_for` and `SiteRuleKind`; keeping the enum in
  `domain/models.py` with values `allow|deny` (the stored strings) avoids a later rename.
- **`_settings_context` signature change** touches every existing settings handler; tests for the
  Mealie and planning sections must still pass, which is the check.
- **Normalisation edge cases** (IPv6, userinfo, odd percent-encoding) are unspecified. The plan
  keeps them as written and does not try to canonicalise beyond ADR-007.
- **Path-parameter domains** with unusual characters: unnormalisable `{domain}` on delete is a
  no-op, so no 404 or error leaks.

## Decisions

- `normalise_url` keeps `www.` and any port: ADR-007 lists only lower-casing the host, so stripping
  `www.` would change which `org_url` and denied URL strings compare equal (and the task's example
  keeps the leading `www` implicitly). Domain entries strip `www.`; URLs do not.
- An empty path after trimming gives a URL with no trailing slash (`https://example.com`): a literal
  application of "drop a trailing `/` from the path", and it makes `x.com` and `x.com/` equal.
- Query filtering works on the raw query segments rather than parse and re-encode: it keeps the
  remaining params byte-identical and ordered, so no spurious differences.
- `normalise_domain` requires a dot and `[a-z0-9-]` labels and rejects ports and paths: the task
  says "reject empty or URL-shaped input"; a single-label name can never be a recipe site and
  accepting `localhost` would only invite mistakes.
- Added `url_host` to `domains.py`: the pipeline (T017) and auto-import (T019) both need a host from
  a normalised URL, and a pure helper here avoids three copies. It is small and fully unit tested.
- New message wording (`INVALID_DOMAIN`, `INVALID_SITE_RULE`, `SITE_SAVED`) because the PRD gives
  none; all are constants in `messages.py` so tests assert them.
- Invalid `rule` yields `error-rule` as well as `error-domain` for domains: the task names only
  `error-domain`, but a visible error for a tampered rule is needed and does not change scope.
- Routes stay in `routes/settings.py` rather than a new router module: the design standard puts
  them under `/settings` and the module is already guarded in `main.py`.
- `remove` of an unknown or unnormalisable domain is a quiet 200: deletion is idempotent and
  matches how `DeniedUrlRepository.clear` behaves.
- `rule_for` loads all rows and filters in Python: `domain_matches` is the single matching
  definition (ADR-007), and the lists are tiny, so no SQL-side suffix matching.
- Marker for `test_f08_domain_moves_between_lists` is removed only locally for verification and
  restored, following the task's note.
