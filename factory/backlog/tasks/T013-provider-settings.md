# T013 — Provider settings
Epic: E5
Milestone: M2
Depends on: T012
Size: L
Priority: 80
Acceptance tests: None

## Summary

Link, test, edit and choose among LLM providers in Settings, and give the app and the test
fixtures one seam for building a finder (PRD feature 2).

## Scope

In scope:
- Alembic revision adding `llm_providers` (`provider` PK, `api_key_enc`, `model`) per ADR-004;
  keys encrypted with the existing `security.encrypt`, rendered masked (`••••abcd`), key inputs
  empty on render. An unreadable stored key shows the existing "Stored key can't be read" message.
- `services/providers.py`: save (key and model), test (a key typed in the form, or the stored key
  when the field is blank), delete, set active, and `active_finder()` returning a finder for the
  active provider or `None`. A blank model saves as "use the provider's default" and the default is
  shown in the editable model field.
- Routes per the design standard: `POST /settings/providers/{provider}`, `/test`, `/delete`,
  `POST /settings/providers/active`; unknown provider names return 404. A settings section and
  partial per provider with `data-testid="provider-<name>-status"` ("Valid", or "<Provider>
  rejected the API key") and `active-provider`. Deleting the active provider clears the active
  setting.
- The seam: `Overrides.finder_factory` (provider, api_key, model) in `main.py`, read from
  `app.state`; `tests/conftest.py`'s `app` fixture wires `fake_finder` through it, and the factory
  records provider, model and key on the fake. `tests/fakes/fake_llm.py` now raises the real
  `LlmAuthError`.
- Integration tests for every route: success, unknown provider, unauthenticated redirect, masking,
  model override persisted, active provider cleared on delete, and a rejected key answered with
  200 and the status message (a failed check is a result, as for Mealie in T003).

Out of scope: calling the finder from a plan (T017) and the plan-page notice
`ai-disabled-notice` (T017).

## Acceptance Criteria

- [ ] A saved key is never rendered in full anywhere in the settings page or logs; only
      `••••` plus the last 4 characters.
- [ ] Testing a key makes exactly one `check_key` call and writes nothing unless Save is pressed.
- [ ] `active_finder()` returns `None` with no active provider and uses the stored model, falling
      back to the provider default when it is blank.
- [ ] The first three tests of `test_f02_llm_providers.py` pass when their skip markers are
      temporarily removed locally (the markers themselves stay until T017, which delivers AT-009).
- [ ] `factory/validate all` passes.

## Notes

The F02 acceptance file is delivered as a whole by T017 because three of its tests need the plan
to call the finder. Do not remove a marker in this task.
