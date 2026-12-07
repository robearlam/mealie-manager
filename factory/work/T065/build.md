# Build Record — T065: Launch a sandbox-safe browser in the browser tests

Task: T065
Run: RUN-2026-12-08-T065-BUILD
Date: 2026-12-08

## Summary

Added the two fixture overrides from ADR-024 to `tests/browser/conftest.py`, as the plan describes:

- `browser_type_launch_args` returns the plugin's options unchanged, or, with `FACTORY_SANDBOX=1`,
  a copy with `--single-process` appended to `args`.
- `browser` has a callable scope: `function` when sandboxed, `session` otherwise.

The variable is read inside `_sandboxed()` at call time; no module-level variable holds it. No
change to the app, CI, `factory/stack.toml`, `factory.toml` or `tests/fakes/fake_browser.py`.

The scope callable's parameter names (`fixture_name`, `config`), unchecked at Plan, were confirmed
in the installed pytest: `_eval_scope_callable` passes both as keyword arguments.

**The `tests/browser` run with `FACTORY_SANDBOX=1` against real Chromium was not run.** The
sandboxed branch is shown only by AT-057, which uses the stand-in `launch_browser`.

## Files Changed

- `tests/browser/conftest.py` — the two fixture overrides and their two private helpers
- `tests/acceptance/test_f56_sandbox_browser.py` — removed four skip markers
- `tests/acceptance/test_f57_sandbox_hosts.py` — removed the skip marker and the unused
  `import pytest`
- `factory/backlog/acceptance.toml` — AT-057 and AT-058 `enabled = true`

## Validation Evidence

| Command | Result |
|---|---|
| `uv run --locked pytest tests/acceptance/test_f56_sandbox_browser.py tests/acceptance/test_f57_sandbox_hosts.py -v` | 6 passed, 0 skipped |
| `uv run --locked pytest tests/browser --setup-show` | `browser` set up with session scope (`SETUP S browser`), so the unsandboxed branch |
| `uv run --locked pytest tests/browser -q` | 34 passed, 1 warning |
| `factory/validate all` | PASS (3/3): lint passed (253 files formatted); typecheck passed (248 source files); test 1922 passed, 21 skipped, 12 deselected, 11 warnings |

Skips shown in the `factory/validate all` output are contract tests (`MEALIE_TEST_URL` is not set).

Not run: `FACTORY_SANDBOX=1 uv run --locked pytest tests/browser`.

## Acceptance Tests Enabled

- AT-057 `tests/acceptance/test_f56_sandbox_browser.py` (five test cases) — pass
- AT-058 `tests/acceptance/test_f57_sandbox_hosts.py` (one test case) — passes

## Assumptions and Follow-ups

- The first sandboxed factory run has to prove that single-process Chromium handles the real browser
  flows (PRD 009; plan Risks).

## Standards Additions

None. The testing standard already describes the sandboxed browser (ADR-024).
