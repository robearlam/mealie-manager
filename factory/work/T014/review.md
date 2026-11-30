# QA Review: T014 — URL normalisation and site lists

Run: RUN-2026-11-30-T014-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test pass (724 passed, 41 skipped). No blocking issues. The non-blocking issues are edge cases and style points.

## Acceptance Criteria Review

- [x] `domain_matches` true for exact, `www.` and `m.`; false for `notbbcgoodfood.com` and `bbcgoodfood.com.evil.net`. `host == entry or host.endswith("." + entry)` is correct, and the unit tests cover each case.
- [x] The `normalise_url` pinned example gives `https://www.example.com/a?id=2`. The code lower-cases scheme and host, drops the fragment and the single trailing slash, and filters the query. Unit test pins it.
- [x] Other `normalise_url` rules: `utm_*` in any case, `fbclid`, `gclid` dropped; param order kept; root path becomes empty; port kept; `None` for `mailto:`, `ftp:`, scheme-less, empty and hostless input.
- [x] `normalise_domain` lower-cases, trims, strips one `www.`. It rejects `://`, `/`, `?`, `#`, `@`, `:`, whitespace and `localhost`.
- [x] `domains.py` imports only `re` and `urllib.parse`. An `ast`-based unit test asserts it.
- [x] Migration `0005` creates `site_rules` (`domain` PK, `rule` not null). The ORM `SiteRule` matches it, and the migrations test (which compares to metadata) is green.
- [x] `POST /settings/sites` stores the normalised domain, and re-adding with the other rule leaves one row (`session.merge` on the PK). Route tests cover this.
- [x] `POST /settings/sites/{domain}/delete` removes the row. An unknown domain gives 200 and the list is unchanged.
- [x] `GET /settings` renders `site-rule-<domain>` with `data-rule`.
- [x] Invalid domain or rule gives 422 with `error-domain` or `error-rule`, and nothing is stored.
- [x] Unauthenticated POSTs to both routes redirect to `/login` or `/setup`. The routes sit on the guarded settings router.
- [x] `rule_for` returns allow, deny or None, and the longest matching entry wins. The service tests cover precedence.
- [x] `factory/validate all` passes (reproduced here).

Acceptance tests: none enabled, as planned. `git diff 530ac5e..HEAD -- tests/acceptance` is empty, so the markers are untouched.

## Correctness Pass Findings

1. IDN, bare IPv4 and bad labels in `normalise_domain` (`domains.py:62`). Confirmed as a limitation, non-blocking. The plan's Approach says labels are `[a-z0-9-]` only with no IDNA conversion. `bücher.de` is therefore rejected by design, and the user can type the `xn--` form. `10.0.0.1` and `foo.123` are accepted, as are labels with a leading or trailing `-` or more than 63 characters. These are junk entries that never match a real recipe host, so they are harmless. Recorded as Low.
2. `remove_site` returns 200 with "Site list updated" for an unknown domain (`settings.py:230`). Rejected. This is the plan's recorded decision (a quiet 200) and acceptance criterion 8.
3. `rule_for` loads the whole table per call (`site_rules.py:56`). Confirmed, non-blocking. The plan chose this on purpose (a tiny list, one matching definition). The cost matters only if T017 or T019 calls it in a loop. Recorded as Low.
4. The method `list` shadows the builtin (`site_rules.py:32`). Confirmed as style only. The plan's API names the method `list`. mypy and ruff pass, and no annotation after the definition in the class uses the builtin. Low.
5. `normalise_url("http://@example.com/x")` keeps the empty userinfo `@` (`domains.py:39`). Confirmed. `parts.username` is `""`, not None, so `@` is emitted and the URL doesn't dedupe with `http://example.com/x`. This is a pathological input outside normal use, and the plan keeps userinfo as written. Low.

## Issues

All non-blocking.

1. Low. `normalise_domain` accepts IPv4-like hosts and labels that are malformed (leading or trailing `-`, over 63 characters). It rejects IDN input. No acceptance criterion is broken. The input is user-typed on a single-admin app, and a junk entry just never matches.
2. Low. `rule_for` runs a full-table query on every call, so N URLs mean N queries. Intended by the plan. T017 and T019 can load `list()` once and filter with `domain_matches`.
3. Low. `SiteRulesService.list` shadows the builtin in the class body. It is harmless today, and a future `list[...]` annotation inside the class after that line would break.
4. Low. `normalise_url` keeps an empty userinfo (`http://@host`), so it doesn't dedupe with the plain URL. This is a pathological edge case.
5. Low, process. `tests/integration/test_migrations.py` was edited, though the plan did not list it. The edit is needed and correct, because the head revision became `0005` and the expected tables gained `site_rules`. The plan's Test Plan anticipated a `site_rules` assertion, so this is not a regression. Only the version and table expectations changed. Nothing was weakened.
6. Low, process. The build did not run `factory-verify headings plan.md`. The plan's headings are Goal, Acceptance Criteria, Design, Approach, Slices, Test Plan, Risks and Decisions. The build should run the check next time.

## Test Coverage Review

- Unit: `tests/unit/test_domains.py` (46 tests) covers every `normalise_url` and `normalise_domain` rule, `domain_matches` (including look-alikes), `url_host`, idempotence and the stdlib-only import check.
- Service: `tests/integration/test_site_rules_service.py` covers add, move between lists, remove, `rule_for` precedence, look-alikes, and host case and port.
- Routes: `tests/integration/test_site_rules_routes.py` covers add, normalisation, move, delete, unknown delete, 422 for a bad domain and a bad rule, the HTMX partial and the guest redirect on both routes. Each of these would fail without the change.
- Gaps: no test for an IPv4-like or hyphen-edge domain (not specified), and no test for the plan's "unnormalisable `{domain}` on delete is a no-op" through the route. The service handles it, and the gap is minor.
- Contract: no Mealie call was added, so no contract test or `FakeMealie` change is needed.
- Not run: contract tests (no `MEALIE_TEST_URL`). No criterion depends on them.
- CI workflows: not changed.

## Follow-ups

Candidate task (optional, low priority): tighten `normalise_domain` (reject all-numeric TLD or IPv4-like input, reject labels that start or end with `-` or exceed 63 characters, optionally IDNA-encode non-ASCII). Make `normalise_url` drop an empty userinfo. Give `rule_for` a one-load variant for T017 and T019 callers.
