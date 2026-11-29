# T003 — Mealie connection settings
Epic: E2
Milestone: M1
Depends on: T002
Size: M
Priority: 80
Acceptance tests: AT-001

## Summary

The user enters the Mealie base URL and API key, tests the connection, and saves it only when it
works (PRD feature 1).

## Scope

In scope:
- `clients/mealie.py` `MealieClient` with the connection check (version and recipe count), typed
  errors for 401, unreachable and other failures, timeouts per the design standard; the matching
  `FakeMealie` handlers.
- Encryption of the API key at rest with a key derived from the secret key (Fernet-style),
  masked display (`••••` + last 4); settings service; settings page section for Mealie.
- `POST /settings/mealie/test` (test only) and `POST /settings/mealie` (test, then save only on
  success); status in `data-testid="mealie-status"` with the PRD's exact messages:
  "Connected" plus version and recipe count, "Mealie rejected the API key (401)",
  "Could not reach Mealie at <url>".
- Fixture `logged_in_client` (authed client with the Mealie connection saved against
  `fake_mealie`).
- A contract test for the connection methods (skips without `MEALIE_TEST_URL`) and the contract
  conftest described in the testing standard.

Out of scope: recipe listing, LLM providers.

## Acceptance Criteria

- [ ] AT-001: skip markers removed from `test_f01_mealie_connection.py`; all pass.
- [ ] The key is never rendered in full or logged; a saved key shows `••••` and its last 4.
- [ ] A failed test never writes the settings.
- [ ] An undecryptable stored key (changed secret) shows a clear message instead of a crash.
- [ ] `factory/validate all` passes.

## Notes

Mealie camelCase stays inside `clients/mealie.py`.
