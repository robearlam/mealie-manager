# T034 QA Review: Settings cards and input retention

Run: RUN-2026-12-01-T034-QA. Base 82bb205..HEAD.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and tests pass (1258 passed, 84 skipped, 3 deselected). No blocking issue found. Unresolved: the visual comparison against `settings.png` could not be run (see Issues).

## Acceptance Criteria Review

- Mealie card (`mealie-card`, `mealie-url`, `mealie-key-mask`, `mealie-remove`, Test button, `mealie-status`, no inputs): met. `mealie_settings.html` renders the card when `base_url and masked_key`. Tests: `test_f19_saved_connection_is_a_card_without_inputs`, `test_settings_cards.py`.
- Form when nothing is saved or the key is unreadable: met. Inputs are `type=password` with `value=""`. `test_unreadable_stored_key_renders_the_form_with_the_message` and `test_f19_invalid_key_keeps_the_form_and_saves_nothing` cover it.
- `GET /settings/mealie`, `GET /settings/mealie/remove`, `POST /settings/mealie/delete`: met. The remove route writes nothing, and delete calls `clear_mealie_connection` (URL and key only). Tests cover Cancel with row snapshots, plans and suggestions kept, and `Connect Mealie in Settings first` after delete.
- Bodyless `POST /settings/mealie/test`: met. `check_mealie_connection` substitutes the saved URL when both fields are blank. With nothing saved it falls through to the existing 422.
- HTMX Test returns only the status wrapper: met. `_handle` has a `wrapper_only` branch for the success, 401, unreachable and 422 cases. `mealie_status.html` is `<p id="mealie-test-result" ...>`. AT-019 tests assert no `<input` or `<form` and no key. The non-HTMX Test is unchanged.
- Provider add form with picker, no model or active field: met. `provider_add_form.html` has a `<select data-testid="provider-picker">` with one option per registry entry. AT-021 test 1 passes.
- Provider card: met. `provider-card`, `provider-name` (display name only), `provider-key-mask`, `provider-model` (model alone), `provider-remove`, `provider-<name>-status`. A second provider is refused with 422 and `error-provider`.
- `GET /settings/providers` and `GET /settings/providers/{provider}/remove`: met. An unknown provider gives 404 and nothing is written. The confirm action is the existing `/delete`, and classification cache rows are kept (tested).
- HTMX provider Test returns only the `provider-test-result` wrapper: met. A missing key gives 422 with `Enter the API key` in the wrapper.
- Cancel changes nothing, and each new route has an unauthenticated 303 test: met (`test_settings_cards.py`).
- Layout, tokens and 44 px targets: partly verified by reading `app.css`. The new rules use only token variables for colour, radius and spacing. Mobile rules set `min-height: 44px`. The visual comparison against `settings.png` was not run (see Issues).
- `factory/validate all`: met (reproduced).
- Acceptance tests AT-019, AT-020 and AT-021 are enabled, and `acceptance.toml` is flipped. The diff of the three acceptance files shows only the `@pytest.mark.skip` lines and the now-unused `import pytest` removed. No assertion changed. AT-001, AT-009 and AT-022 files are untouched, and they pass.
- No `.github/` change.

## Correctness Pass Findings

- (a) Linked provider with an unreadable key shows the add form, so there is no Remove. Confirmed as described. `_providers_context` sets `card=None` when `key_unreadable`. A same-provider re-save is allowed (`save()` only refuses a different provider), but the user needs a valid key for that provider, and changing the picker to another provider gets "already linked". It follows the plan's recorded decision, so it is a spec question and non-blocking. It happens only after the secret key changes. Recorded in `factory/decisions.md`.
- (b) Rejected. `_provider_response(wrapper_only=True)` is only reached from `check_provider_key`, and `provider_spec(provider)` there already 404s unknown names. The view always exists, so the `next()` cannot raise. The Test path never returns `refused`; only Save can, and Save does not pass `wrapper_only`.
- (c) Confirmed, nit. A saved URL with a missing or unreadable key shows the form with no Remove. The form carries the URL, and a Save replaces the key, so it is recoverable. It is the same category as (a). Non-blocking.
- (d) Confirmed by grep. `PROVIDER_NOT_LINKED` is defined in `messages.py:26` and used nowhere. Build disclosed it. Nit.
- (e) Rejected as a defect, kept as a nit. Remove and Cancel are real `<a href>` links to GET pages, and the design plan chose them deliberately for no-JS degradation. A screen reader announces them as links, which matches the navigation they perform. The confirming action is a real `<button type="submit">`.

## Issues

1. **Medium, non-blocking.** The visual check against `factory/design/screens/settings.png` was not done. Build skipped the plan's slice-5 screenshots. `factory/validate screens` fails here with "not configured in factory.toml [validate]", so QA could not run it either. This check is listed as not run. Criteria that depend on it: the layout and tokens criterion (mockup match at desktop and phone width, light and dark). Why not blocking: the bar makes a visual mismatch blocking only when it is clear. No mismatch is evidenced, the CSS uses tokens only, the mockup has no card for these states, and the plan says the cards follow the section look. It must still be done before the milestone closes.
2. **Medium, non-blocking.** An unreadable stored key (a provider, or a Mealie connection with a URL) leaves no Remove control (finding a, c). Edge case after a secret-key change, and it follows the plan's recorded decision.
3. **Low, non-blocking.** `PROVIDER_NOT_LINKED` is unused. Remove it or keep it for later.
4. **Low, non-blocking.** The provider picker needs JavaScript. Without it the form posts to the preselected provider. This is recorded in the plan.

## Test Coverage Review

- Each criterion has a test that fails without the change: the acceptance tests (15 across three files) and `test_settings_cards.py` (card and form states, Cancel row snapshots, delete keeps plans, unauthenticated 303s on the new routes). `test_settings_routes.py`, `test_provider_routes.py` and `test_settings_service.py` cover HTMX wrapper-only responses, `?provider=` preselection, 404 on an unknown provider, and service delete (idempotent, clears URL and key only).
- Updated existing tests only changed to the new test ids (`provider-key-mask`, `mealie-key-mask`) and the card layout. The browser test line change is a test id rename.
- Gap: no automated test for the unreadable-key provider card path beyond the Mealie one, and nothing visual. Both are non-blocking.

## Follow-ups

Candidate follow-up task: "Settings states follow-up". (1) Run the screenshot comparison of `/settings` in the form, card and prompt states, at 1280 px and 375 px, light and dark, against `settings.png` (or configure `factory/validate screens`). (2) Offer Remove when a stored key is unreadable (provider and Mealie). (3) Delete `PROVIDER_NOT_LINKED`.
