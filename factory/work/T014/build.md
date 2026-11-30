# Build: T014 — URL normalisation and site lists

Run: RUN-2026-11-30-T014-BUILD

## Summary

Implemented the plan's five slices in order.

- `domain/domains.py` (stdlib only): `normalise_url`, `normalise_domain`, `domain_matches`, `url_host`; `SiteRuleKind` added to `domain/models.py`.
- Alembic `0005_site_rules` and ORM `SiteRule`; `SiteRuleRepository` (`all`, `set`, `delete`) in `db/repositories.py`. `delete` uses `session.get` plus `session.delete`, so no `rowcount` type-ignore.
- `services/site_rules.py`: `SiteRulesService` (`list`, `add`, `remove`, `rule_for`), `SiteRuleEntry`, `InvalidSiteRuleError(field)`.
- Web: `SiteRulesDep`, messages `INVALID_DOMAIN`, `INVALID_SITE_RULE`, `SITE_SAVED`, routes `POST /settings/sites` and `POST /settings/sites/{domain}/delete` in `routes/settings.py`, partial `site_settings.html` included by the settings page. `_settings_context` now takes `sites` and every existing handler passes it.
- Slice 5: removed the skip marker on `test_f08_domain_moves_between_lists` locally, it passed (1 passed), and the marker was restored. `git diff` on `tests/acceptance` is empty.

No dependency, CI or `FakeMealie`/`MealieClient` change.

Plan template note: `factory-verify headings plan.md` was not run by me; the plan's Slices, Test Plan, Risks and Decisions sections looked consistent. No problems found.

## Files Changed

New:
- `src/mealie_manager/domain/domains.py`
- `src/mealie_manager/services/site_rules.py`
- `src/mealie_manager/db/migrations/versions/0005_site_rules.py`
- `src/mealie_manager/web/templates/partials/site_settings.html`
- `tests/unit/test_domains.py`
- `tests/integration/test_site_rules_service.py`
- `tests/integration/test_site_rules_routes.py`

Edited:
- `src/mealie_manager/domain/models.py`
- `src/mealie_manager/db/models.py`
- `src/mealie_manager/db/repositories.py`
- `src/mealie_manager/web/deps.py`
- `src/mealie_manager/web/messages.py`
- `src/mealie_manager/web/routes/settings.py`
- `src/mealie_manager/web/templates/pages/settings.html`
- `tests/integration/test_migrations.py` (head revision is now `0005`; `site_rules` added to the expected tables and columns; an empty `site_rules` table is checked after upgrade)

## Validation Evidence

- `uv run pytest tests/unit/test_domains.py -q`: 46 passed.
- `uv run pytest tests/acceptance/test_f08_site_lists.py -k moves -q` (marker removed locally, then restored): 1 passed.
- `factory/validate all` round 1: typecheck failed on `str | None` in a new test, and 3 tests failed because the migration tests expected head `0004`. Fixed.
- `factory/validate all` round 2: one failure left, the expected-tables set in `test_migrations.py` lacked `site_rules`. Fixed.
- `factory/validate all` round 3 (final):
  - lint: PASS (ruff check and format, 130 files)
  - typecheck: PASS (mypy strict, 125 source files)
  - test: PASS (724 passed, 41 skipped; contract tests skip without `MEALIE_TEST_URL`, pending acceptance tests skipped)
  - RESULT: PASS (3/3)

## Acceptance Tests Enabled

None. The plan lists no PRD acceptance tests for T014 (T017 and T019 deliver the F08 ones). `test_f08_domain_moves_between_lists` was checked locally and its `@pytest.mark.skip` marker is unchanged in the commit.

Assumptions and follow-ups:
- `SiteRulesService.list` shadows the builtin inside the class body; mypy and ruff accept it, as no method in the class uses `list[...]` after it.
- `normalise_url` keeps userinfo and port as written, and `normalise_domain` rejects ports, per the plan.
- T017 and T019 consume `rule_for` and `url_host`.
