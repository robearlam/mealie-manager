# T029 Build record

Run: RUN-2026-12-01-T029-BUILD. Commit: 54942c8 (base 1fd9db6).

## Summary

Restyled the new-plan form (`/`) and the settings page with markup and CSS from the plan, on the T026 base.

- `app.css`: added the components the plan lists, all from tokens: `.lede`, `.hint`, `.panel`, `.field-row`, `.options`/`.option` (selected and disabled tiles through `:has()`), `.choice-group`, `.form-actions`, `.actions`, `.plan-layout`, `.how-plans`, `.sec`/`.sec-intro`, `.pill*`, `.rules`/`.rule`, `.site-add`, `.provider*`, `[aria-invalid="true"]` and `[role="status"][data-status="error"]`, plus the 640px stacking rules. No fixed colours, no new `:focus-visible` rule.
- `plan_new.html` and `plan_form.html`: h1 "Plan your meals", the intro line and the static "How plans are made" aside sit outside the swapped `#plan-form` partial. The form uses a field row, option tiles, the always-shown hint, an actions row, and `aria-invalid` with `aria-describedby` on the start, days and people fields. All ids, names, `data-testid`s, labels and `hx-*` attributes are unchanged.
- The five settings partials and the provider card are now `.sec` blocks (description plus panel) with the planned static copy. Active provider is a disabled pill button that keeps the text "Active". Site rows have Allow/Deny pills.
- `routes/settings.py`: no success flag existed in the view-models, so added `status_state` ("success" or "error"). It comes from `result.ok` for the Mealie connection and for provider save and test. Planning, sites, providers and denied-URLs statuses are set only on success, so they render `data-status="success"` whenever non-empty. Messages and status codes are unchanged.
- Existing test `tests/integration/test_denied_urls_routes.py` asserted the exact tag `<section id="denied-urls">`. Changed it to match the id prefix because the section now carries a class.

## Files Changed

- `src/mealie_manager/web/static/app.css`
- `src/mealie_manager/web/routes/settings.py`
- `src/mealie_manager/web/templates/pages/plan_new.html`, `pages/settings.html` (unchanged content)
- `src/mealie_manager/web/templates/partials/plan_form.html`, `mealie_settings.html`, `ai_providers.html`, `provider_section.html`, `planning_settings.html`, `site_settings.html`, `denied_urls.html`
- `tests/integration/test_plan_routes.py`, `tests/integration/test_settings_routes.py` (new tests), `tests/integration/test_denied_urls_routes.py` (prefix match)

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass, typecheck pass (160 source files), test pass: 1061 passed, 34 skipped, 3 deselected. The skips are pending F14-F17 acceptance tests and contract tests without `MEALIE_TEST_URL`.
- One earlier run failed on `test_clear_returns_the_partial_for_htmx` (exact opening tag). Fixed as described above and re-run green.
- AT-001, AT-002, AT-007, AT-009 and AT-014 ran unchanged and passed within that run.

## Acceptance Tests Enabled

None, as the plan states. No change to `factory/backlog/acceptance.toml`.

## Assumptions and Follow-ups

- **Visual pass not done.** Plan slice 5 (looking at `/` and `/settings` at 1280px and 375px, light and dark, in each listed state, with the keyboard focus check after an `hx-get` swap) was not performed. No browser was driven in this run. The following are untested visually: no horizontal scroll at 375px, 44px tap targets for the pill and quiet buttons, dark-mode contrast of disabled tiles, and htmx focus restore. QA or a follow-up should check them.
- Heights follow `design.md` (40px desktop, 44px phone), not the new-plan mockup's 44px inputs. This is a known visual difference.
- Planner carry-forward: `factory-verify headings` on the plan was not run by the planner. The plan's headings look normal, so I changed nothing.
- Mockup copy differences were not adopted, per the plan Decisions ("People", "Always deny", "Sites", no slots hint, "14 days" as fixed copy).
- No CI workflow changes. No new dependencies.

## Standards Additions

- New ids: `how-heading`, `mealie-heading`, `providers-heading`, `planning-heading`, `sites-heading`, `denied-heading`, and `error-<field>-text` on plan form error messages (`error-start-text`, `error-days-text`, `error-people-text`).
- New attribute: `data-status="success|error"` on `role="status"` elements in settings, and `data-active="true"` on `provider-<name>` cards. `data-rule` was already present.
