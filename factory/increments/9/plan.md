# Increment Plan — Increment 9

Date: 2026-12-08

## Overview

One milestone, M10 (Ready for the factory's sandbox), as the change PRD says, with one task. The
design is ADR-024. The `[sandbox]` hosts are already in `factory/stack.toml` from the Architecture
Review, so T065 only changes `tests/browser/conftest.py` and turns the tests on.

## Acceptance Test Changes

- **New:** AT-057 (`test_f56_sandbox_browser.py`, M10, T065) and AT-058
  (`test_f57_sandbox_hosts.py`, M10, T065). The new shared fake `tests/fakes/fake_browser.py`
  stands in for the browser launch. The PRD's third example, the browser suite run both ways, is a
  check in T065, not a test function.
- **Superseded:** None.

## Tasks

- T065 — Launch a sandbox-safe browser in the browser tests (S).

Nothing is carried over.
