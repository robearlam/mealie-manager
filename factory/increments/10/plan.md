# Increment Plan — Increment 10

Date: 2026-12-08

## Overview

One milestone, M11 (Tests skip .env files), as the change PRD says, with one task. The design is
ADR-025: one new option in `pyproject.toml`'s pytest `addopts`. The app does not change.

## Acceptance Test Changes

- **New:** AT-059 (`test_f58_env_ignore.py`, M11, T066). It is the PRD's "unit test", registered
  as an acceptance test. The PRD's other two examples, the full pytest run with the same number of
  tests collected and the factory's next sandboxed run, are checks, not test functions.
- **Superseded:** None.

## Tasks

- T066 — Make pytest skip .env files (S).

Nothing is carried over.
