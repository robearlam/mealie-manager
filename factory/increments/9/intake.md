# Change Intake — Increment 9

PRD: factory/prds/009-mealie-manager-sandbox.md
Date: 2026-12-08

## Summary

The PRD makes the project ready to run under the factory's OS sandbox (factory decision D-050). The app does not change. With `FACTORY_SANDBOX=1`, each browser test launches its own Chromium with `--single-process` and closes it when the test ends. With the variable unset, the tests keep pytest-playwright's shared browser. `factory/stack.toml` gains a `[sandbox]` table listing the four hosts that installs download from. There are no data, migration, dependency or CI changes. It is one milestone. Turning the sandbox on in `factory.toml` is out of scope and is the human's step after this ships.

## Behaviour Changes

None

The PRD's "Changes to Existing Features" section says "None. No user-facing behaviour changes, and every existing acceptance test keeps running unchanged." No acceptance test may be superseded in this increment. The edit to `tests/browser/conftest.py` is part of new feature 1, and no registered acceptance test lives in `tests/browser/`.

## New Behaviour

1. **Sandbox-safe browser in the browser tests.** When `FACTORY_SANDBOX` is `1`, the browser-test setup adds `--single-process` to the launch options, gives each test a new Chromium and closes it at the end of that test. When it is unset, the browser is pytest-playwright's session-wide one, as today.
   - Today `tests/browser/conftest.py` overrides no Playwright fixture. The plugin's `browser`, `launch_browser` and `browser_type_launch_args` fixtures are all session-scoped, and `page` and `context` are per test on top of `browser`.
   - Needed: a unit test for the launch options (set and unset), and one showing two tests in a row get different browsers with the first closed after its test.
   - Needed: `uv run --locked pytest tests/browser` passing both with and without the variable.
2. **Sandbox hosts in the stack.** `factory/stack.toml` gains `[sandbox]` with `domains = ["pypi.org", "files.pythonhosted.org", "cdn.playwright.dev", "playwright.download.prss.microsoft.com"]` and no `readable` key. The Architecture Review phase's `apply-stack` must accept it. The existing `[validate]`, `[environment]`, `[permissions]` and `[[selftest]]` entries stay as they are.

No new dependencies. Every package source in `uv.lock` is on `pypi.org` or `files.pythonhosted.org`.

## Contract Impact

None

The names involved are the `FACTORY_SANDBOX` variable, the pytest-playwright fixtures `browser`, `browser_type`, `launch_browser` and `browser_type_launch_args`, and `factory/stack.toml`. No acceptance test file refers to the variable, the launch fixtures, the stack file or `tests/browser`.

## Conflicts

None

No part of the PRD clashes with existing behaviour. ADR-001 (install commands) and ADR-003 (browser tests run in Chromium through `pytest-playwright` as part of `test`) both still hold.

## Assumptions

- "`FACTORY_SANDBOX` is `1`" means exactly that value. Unset or any other value gives today's behaviour.
- `--single-process` is added to whatever launch options pytest-playwright already builds (headed, channel, slow motion), not put in their place.
- "Each browser test gets its own Chromium" covers every test in `tests/browser/` that uses a browser. The test files themselves need no edit.
- The two unit tests use stand-in browsers and do not launch Chromium, so they run in `factory/validate test` whatever the environment.
- The PRD calls feature 1's examples "unit tests". Planning decides how they are registered under the project's acceptance-test convention (`tests/acceptance/test_fNN_*.py`, one per PRD example). The third example, running the browser suite both ways, is a check for the build and QA stages rather than a test function.
- Feature 2 is delivered through the Architecture Review phase's `apply-stack`, as the PRD says, not by a task editing the file by hand.
- "Every host the stack's installs and tests download from" is the PRD's list of four. Linux system packages from `playwright install --with-deps` are a CI-only step, outside the sandbox.

## Risks

- **Not proven inside the sandbox.** The sandbox is off until after this increment, so running with `FACTORY_SANDBOX=1` here only shows single-process Chromium works unsandboxed. The PRD leaves the real proof to the next sandboxed run.
- **Setting the variable in a factory session.** The stack's allowed commands start with `uv`. A command that sets `FACTORY_SANDBOX=1` in front of one may be refused, so Planning needs a permitted way to run the browser suite with it set.
- **Fixture scope.** The shared browser is session-scoped and the sandboxed one must be per test. An override that is always per test would silently stop sharing the browser when the variable is unset, which breaks "exactly as today".
- **Single-process Chromium is less robust.** Flows with held requests, background runs and viewport changes may be flaky or crash on close. It supports only one browser context; no current browser test asks for a second one, and later tests must not.
- **Python downloads.** The stack permits `uv python install 3.12*`, which downloads from a host not in the list. In the sandbox it works only if Python 3.12 is already installed. The PRD says "Nothing else is listed", so the list stays at four.
- **Playwright hosts.** If Playwright downloads from or redirects to another host, a sandboxed browser install fails. This cannot be checked until the sandbox is on.
