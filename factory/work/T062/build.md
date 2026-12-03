# T062 — Block or allow a site from the card (build)

Run: RUN-2026-12-03-T062-BUILD

## Summary

Pending suggestion cards with a listable site now have two unticked checkboxes.

- "Block <site>" beside Deny puts the site on Always deny, and denies this suggestion and the plan's
  other pending, unimported suggestions from the site (subdomains included). It commits once, through
  `SiteRulesService.add`, which is called last.
- "Always allow <site>" beside Approve and import puts the site on Always allow, committed before the
  import, so it stays when the import or read-back fails.
- Unticked behaviour and the three "already" answers are unchanged. A flag counts only when it
  equals `on`, and is ignored for a host that cannot be listed.
- No schema change, no new dependency, no CI change. All six plan slices are done.

## Files Changed

Commit `1de37d6`.

- `src/mealie_manager/domain/domains.py`: `list_site(url)`
- `src/mealie_manager/messages.py`: `SUGGESTION_DENIED_BLOCKED`
- `src/mealie_manager/services/suggestion.py`: `approve(allow_site)`, `deny(block_site)`
- `src/mealie_manager/services/planning.py`: `SuggestionView.list_site`
- `src/mealie_manager/web/routes/pages.py`: `allow_site` and `block_site` form fields
- `src/mealie_manager/web/templates/partials/plan_grid.html`: the checkboxes
- `src/mealie_manager/web/static/app.css`: stacked action rows, `.card-check`
- `tests/unit/test_domains.py`, `tests/integration/test_suggestion_service.py`,
  `tests/integration/test_suggestion_routes.py`, `tests/browser/test_suggestions.py`
- `tests/acceptance/test_f51_deny_block_site.py`, `tests/acceptance/test_f52_approve_allow_site.py`:
  skip markers and the then-unused `import pytest` removed
- `factory/backlog/acceptance.toml`: AT-052 and AT-053 enabled

`factory/decisions.md` was already modified before this pass and is not in the commit.

## Validation Evidence

| Run | Command | Result |
|---|---|---|
| 1 | `factory/validate all` | FAIL: lint (unused `pytest` imports), typecheck (variable name reuse in the browser test); test PASS |
| 2 | `factory/validate all` | FAIL: lint (format, two missing spaces); typecheck PASS; test PASS |
| 3 | `factory/validate all` | PASS 3/3 |

Final run:

- lint: PASS (241 files formatted)
- typecheck: PASS (no issues in 236 source files)
- test: PASS, 1785 passed, 31 skipped, 12 deselected, 11 warnings. The skips shown in the output
  are contract tests (`MEALIE_TEST_URL` not set).

Screenshots: `test-results/suggestion-cards-1280.png` and `-390.png` were compared with
`factory/design/screens/web-suggestions.png`. The intended difference is that the two actions are
stacked rows with a checkbox beside each. Long site names wrap inside the card, sometimes in the
middle of the name. `factory/validate screens` was not run and no `factory/screens/` image was
added; earlier decisions (T034) record that it is not configured in `factory.toml`.

## Acceptance Tests Enabled

- AT-052 `tests/acceptance/test_f51_deny_block_site.py` (4 tests): pass
- AT-053 `tests/acceptance/test_f52_approve_allow_site.py` (4 tests): pass

## Standards Additions

- `data-testid`: `block-site-<id>`, `allow-site-<id>`
- Form fields: `block_site`, `allow_site`
