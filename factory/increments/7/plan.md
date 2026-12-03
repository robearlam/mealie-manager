# Increment Plan — Increment 7

Date: 2026-12-03

## Overview <!-- required -->

One new milestone, M8, as in the change PRD. Parsing goes first (T060), because the Mealie parser,
food, unit and update shapes are not verified. Then the same-dish drop (T061) and the card
checkboxes (T062). The three are independent. Decisions: ADR-020, ADR-021, ADR-022.

## Acceptance Test Changes <!-- required -->

- **New:** all in M8, each in a new file.
  - AT-054 (T060), AT-051 (T061), AT-052 and AT-053 (T062)
- **Superseded:** None.

The PRD says AT-010, AT-011, AT-012 and AT-035 "gain these examples". The examples are in the new
files; the existing files are not edited.

The new tests rely on fake helpers that the delivering tasks add. Each test file's docstring lists
them.

## Tasks <!-- required -->

| Task | Title | Depends on | Size |
|---|---|---|---|
| T060 | Parse imported ingredients | None | L |
| T061 | Drop same-dish web recipes | None | L |
| T062 | Block or allow a site from the card | None | M |

Nothing is carried over. The contract tests (T060) run only in CI.
