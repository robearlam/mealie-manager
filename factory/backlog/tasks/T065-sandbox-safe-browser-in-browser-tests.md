# T065 — Launch a sandbox-safe browser in the browser tests
Epic: E25
Milestone: M10
Depends on: None
Size: S
Priority: 100
Acceptance tests: AT-057, AT-058

## Summary

With `FACTORY_SANDBOX=1`, each browser test gets its own `--single-process` Chromium. Otherwise the
tests share pytest-playwright's browser, as today (PRD 009, ADR-024).

## Scope

In scope:
- `tests/browser/conftest.py` overrides `browser_type_launch_args` and `browser` as ADR-024 sets out.
- Turning on AT-057 and AT-058.

Out of scope: any change to `src/`, the browser test files, CI, `factory/stack.toml` (its
`[sandbox]` table is already there from the Architecture Review) or `factory.toml` (turning the
sandbox on is the human's step); other browsers; a permission rule or helper to set the variable.

## Acceptance Criteria

- [ ] AT-057 and AT-058 are enabled and pass.
- [ ] With `FACTORY_SANDBOX` exactly `1`, `--single-process` is appended to the plugin's launch
      options, and each test's browser is launched for it and closed when it ends.
- [ ] Unset or any other value: the launch options are the plugin's, and one browser serves the
      session.
- [ ] The variable is read in the scope callable and the fixture bodies, not at module import.
- [ ] `uv run --locked pytest tests/browser` passes without the variable.
- [ ] The run with `FACTORY_SANDBOX=1` is reported as not run unless it was actually run (ADR-024).
- [ ] No file in `tests/browser/` other than `conftest.py` changes.
- [ ] `factory/validate all` passes.

## Notes

AT-057 runs an inner pytest session in a subprocess that imports the two fixtures from
`tests.browser.conftest`, with the stand-in `launch_browser` from `tests/fakes/fake_browser.py`.
No Chromium starts. The harness was checked against a throwaway copy of the ADR-024 fixtures.
AT-058 already holds; it only needs its skip marker removed.

By hand, the sandboxed branch with real Chromium is
`FACTORY_SANDBOX=1 uv run --locked pytest tests/browser`.
