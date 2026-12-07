# Architecture Review — Increment 9

Date: 2026-12-08

## Summary

The architecture holds. The app, its data, dependencies and CI do not change. ADR-001 (install
commands) and ADR-003 (browser tests in Chromium through `pytest-playwright`) still stand. One
new testing decision, ADR-024, covers the browser under the factory's sandbox, and the stack
gains its sandbox hosts.

| Behaviour | Decision |
|---|---|
| `--single-process` and a browser per test when `FACTORY_SANDBOX=1`; shared browser otherwise | ADR-024 |
| `[sandbox] domains` in `factory/stack.toml` | ADR-024, applied in this phase |

Notes for planning:

- Feature 2 is already in `factory/stack.toml`; no task edits it. It takes effect when
  `apply-stack` accepts it as this phase advances.
- Feature 1 is a change to `tests/browser/conftest.py` only, plus its tests. ADR-024 fixes the
  seam the tests use: the `browser` and `browser_type_launch_args` fixtures, run in an inner
  pytest session with a stand-in `launch_browser`.
- The intake's risk about running the browser suite with the variable set is not solved by a
  permission change. Build and QA run `uv run --locked pytest tests/browser` without it, and
  report the run with `FACTORY_SANDBOX=1` as not run unless it was actually run. The PRD leaves
  the proof of that run to the first sandboxed factory run. By hand it is
  `FACTORY_SANDBOX=1 uv run --locked pytest tests/browser`.

## ADR Changes

- New: `ADR-024-sandbox-safe-browser-in-browser-tests.md`. Amends ADR-003.
- ADR-003: Status notes the amendment; still Accepted. Nothing is superseded.

## Contract Impact

None

## Stack Changes

- `factory/stack.toml` gains `[sandbox] domains = ["pypi.org", "files.pythonhosted.org",
  "cdn.playwright.dev", "playwright.download.prss.microsoft.com"]`, with no `readable` key.
- `[validate]`, `[environment]`, `[permissions]` and `[[selftest]]` are unchanged.

## Standards Changes

- `testing-standard.md`: new "Sandboxed browser" section (ADR-024).
- `AGENTS.md`: a browser test uses one browser context only (ADR-024).
