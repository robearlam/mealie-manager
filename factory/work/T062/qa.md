# T062 — Block or allow a site from the card (QA)

Run: RUN-2026-12-04-T062-QA-REV3

## Verdict

Pass With Minor Issues

Full re-review of commit `1de37d6` against base `a8600b3`. There are no blocking issues.

`factory/validate all` was run in this QA run and passed 3/3 (1785 passed, 31 skipped,
12 deselected). The visible skips are contract tests (`MEALIE_TEST_URL` not set).

`factory/decisions.md`, damaged by an earlier QA run, is intact after the repair in `2c6816f`: against
the base commit it only adds lines (the T062 plan section and two T062 QA resolutions). No stray file
remains in `factory/work/T062/`.

Check not run: `factory/validate screens` answers "screens: not configured in factory.toml
[validate]", so there is no `factory/screens/` image. The mockup comparison (criterion 7 below) used
the browser test's screenshots from this run (`test-results/suggestion-cards-1280.png` and
`-390.png`). Dark mode was not viewed.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| 1. AT-052 and AT-053 enabled and pass | Met | Both `enabled = true` in `acceptance.toml`; the two test files only lose the skip markers and the unused `import pytest`; suite passes |
| 2. Checkboxes sent with and without JavaScript | Met | Plain inputs inside the existing `method="post"` and `hx-post` forms; AT-052/053 post plainly, the browser test posts through HTMX |
| 3. A host that is not a valid list entry has no checkbox | Met | `{% if item.list_site %}` in `plan_grid.html`; `test_a_host_that_cannot_be_listed_has_no_checkbox_and_changes_no_list`, `test_list_site`. The doubled-`www.` edge is issue 1 |
| 4. The "already" answers change no list and no other suggestion | Met | All early returns in `deny` and `approve` come before a flag is read; `test_ticked_deny_that_is_refused_changes_nothing`, `test_ticked_approve_of_a_decided_suggestion_changes_no_list` |
| 5. Ticked Deny leaves a read-back-waiting suggestion and denies subdomain matches | Met | `imported_slug is None` filter and `domain_matches` in `_deny_and_block`; `test_blocking_leaves_unread_imports_and_other_plans_pending`, `test_blocking_a_site_denies_its_subdomains_and_nothing_else` |
| 6. A failed read-back keeps the allow entry | Met | `SiteRulesService.add` commits before `_import_and_apply`; `test_ticked_approve_with_a_failed_read_back_still_allows_the_site` |
| 7. Browser flow covers a ticked checkbox; screen matches the mockup at desktop and phone width | Met (screenshots from the browser test) | `tests/browser/test_suggestions.py` ticks both and checks both entries in Settings. Card layout, hierarchy, buttons and colours match `web-suggestions.png`; the stacked action rows are the planned difference. Label wrapping is issue 2 |
| 8. `factory/validate all` passes | Met | 3/3 in this run |

Plan criteria: unticked behaviour is unchanged (unticked AT-052/053 examples); decided cards have no
checkbox (`test_decided_cards_have_no_site_checkboxes`); a narrower entry survives
(`test_blocking_keeps_a_narrower_entry`); 44px touch targets at 390px are asserted in the browser
test. The exception to "only the exact `<site>` entry is added" is issue 1.

Design and standards: the code follows the plan and ADR-022. The request sends only a flag and the
site comes from the stored URL. In ticked Deny, `SiteRulesService.add` is last and is the only
commit. No schema, dependency or workflow change (no `.github/` file in the diff). The test ids match
the design standard.

## Correctness Pass Findings

1. Doubled `www.` (`domains.py:77`): **confirmed**, including the HTTP 500. Traced in the code, not
   executed. Medium, non-blocking. See issue 1.
2. "Block <site>" on a card waiting for read-back (`plan_grid.html:102`): behaviour **confirmed**;
   **spec question**. ADR-022 and the plan decision require it. See issue 3. The resolution is already
   in the decision log, so it is not recorded again.

Earlier findings: the split site name is confirmed (issue 2). Ticked Deny of a broad site denying
cards under a narrower allow entry is a spec question (issue 4), also already in the decision log.

## Issues

1. **Medium, non-blocking — a host starting `www.www.` is stripped twice** (`domains.py:77`,
   `services/site_rules.py:37`). `list_site` removes one `www.`, then `SiteRulesService.add`
   normalises again and removes another.
   - `https://www.www.com/r`: the card offers `www.com`. Ticked Approve or Deny calls `add`, which
     reduces it to `com` and raises `InvalidSiteRuleError`. The suggestion routes do not catch it, so
     the answer is HTTP 500. No partial state is left: for Approve, `add` raises before
     `_import_and_apply`, so nothing is imported or listed; for Deny, the status and denied-URL
     changes are not committed and are rolled back when the request session closes. Unticked Approve
     and Deny still work.
   - `https://www.www.example.com/r`: the card and message say `www.example.com`, but `example.com`
     is stored, which is broader than the label. The filter for other pending cards still uses
     `www.example.com`.
   - Doesn't block: it needs a host with a doubled `www.`, far outside normal use, and the failing
     case corrupts nothing.
2. **Medium, non-blocking — long site names split mid-name** (`app.css`, `.card-check`). The "Always
   allow <site>" label shares a row with the wide Approve button, and `overflow-wrap: anywhere`
   breaks the domain: `cooking.example` / `.com` at 1280px and `cooking.example.co` / `m` at 390px.
   Doesn't block: the whole name stays readable, inside the card and beside its button.
3. **Spec question, non-blocking — "Block <site>" on a card waiting for read-back never blocks**
   (`plan_grid.html:102`). Ticked Deny answers "Already imported, so it can't be denied", the site is
   not added and other pending cards stay. ADR-022 puts the checkboxes on pending cards and says the
   "already" answers change nothing.
4. **Spec question, non-blocking — blocking a broad site denies cards under a narrower allow entry**
   (`services/suggestion.py:387`). With `m.x.com` on Always allow, ticked Deny of `x.com` still
   denies a pending `m.x.com` card and records its URL. ADR-022 specifies `domain_matches`.

## Test Coverage Review

Each criterion has a test that would fail without the change: unit tests for `list_site`, service
tests for deny scope, refusals, narrower entries and failed read-back, route tests for unlistable
hosts, other flag values, decided cards and the unauthenticated redirect, AT-052/053 for the PRD
examples, and the browser flow for HTMX and layout. The new tests use the shared fakes. No earlier
assertion was removed or weakened; the browser test only gained steps.

Gaps, none blocking:

- No test for a doubled `www.` host (issue 1).
- The browser layout checks cover overflow, alignment and height, not where a label wraps, and use
  only 1280px and 390px (issue 2).

## Follow-ups

One candidate follow-up task, "Tidy the site checkboxes":

- Make `list_site` and the stored list entry agree for repeated `www.` prefixes, so that normalising
  twice gives the same result and no ticked action can raise. Add unit and route tests (issue 1).
- Give the card checkbox label enough width, or break the site name only at dots (issue 2).
