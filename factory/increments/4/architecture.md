# Architecture Review — Increment 4

Date: 2026-12-02

## Summary

The existing architecture holds. Ports, adapters, the provider service, settings cards and HTMX
wrappers, and the library refresh all stay. Three things change: the build-time model list is
replaced by the key's own model list with a pure recommendation module (`domain/modelchoice.py`);
the model error messages and a new 400 error are added; and a one-time full tag re-read is added to
planning, tracked by a flag in `app_settings`. The intake's conflict resolutions are applied: a
save with no model still checks the key and stores `NULL`; `NULL` means AI is off (the lazy pick of
ADR-011 is removed). Test fixtures and the `link_provider` helper must move to the new flow (setup
only). The registry question about AT-009 (intake Conflict 1) is a registry matter and is left for
the orchestrator.

## ADR Changes

- New ADR-014 (user-chosen model from the key's list; routes, errors, `ModelInfo`, one-time tag
  re-read, migration `0008_tags_reread_flag.py`).
- ADR-011 Status: the "Chosen model" rules are superseded by ADR-014 (the ADR is otherwise intact).
- ADR-007 and ADR-013 Status lines note the amendment. No ADR is deleted.

## Stack Changes

None. No dependency, service, environment, permission or self-test change.

## Standards Changes

- `AGENTS.md`: the model is chosen by the user, with no model names in code.
- `factory/standards/design-standard.md`: status text, new `data-testid`s, new routes
  (`/settings/providers/{provider}/model`), the LLM contract line, and the new column.
