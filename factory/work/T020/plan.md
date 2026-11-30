# T020 Plan: Live provider smoke tests

Run: RUN-2026-11-30-T020-PLAN. Task: `factory/backlog/tasks/T020-live-provider-smoke-tests.md` (Epic E7, Milestone M2, depends on T012).

## Goal

Add by-hand smoke tests that call each real provider (Anthropic, OpenAI, Gemini) through the registry, so a human can confirm the default model names and web-search tool shapes before release (ADR-003, ADR-007). Add a README section on running them. Record the confirmed or changed models in the notes file. The factory has no provider keys, so Build cannot run them live. The task is done when the files exist, the unset-key path skips, and the default suite never runs them. Running smoke in CI is out of scope.

## Acceptance Criteria

1. `tests/smoke/test_llm_providers.py` has exactly three tests, `test_anthropic_...`, `test_openai_...` and `test_gemini_...`, each marked `@pytest.mark.smoke` (module-level `pytestmark` is fine). Each reads its key from `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `GEMINI_API_KEY`, and skips with a reason naming the variable when it is unset or blank.
2. With a key set, a test builds the adapter with `create_finder(name, key)` (default model), calls `check_key()`, then `find_recipe_urls(["chicken", "rice", "broccoli"], 3, [])`. It asserts only that the result is a `list` of `str`, each starting with `http://` or `https://`, with `len(result) <= 3`. It does not assert non-empty, hostnames or content.
3. The smoke module imports only `os`, `pytest`, `mealie_manager.clients.llm.registry` and `mealie_manager.config` (no `anthropic`, `openai`, `google` or `httpx`).
4. `factory/validate all` neither collects nor runs any smoke test (the existing `-m 'not smoke'` in `addopts` deselects them).
5. With no keys set, `uv run pytest -m smoke` reports 3 skipped and 0 failed or errored.
6. The README has a short "Smoke tests" section: the command `uv run pytest -m smoke`, the three variables, that it makes real, billed API calls (small), that it is run by hand and not in CI, and that a failure may mean a default model was retired or a tool shape changed.
7. `factory/work/T020/notes.md` records, per provider, the default model constant and its status. Build cannot run live calls, so each is recorded as "not yet confirmed" unless a human has run it. The Anthropic entry flags `claude-sonnet-4-5` as past its announced end of life (decisions.md, T011 QA).
8. `factory/validate all` passes.

Acceptance tests (AT-…) turned on: none. The task lists none.

## Design

Only the integration-contract design kind applies, and it adds a test only. The design standard's rule for a new provider (adapter, registry entry, default model, respx test and smoke test) is satisfied for all three providers once this lands. No UI, route, data model or CLI change.

Shape of the test file:

```python
PROVIDER_KEYS = (("anthropic", "ANTHROPIC_API_KEY"), ...)  # or three explicit tests calling _run(name, env_var)

def _api_key(env_var: str) -> str:   # pytest.skip(f"{env_var} not set") when blank
def _smoke(provider: str, env_var: str) -> None:  # create_finder, check_key, find_recipe_urls, asserts
```

The tests are three explicit functions, each one line calling `_smoke`, to meet "one test per provider". Env vars are read at test time with `os.environ.get`, not at import. `config` is imported only if the test needs the default model name (for the failure message, e.g. `f"{provider} default model {DEFAULT_MODELS[provider]}"`). Use it, so the criterion about `config` is real and a failure says which model was tried.

## Approach

Add the test file as a thin wrapper over `create_finder`. `pytest.skip()` inside a helper is correct here: the testing standard's ban on it covers pending acceptance tests only, and smoke needs a runtime skip on environment. A `skipif` marker evaluated at import would also work but would hide the variable name in the reason less clearly, so the helper is used.

`pyproject.toml` already declares the `smoke` marker and `-m 'not smoke'` in `addopts`. A later `-m smoke` on the command line overrides the earlier one (last `-m` wins), so `uv run pytest -m smoke` selects them. Build confirms this by running it. No `pyproject.toml` change is expected. If it is wrong, fix `addopts` minimally and record it.

Model names are not changed. Build cannot reach any provider, so there is nothing to confirm against, and guessing a replacement name would risk breaking a working default. If a human finds one wrong, they change the constant in `config.py` and `tests/unit/test_llm_registry.py` (which asserts `gpt-5` and `gemini-2.5-flash` literally) in one commit, as the task says.

Files:
- new `tests/smoke/__init__.py` (other test dirs have one)
- new `tests/smoke/test_llm_providers.py`
- new `tests/unit/test_smoke_layout.py`: parses the smoke module with `ast` and asserts the import allow-list (criterion 3), and asserts it defines three test functions each carrying the smoke marker (criterion 1)
- edit `README.md`: new section after "Running the tests"
- new `factory/work/T020/notes.md` content (criterion 7); Build appends to it if the orchestrator has created it

No new dependency.

## Slices

1. `tests/smoke/__init__.py` and `test_llm_providers.py`. Run `uv run pytest -m smoke` with the three variables unset and check 3 skipped. If the shell has any set, run with them cleared for that check, since a live call would cost money and fail without network.
2. `tests/unit/test_smoke_layout.py` for the import allow-list and marker checks.
3. README section.
4. Notes entry for model status (criterion 7).
5. `factory/validate all`; confirm in its output that no smoke test was collected or run (deselected count only).

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | `test_smoke_layout.py`: the smoke module has three `test_*` functions, each with the `smoke` mark (module `pytestmark` or decorator), and each reads one of the three variable names (string constants present in the module) |
| 2 | Review of the helper in QA. It cannot be run without keys. The wrapper is a fixed call sequence, so correctness is checked by reading and by mypy against `RecipeUrlFinder` |
| 3 | `test_smoke_layout.py` AST import check |
| 4 | `factory/validate all` output shows the smoke tests deselected, not run. `uv run pytest --collect-only -q` lists none from `tests/smoke` |
| 5 | Manual run of `uv run pytest -m smoke` with keys unset shows 3 skipped. The skip reason contains the variable name. Build records the result line in `build.md` |
| 6, 7 | Reviewed by reading the README and notes |
| 8 | `factory/validate all` |

## Risks

- Build cannot exercise the live path, so a bug in the key-set branch (wrong env name, wrong argument order) is invisible until a human runs it. Mitigation: the helper is tiny, mypy checks the calls, and the layout test checks the three variable names.
- `claude-sonnet-4-5` is past its announced end of life. A live Anthropic run may fail with a 404 ("Anthropic returned an error (404)") until the constant is updated. The README and notes say so, so a failure is read as "update the default", not as an adapter bug. T013 and T017 should not make live calls until a human has run this.
- A developer with the keys exported who runs `uv run pytest -m smoke` incurs cost. The README says so.
- `-m smoke` relies on last-`-m`-wins. Build verifies it rather than assuming.
- The conftest autouse fixtures (secret key) apply to smoke tests and are harmless.

## Decisions

- Default model constants are left unchanged — the factory has no keys, so no new name can be confirmed, and the task says to change them only when a run shows one is wrong.
- The notes file records models as "not yet confirmed" with the Anthropic end-of-life warning — it is the honest state, and the human release check fills in the result.
- Runtime `pytest.skip()` in a helper rather than `skipif` — the testing standard's ban is about pending acceptance tests, and a runtime check reads the env at test time and gives a reason naming the variable.
- Three explicit tests rather than one parametrised test — the task asks for "one test per provider", and explicit names make `-k anthropic` runs and cost control simpler.
- Assertions do not require a non-empty result — the task says to assert only list-of-http(s)-URLs and the count cap; web search can legitimately return nothing.
- Added `tests/unit/test_smoke_layout.py` — the import rule and marker rule are acceptance criteria that no run can show, so a cheap AST test keeps them true.
- No `pyproject.toml` change — the marker and deselection already exist; only verified.
- Query is fixed at `["chicken", "rice", "broccoli"]`, count 3, no excluded domains — it is the smallest request that exercises the search tool and keeps cost low.
