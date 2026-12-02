# T049 — Check key and Save row: build record

Run: RUN-2026-12-02-T049-BUILD-REV2 (resumption; implementation from RUN-2026-12-02-T049-BUILD,
commit 7a46c87)

## Summary

This run changed no code or tests. Its only commit is this build record, made at the
orchestrator's request after `advance` refused a Build pass with no commit. The run confirmed that the stray file which
parked the task is gone, checked commit 7a46c87 against the plan (templates, CSS, tests and AT-038
match it) and re-ran `factory/validate all`. The work in that commit:

- Check key moved into `partials/provider_status.html`, the area its HTMX reply swaps. It now sits
  directly before Save in one `actions actions-row`, below the status line and Model dropdown. All
  its attributes are kept and it gained `id="provider-check-key"` so htmx restores focus.
- The Change model form's button row has the same `actions-row` class.
- CSS (token variables only): 16px rhythm on the Add form and result area, a row that does not
  stack on phones, equal-width buttons on phones, and no extra bottom margin under the card's row.
- Tests: integration assertions for the swapped reply (good, rejected and blank key) and a browser
  test at 1280px and 375px (row geometry, focus, second press, Enter, Save, Change model).
- No route, service, message, dependency or CI change. No `data-testid` changed.

### Visual check

`factory/validate screens` is not configured (`factory/stack.toml` has only lint, typecheck and
test) and the repo has no screenshot tests, so none was added and nothing was saved to
`factory/screens/`. The first Build run took temporary Playwright screenshots (not repeated in
this run) at 1280px and 375px (unchecked,
at 1280px and 375px (unchecked, rejected key, checked with dropdown, saved card, Change model),
compared them with `factory/design/screens/settings.png`, and then removed the temporary test.

- The mockup predates the model picker, so it binds only for panel, field and button styling.
- Desktop Change model: Save and Cancel are now 40px high and vertically centred beside the
  dropdown field. Before, they stretched to the field's height. This follows from the plan's
  `align-items: center`.

### Note for QA: htmx settle window

htmx binds a swapped-in button about 20ms after it appears (settle delay). Because Check key is now
inside the swapped area, an Enter or click inside that window submits the form natively: htmx takes
the button's `formaction` with the form's target, and the check reply replaces the whole AI
providers section. A browser test that pressed Enter immediately reproduced this. With a 1s pause,
or after waiting for the binding, Enter behaves correctly. The browser test therefore waits until
htmx has bound the new button (it reads `htmx-internal-data`, an htmx internal). A person is very
unlikely to hit the window. It was not changed, since the plan fixes the design. T052 should use
the same wait if it presses the button twice.

### Assumptions and follow-ups

- C5 wording was taken from `factory/increments/5/intake.md` and the AT-038 docstrings, because
  `factory/prd.md` lacks the increment 5 text.
- Resolved: the empty stray file `tests/browser/test_settings_cards.py.shots_note`, which blocked
  advancing, no longer exists (checked with `git status --untracked-files=all` and a directory
  listing).
- `factory/decisions.md` was already modified when both runs started and is not in the commit.

## Files Changed

- `src/mealie_manager/web/templates/partials/provider_status.html`
- `src/mealie_manager/web/templates/partials/provider_add_form.html`
- `src/mealie_manager/web/templates/partials/provider_card.html`
- `src/mealie_manager/web/static/app.css`
- `tests/acceptance/test_f37_button_row.py` (skip markers and the unused `pytest` import removed)
- `tests/integration/test_provider_routes.py`
- `tests/browser/test_settings_cards.py`
- `factory/backlog/acceptance.toml` (AT-038 enabled)

## Validation Evidence

`factory/validate all` in this run: RESULT PASS (3/3).

| Check | Result |
|---|---|
| lint (`ruff check`, `ruff format --check`) | PASS, 215 files already formatted |
| typecheck (`mypy`) | PASS, no issues in 210 source files |
| test (`pytest`) | PASS, 1529 passed, 36 skipped, 9 deselected |

- No validate-fix round was needed in this run.
- History from the first Build run: one validate-fix round (lint PT018 in the new browser test),
  and focused browser runs that failed on the settle window described above until the test waited
  for htmx.
- AT-029 (`test_f28_model_picker.py`) and AT-031 (`test_f30_change_model.py`) were not edited and
  are part of the passing run.
- Contract tests skipped (`MEALIE_TEST_URL` not set).

## Acceptance Tests Enabled

- AT-038, `tests/acceptance/test_f37_button_row.py` (three tests), `enabled = true`.
