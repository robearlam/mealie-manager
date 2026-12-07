# Task Plan — T065: Launch a sandbox-safe browser in the browser tests

Task: T065
Run: RUN-2026-12-08-T065-PLAN
Date: 2026-12-08

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

The browser tests can run inside the factory's OS sandbox: with `FACTORY_SANDBOX=1`, each browser
test gets its own `--single-process` Chromium, closed when the test ends. Otherwise they behave as
today, with pytest-playwright's launch options and one browser for the session. The app does not
change (PRD 009, `factory/prds/009-mealie-manager-sandbox.md`; ADR-024).

## Acceptance Criteria <!-- required -->

1. With `FACTORY_SANDBOX` exactly `1`, `browser_type_launch_args` returns a copy of the plugin's
   options with `--single-process` appended to `args` once. Every other option (headless/headed,
   channel, slow motion, any existing `args`) is kept, and the plugin's dict is not mutated.
2. With `FACTORY_SANDBOX=1`, `browser` is function-scoped: each test launches its own browser
   through `launch_browser()` and it is closed when that test ends.
3. With the variable unset or any other value (e.g. `0`), `browser_type_launch_args` returns the
   plugin's value unchanged and `browser` is session-scoped (one browser, closed at session end).
4. The variable is read inside the scope callable and the fixture bodies. No module-level variable
   in `tests/browser/conftest.py` holds it or a value derived from it.
5. AT-057 (`tests/acceptance/test_f56_sandbox_browser.py`, five test cases) and AT-058
   (`tests/acceptance/test_f57_sandbox_hosts.py`) are enabled and pass.
6. `uv run --locked pytest tests/browser` passes with the variable unset.
7. The run with `FACTORY_SANDBOX=1` against real Chromium is reported as **not run** unless it was
   actually run (ADR-024).
8. The only file changed under `tests/browser/` is `conftest.py`. No change to `src/`, CI,
   `factory/stack.toml`, `factory.toml` or `tests/fakes/fake_browser.py`.
9. `factory/validate all` passes.

PRD acceptance tests turned on: AT-057, AT-058.

## Design <!-- required -->

No UI, route, data model or integration contract change. The only surface is the two pytest
fixtures ADR-024 names, in `tests/browser/conftest.py`:

```python
def _sandboxed() -> bool:
    return os.environ.get("FACTORY_SANDBOX") == "1"


def _browser_scope(fixture_name: str, config: pytest.Config) -> Literal["function", "session"]:
    return "function" if _sandboxed() else "session"


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args: dict[str, Any]) -> dict[str, Any]:
    ...  # not sandboxed: return the argument itself
    ...  # sandboxed: {**args_in, "args": [*args_in.get("args", []), "--single-process"]}


@pytest.fixture(scope=_browser_scope)
def browser(launch_browser: Callable[[], Browser]) -> Iterator[Browser]:
    ...  # browser = launch_browser(); yield browser; browser.close()
```

- The parameter names `fixture_name` and `config` must stay exactly as shown: pytest calls a scope
  callable with these as keyword arguments, even though neither is used here.
- The fixture names must be exactly `browser_type_launch_args` and `browser`, so they override the
  plugin's. The first requests the plugin's fixture by naming its parameter the same.
- `_sandboxed` and `_browser_scope` are private functions in the same file (no helper module).

## Approach <!-- required -->

Follow ADR-024 as written. Add the two overrides (about 25 lines) to `tests/browser/conftest.py`,
with imports `os`, `collections.abc.Callable` and `Iterator`, `typing.Any` and `Literal`, and
`Browser` from `playwright.sync_api`. Add one short comment saying why: the sandbox needs
single-process Chromium, which supports only one context (ADR-024). Leave the existing helpers and
`pytest_collection_modifyitems` as they are.

The plugin's fixtures were checked in the installed `pytest_playwright`: `browser_type_launch_args`,
`launch_browser` and `browser` are session-scoped; `new_context`, `context` and `page` are
function-scoped, so a function-scoped `browser` causes no scope mismatch and contexts close before
their browser. No browser test calls `new_context` and no wider fixture in the repo depends on
`browser`.

Files affected:
- `tests/browser/conftest.py` (the change)
- `tests/acceptance/test_f56_sandbox_browser.py` (remove the four skip decorators; keep
  `parametrize`)
- `tests/acceptance/test_f57_sandbox_hosts.py` (remove the skip decorator and the then-unused
  `import pytest`)

`factory/stack.toml` already has the `[sandbox]` table AT-058 checks; do not edit it.

## Slices <!-- required -->

1. Remove the skip marker from AT-058 and the unused `import pytest`; run it (passes already).
2. Remove the four `pending: F56` markers from `test_f56_sandbox_browser.py`; run it (fails).
3. Add the two fixture overrides to `tests/browser/conftest.py`; AT-057 passes.
4. Run `uv run --locked pytest tests/browser` without the variable, then `factory/validate all`.
   Record the `FACTORY_SANDBOX=1` browser run as not run.

## Test Plan <!-- required -->

| Criterion | Proof |
|---|---|
| 1 | `test_f56_sandboxed_launch_options_include_single_process` (with `--headed --slowmo=5`); review for the copy and kept `args` |
| 2 | `test_f56_sandboxed_tests_each_get_their_own_browser` |
| 3 | `test_f56_unsandboxed_launch_options_do_not_include_single_process` (unset and `0`), `test_f56_unsandboxed_tests_share_one_browser` |
| 4 | Review of `tests/browser/conftest.py` |
| 5 | `uv run --locked pytest tests/acceptance/test_f56_sandbox_browser.py tests/acceptance/test_f57_sandbox_hosts.py`, with no skips |
| 6 | `uv run --locked pytest tests/browser` |
| 7 | Build and QA reports |
| 8 | `git diff --stat` against `main` |
| 9 | `factory/validate all` |

The AT-057 tests run an inner pytest session in a subprocess with the stand-in `launch_browser`
from `tests/fakes/fake_browser.py`; no Chromium starts. No further tests are added.

By hand, outside this task's permitted commands, the sandboxed branch with real Chromium is
`FACTORY_SANDBOX=1 uv run --locked pytest tests/browser`.

## Risks

- Single-process Chromium with real browser flows (held requests, background runs, viewport
  changes) is unproven in this task and may be flaky or crash on close. The first sandboxed factory
  run proves it, as the PRD says.
- The PRD's "passes with `FACTORY_SANDBOX=1`" is therefore not shown here; reports must say so.
- If `FACTORY_SANDBOX=1` is already set in the Build or QA environment, `tests/browser` takes the
  sandboxed branch; report which branch actually ran.

## Decisions

- In `test_f57_sandbox_hosts.py`, delete `import pytest` together with the skip marker. The marker
  is its only use, so ruff F401 would fail lint; no assertion changes.
- No tests beyond AT-057 and AT-058. They cover both branches of both fixtures; the read-at-call-time
  rule is checked by reading the conftest.
