# QA Review — T065: Launch a sandbox-safe browser in the browser tests

Task: T065
Run: RUN-2026-12-08-T065-QA

## Verdict

Pass With Minor Issues

No blocking issues. The two items under Issues are spec questions from the correctness pass.

`factory/validate all` reproduced: lint pass (253 files formatted), typecheck pass (248 source files), test pass (1922 passed, 21 skipped, 12 deselected). I also ran `uv run --locked pytest tests/browser -q`: 34 passed, 1 warning.

**Not run: the browser suite against real Chromium with `FACTORY_SANDBOX=1`.** The sandboxed branch is proven only with the stand-in `launch_browser`. The PRD 009 statement that `tests/browser` passes with the variable set is therefore unverified until the first sandboxed run, or a run by hand (ADR-024).

## Acceptance Criteria Review

- AT-057 and AT-058 enabled and pass: met. The diff removes only the skip markers, plus the then-unused `import pytest` in the F57 file. No assertion changed. Both are `enabled = true` in `acceptance.toml`, and both pass in the full run.
- `FACTORY_SANDBOX` exactly `1` appends `--single-process`, with a browser launched and closed per test: met with the stand-in. `tests/browser/conftest.py` copies the options and the `args` list, so the plugin's dict is not mutated and other options are kept. The `browser` body matches the installed plugin's (`launch_browser()`, yield, close), and its scope is `function`.
- Unset or any other value gives the plugin's options and one browser per session: met. The fixture returns the plugin's object itself and the scope is `session`. Tested for unset and `0`. The Build record's `--setup-show` evidence shows session scope on the real suite; my `-q` run does not print scopes.
- Variable read at call time: met by reading the code. `_sandboxed()` is called from the scope callable and the launch-args body, and nothing at module level holds the value.
- `uv run --locked pytest tests/browser` passes without the variable: met (34 passed).
- Sandboxed run reported as not run: met (`build.md`, and above).
- No other file in `tests/browser/` changes: met. The task commit touches `conftest.py`, the two acceptance files and `acceptance.toml`. No change to `src/`, CI, `factory/stack.toml` or `tests/fakes/fake_browser.py`.
- `factory/validate all` passes: met.

Plan and ADR-024: the code matches the planned design. Checks for the sandboxed branch's assumptions: no test calls `new_context` or launches Playwright directly, no browser test lives outside `tests/browser/`, and no wider-scoped fixture depends on `browser`. The plugin's `new_context`, `context` and `page` are function-scoped, so a function-scoped `browser` causes no scope mismatch.

No mockup is named, so there is no screen comparison.

## Correctness Pass Findings

1. `tests/browser/conftest.py:29`, `--single-process` appended for every engine: spec question. The behaviour is as described, but PRD 009 puts other browsers out of scope, ADR-024 and the acceptance criteria append the flag whenever sandboxed, and only Chromium is installed. Recorded in the decision log; no change.
2. `tests/acceptance/test_f57_sandbox_hosts.py:6`, `import pytest` removed with the marker: spec question. The removal was decided at Plan; the marker was its only use, keeping it would fail ruff F401, and no assertion changed. Recorded in the decision log; no change.

## Issues

1. Non-blocking, Low (spec question): a sandboxed run with `--browser webkit` or `firefox` would pass a Chromium flag to another engine. Does not block: other browsers are out of scope and not installed.
2. Non-blocking, Low (spec question): enabling AT-058 removed an import as well as the marker. Does not block: it is a recorded Plan decision needed for lint, and the test is unchanged.

## Test Coverage Review

- Launch options: AT-057 checks `--single-process` appears once when sandboxed, with `--headed` and `--slowmo=5` kept, and is absent when unset or `0`.
- Browser lifetime: AT-057 checks two tests get different browsers with the first closed before the second runs, and that unsandboxed they share one.
- AT-057 imports the two fixtures from `tests.browser.conftest`, so it would fail without the change.
- AT-058 holds already from the Architecture Review's `factory/stack.toml` change, as the task notes. It guards that table rather than code in this task.
- Not covered by a test, checked by reading: the call-time read of the variable, and that the plugin's dict is not mutated.
- The stand-in `launch_browser` is the shared one in `tests/fakes/fake_browser.py`, so the D-044 rule is not triggered.
- Not covered at all here: real single-process Chromium with the browser flows (see Verdict).

## Follow-ups

None. Neither non-blocking item is worth a task. The remaining proof, the sandboxed browser run, comes with the first sandboxed factory run.
