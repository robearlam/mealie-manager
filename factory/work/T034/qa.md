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
- HTMX Test returns only the status wrapper: met. `_handle` has a `wrapper_only` branch for the success, 401, unreachable and 422 cases. AT-019 tests assert no `<input` or `<form` and no key. The non-HTMX Test is unchanged.
- Provider add form with picker, no model or active field: met (AT-021 test 1).
- Provider card: met. `provider-card`, `provider-name`, `provider-key-mask`, `provider-model`, `provider-remove`, `provider-<name>-status`. A second provider is refused with 422 and `error-provider`.
- `GET /settings/providers` and `GET /settings/providers/{provider}/remove`: met. Unknown provider gives 404, nothing is written, classification cache rows are kept.
- HTMX provider Test returns only the `provider-test-result` wrapper: met. A missing key gives 422 with `Enter the API key`.
- Cancel changes nothing, and each new route has an unauthenticated 303 test: met (`test_settings_cards.py`).
- Layout, tokens and 44 px targets: partly verified by reading `app.css` (tokens only, `min-height: 44px` on phones). The visual comparison against `settings.png` was not run (see Issues).
- `factory/validate all`: met (reproduced).
- AT-019, AT-020 and AT-021 are enabled; only skip markers and the unused `import pytest` were removed, no assertion changed. AT-001, AT-009 and AT-022 files are untouched and pass.
- No `.github/` change.

## Correctness Pass Findings

- (a) Linked provider with an unreadable key shows the add form, so no Remove. Confirmed. It follows the plan's recorded decision, so it is a spec question and non-blocking. It only happens after the secret key changes. Recorded in `factory/decisions.md`.
- (b) Rejected. `_provider_response(wrapper_only=True)` is only reached from `check_provider_key`, where `provider_spec` already 404s unknown names, so the `next()` cannot raise. The Test path never returns `refused`, and Save does not pass `wrapper_only`.
- (c) Confirmed, nit. A saved URL with a missing or unreadable key shows the form with no Remove. Saving a new key recovers it. Same category as (a).
- (d) Confirmed by grep. `PROVIDER_NOT_LINKED` is unused. Nit.
- (e) Rejected as a defect, kept as a nit. Remove and Cancel are real `<a href>` links to GET pages, chosen for no-JS degradation. The confirming action is a real submit button.

## Issues

1. **Medium, non-blocking.** The visual check against `factory/design/screens/settings.png` was not done. Build skipped the slice-5 screenshots, and `factory/validate screens` fails here with "not configured in factory.toml [validate]". This check is listed as not run; the layout and tokens criterion depends on it. Why not blocking: no mismatch is evidenced, the CSS uses tokens only, and the mockup has no card for these states. It must be done before the milestone closes.
2. **Medium, non-blocking.** An unreadable stored key (provider, or Mealie with a URL) leaves no Remove control (findings a, c). Edge case after a secret-key change, and it follows the plan's recorded decision.
3. **Low, non-blocking.** `PROVIDER_NOT_LINKED` is unused.
4. **Low, non-blocking.** The provider picker needs JavaScript. Without it the form posts to the preselected provider. Recorded in the plan.

## Test Coverage Review

- Each criterion has a test that fails without the change: 15 acceptance tests across AT-019, AT-020 and AT-021, and `test_settings_cards.py` (card and form states, Cancel row snapshots, delete keeps plans, unauthenticated 303s). `test_settings_routes.py`, `test_provider_routes.py` and `test_settings_service.py` cover HTMX wrapper-only responses, `?provider=` preselection, 404 on an unknown provider, and service delete (idempotent, URL and key only).
- Existing tests changed only for renamed test ids and the card layout.
- Gaps, non-blocking: no test for the unreadable-key provider card path beyond the Mealie one, and nothing visual.

## Follow-ups

Candidate follow-up task: "Settings states follow-up". (1) Run the screenshot comparison of `/settings` in the form, card and prompt states, at 1280 px and 375 px, light and dark, against `settings.png`, or configure `factory/validate screens`. (2) Offer Remove when a stored key is unreadable (provider and Mealie). (3) Delete `PROVIDER_NOT_LINKED`.
