# Change PRD — Mealie Manager: run under the factory's OS sandbox

## Goal

The factory now runs every session's shell commands in an OS sandbox (factory decision D-050). The sandbox can't read the home folder or reach the network unless the stack says what it needs, and on macOS Chromium can't start in its usual multi-process way inside it. This change makes Mealie Manager ready for that. The stack declares the hosts it installs from, and the browser tests launch a browser the sandbox can run. The app itself doesn't change, and everything keeps working unsandboxed, including in CI.

## Changes to Existing Features

None. No user-facing behaviour changes, and every existing acceptance test keeps running unchanged. The only change to existing code is in the browser-test setup, `tests/browser/conftest.py`, covered under New Features.

## New Features

### 1. Browser tests launch a sandbox-safe browser when FACTORY_SANDBOX is set

When the environment variable `FACTORY_SANDBOX` is `1`, each browser test gets its own Chromium:
- launched with the extra argument `--single-process`
- used for that one test only
- closed when the test ends

That is the only way the tests ran green inside the sandbox in the factory's trial, because single-process Chromium supports only one browser context. When `FACTORY_SANDBOX` is unset (CI, and running the tests by hand), the tests use pytest-playwright's usual shared browser, exactly as today.

How you'd know it works:
- A unit test sets `FACTORY_SANDBOX=1` and checks the launch options the browser-test setup uses include `--single-process`. Unset, they don't.
- A second unit test checks that, with `FACTORY_SANDBOX=1`, two tests in a row each get a different browser, and the first is closed when its test ends.
- `uv run --locked pytest tests/browser` passes both with `FACTORY_SANDBOX=1` and without it. With it, the factory's next sandboxed run proves it inside the sandbox.

### 2. The stack declares what the sandbox must reach

`factory/stack.toml` gains a `[sandbox]` table naming every host the stack's installs and tests download from:
- `pypi.org`
- `files.pythonhosted.org`
- `cdn.playwright.dev`
- `playwright.download.prss.microsoft.com`

Nothing else is listed. `readable` isn't needed: uv is installed outside the home folder, and uv's Pythons are always readable.

How you'd know it works:
- The Architecture Review phase's `apply-stack` accepts the stack.
- `factory/stack.toml` has `domains = ["pypi.org", "files.pythonhosted.org", "cdn.playwright.dev", "playwright.download.prss.microsoft.com"]` under `[sandbox]`.

## Compatibility

No breaking changes. No data or migrations change. CI keeps installing and testing as today.

## Stack Changes

`factory/stack.toml` gains `[sandbox] domains` (Feature 2). No new dependencies.

## Delivery Milestones

One milestone: both features together.

## Out of Scope

- **Turning the sandbox on.** That's `[sandbox] enabled = true` in `factory.toml`, which only the human changes. It happens after this increment ships.
- **Changes to the app, its UI or CI.**
- **Other browsers.** Only Chromium is used.

## Environment

None for CI. In a sandboxed factory session, Playwright's browsers install into the project's own cache (`PLAYWRIGHT_BROWSERS_PATH`, set by the factory), which is why the Playwright download hosts are declared.
