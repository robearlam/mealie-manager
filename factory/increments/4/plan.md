# Increment Plan — Increment 4

Date: 2026-12-02

## Overview

The change PRD (004, choose the model from the key's own list) has one milestone, so it becomes
**M5** after M4. It is delivered in five tasks (T040 to T044).

1. **T040** is the foundation and the riskiest part. Removing the fixed model list changes the
   adapters, the provider service, the routes, the fakes and many test fixtures at once, so main
   cannot stay green with less. It delivers Check key, the dropdown, the recommendation module and
   the "no model means AI off" rule. It turns on AT-029 and AT-030.
2. **T041** adds Change model and Choose model on the card (AT-031).
3. **T042** changes the model error messages (AT-032).
4. **T043** is the one-time tag re-read with its Alembic revision (AT-033). It is independent of
   the picker and may run any time.
5. **T044** adds the browser flow and updates the live smoke tests.

Order: T040, then T041, T042 and T043, then T044.

## Acceptance Test Changes

- **New** (all `increment = 4`, milestone M5, in new files, pending until their task):
  - AT-029 C1 Check key and the dropdown, plus the no-model compatibility cases, T040
  - AT-030 N1 recommended model, T040
  - AT-031 C2 Change model, T041
  - AT-032 C3 model errors, T042
  - AT-033 N2 tag re-read, T043
- **Superseded:**
  - AT-019, by AT-029: only `test_f18_provider_valid_key_keeps_the_typed_values` ("Valid" becomes
    "Key accepted — choose a model"). Allowed by the C1 rows of the change intake's Behaviour
    Changes table. T040 removes that test; the rest of the file stays.
  - AT-022, by AT-029: all four tests, replaced by the C1, N1 (AT-030) and C2 (AT-031) examples.
    Allowed by the C1 "AT-022" row. T040 removes the four tests.
  - AT-027, by AT-032: only `test_f26_missing_model_gives_a_clear_message_and_the_plan_still_shows`.
    Allowed by the C3 rows. T042 removes it. `test_f26_web_search_uses_the_chosen_model...` stays.
- **Not superseded:** AT-009 is already superseded (by AT-021 in increment 3). Its test
  `test_f02_valid_key_shows_valid` still expects "Valid", which C1 changes, so T040 removes it and
  AT-029 covers the new status. This is the intake's Conflict 1 and is recorded in
  `factory/decisions.md`. AT-021 stays: its assertions still hold (the add form has no model field
  before a check, and the card assertions are unchanged). The new Model line and Change model
  button are covered by AT-031.

## Tasks

M5: T040 Model list, recommendation and Check key; T041 Change model on the provider card; T042
Model error messages; T043 One-time tag re-read; T044 Model picker browser flow and smoke tests.
Nothing is carried over from earlier milestones.
