# Change PRD — Mealie Manager: tests skip .env files

## Goal

Under the factory's OS sandbox, `.env` files can't be read or even looked at (factory decisions D-050 and D-051). pytest looks at every file at the top of the project when it collects tests, so it stops with "Operation not permitted" on Mealie Manager's `.env` before running a single test. This change makes pytest skip `.env` files, so the suite runs inside the sandbox. Nothing else changes, and the tests keep running exactly as today unsandboxed and in CI.

## Changes to Existing Features

No user-facing behaviour changes, and every existing acceptance test keeps running unchanged. The only change to existing code is pytest's configuration in `pyproject.toml`, covered under New Features.

For example, in a sandboxed factory session today, `uv run --locked pytest` stops at once with `PermissionError: [Errno 1] Operation not permitted: '/Users/…/mealie-manager/.env'` and `1 error`, running no tests. After the change, the same command collects and runs the whole suite, as it does unsandboxed. Unsandboxed and in CI, the output is the same before and after.

## New Features

### 1. pytest skips .env files

`pyproject.toml`'s `[tool.pytest.ini_options]` `addopts` gains `--ignore-glob=.env*`. Every other option stays as it is.

How you'd know it works:
- A unit test reads `pyproject.toml` and checks that `addopts` includes `--ignore-glob=.env*`.
- `uv run --locked pytest` passes, with the same number of tests collected as before the change.
- The factory's next sandboxed run proves it inside the sandbox.

## Compatibility

No breaking changes. No data or migrations change. CI keeps installing and testing as today.

## Stack Changes

None. `factory/stack.toml`'s `[sandbox] domains` stay as they are: since D-051 the factory installs Playwright's browsers itself, so the two Playwright hosts are no longer needed, but they're harmless and AT-057 checks the list.

## Delivery Milestones

One milestone: the one feature.

## Out of Scope

- **Turning the sandbox on.** That's `[sandbox] enabled = true` in `factory.toml`, which only the human changes, after this increment ships.
- **Changes to the app, its UI, CI or the browser tests.**

## Environment

None.
