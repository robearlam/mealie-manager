# ADR-024: A sandbox-safe browser in the browser tests, and the stack's sandbox hosts

Date: 2026-12-08

## Status

Accepted (RUN-2026-12-08-PROJECT-ARCHREV). Amends ADR-003 (browser level).

## Context

The factory runs shell commands in an OS sandbox (factory decision D-050). Inside it on macOS,
Chromium starts only with `--single-process`, and single-process Chromium supports only one
browser context, so a browser shared across tests does not work. Outside the sandbox (CI, running
by hand) the tests must behave as they do today. pytest-playwright's `browser_type_launch_args`,
`launch_browser` and `browser` fixtures are session-scoped; `context` and `page` are per test.

The sandbox also reaches only the hosts the stack names.

## Decision

`tests/browser/conftest.py` overrides two plugin fixtures. "Sandboxed" means the environment
variable `FACTORY_SANDBOX` is exactly `1`.

- `browser_type_launch_args` (session scope) takes the plugin's fixture of the same name. When
  sandboxed it returns a copy with `--single-process` appended to `args`, keeping every other
  option (headed, channel, slow motion). Otherwise it returns the plugin's value unchanged.
- `browser` uses pytest's dynamic scope: a callable `(fixture_name, config)` returning
  `"function"` when sandboxed and `"session"` otherwise. Its body is the plugin's: call
  `launch_browser()`, yield the browser, close it.
- The variable is read inside the scope callable and the fixture bodies, never stored at module
  import, so a test can switch it for an inner pytest session.
- Tests of this setup run an inner pytest session that imports these two fixtures from
  `tests.browser.conftest` and overrides `launch_browser` with a stand-in. They launch no
  Chromium. The two fixture names are the whole interface; there is no separate helper module.

`factory/stack.toml` gains `[sandbox] domains` with `pypi.org`, `files.pythonhosted.org`,
`cdn.playwright.dev` and `playwright.download.prss.microsoft.com`. No `readable` key. The stack's
validate commands, environment, permissions and self-tests do not change.

## Consequences

- Unsandboxed, one Chromium still serves the whole session. Sandboxed, each browser test pays for
  its own launch.
- A browser test may use only one browser context: no second `new_context()` call. No fixture
  wider than function scope may depend on `browser`, or the sandboxed run fails with a scope
  mismatch.
- No permitted factory command sets `FACTORY_SANDBOX`. In this increment the sandbox is off, so
  `uv run --locked pytest tests/browser` runs without the variable, and the fixture tests cover
  the sandboxed branch with stand-ins. The full browser suite with the variable set is proven by
  the first sandboxed run, as the PRD says, or by running it by hand. Until then it is reported
  as not run.
- `uv python install` downloads from a host that is not listed, so a sandboxed session needs
  Python 3.12 already installed.

## Alternatives Considered

- **A function-scoped `browser` override always:** simpler, but it stops sharing the browser
  when unsandboxed.
- **Define the override only if the variable is set at import (`if` around the fixture):** the
  setting is fixed at first import, so a test cannot exercise both branches.
- **Override `page` to launch its own browser:** the plugin's context handling and artifacts
  recorder hang off `browser`, so `page` would have to re-implement them.
- **`--browser-channel` or `addopts` flags:** not conditional on the variable.
- **A permission rule for the command prefixed with the variable:** it widens the stack beyond
  what the PRD asks for; the PRD already leaves the real proof to the first sandboxed run.
