# Task Plan — T072: Show the version from git tags in the app

Task: T072
Run: RUN-2026-12-09-T072-PLAN
Date: 2026-12-09

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

The project's version comes from `vX.Y.Z` git tags through `hatch-vcs` (fallback `0.0.0`), so
nothing commits a version bump. The app reads that version once at startup and shows it in a
footer, `Mealie Manager <version>`, on every page, and `/healthz` reports it. The Docker build takes
the version as the `APP_VERSION` build argument and labels the image with it (PRD 012 feature 1 and
change 1, ADR-027).

## Acceptance Criteria <!-- required -->

PRD acceptance test turned on: **AT-064** (`tests/acceptance/test_f63_version_in_app.py`, all seven
tests; only the `@pytest.mark.skip` lines are removed).

1. **Version source.** `pyproject.toml` `[project]` has `dynamic = ["version"]` and no `version`
   key; `[build-system] requires = ["hatchling", "hatch-vcs"]`; `[tool.hatch.version] source =
   "vcs"`; `[tool.hatch.version.raw-options]` has `fallback_version = "0.0.0"` and the
   `git_describe_command` of ADR-027 (`["git", "describe", "--dirty", "--tags", "--long",
   "--match", "v[0-9]*.[0-9]*.[0-9]*"]`). `uv.lock` is regenerated with `uv lock`, and
   `uv sync --locked` passes.
2. **One version function.** `src/mealie_manager/version.py` defines `get_version() -> str`
   returning `importlib.metadata.version("mealie-manager")`, or `"0.0.0"` on
   `PackageNotFoundError`. `create_app` calls it exactly once and stores the result in
   `app.state.app_version`. `Overrides` gains `app_version: str | None = None`; when set, it is
   used and `get_version()` is not called. Existing `Overrides(...)` calls are unchanged.
3. **Footer.** `create_app` sets `app.state.templates.globals["app_version"]` to the same string.
   `base.html` has `<footer data-testid="app-version">Mealie Manager {{ app_version }}</footer>`
   directly after `</main>`, outside every block. `GET /login` and `GET /setup` (and signed-in
   pages such as `/`) show `Mealie Manager 9.9.9` when stubbed via `Overrides(app_version="9.9.9")`,
   and `Mealie Manager <importlib.metadata.version("mealie-manager")>` when not.
4. **Bare render still works.** `base.html` renders with no request or context
   (`tests/integration/test_web_shell.py` passes unchanged: nav links, one form, htmx config,
   stylesheet order).
5. **Footer style.** `app.css` has a `body > footer` rule: small (13px), `color: var(--ink-muted)`,
   `text-align: center`, centred below `main` with token spacing; no new colour, no hex/rgb/hsl
   (`test_app_css_uses_tokens_and_one_focus_rule` passes).
6. **`/healthz`.** Returns 200 with `{"status": "ok", "version": <app.state.app_version>}`; it
   stays public. `test_healthz_returns_ok` is updated to assert the new body using
   `importlib.metadata.version("mealie-manager")`; `test_old_health_route_is_gone` and
   `tests/integration/test_auth_routes.py` still pass.
7. **Dockerfile.** Exactly one `ARG APP_VERSION=0.0.0`, before the first `uv sync`; both `uv sync`
   `RUN` lines are prefixed `SETUPTOOLS_SCM_PRETEND_VERSION=$APP_VERSION`; no persistent `ENV`
   sets `SETUPTOOLS_SCM_PRETEND_VERSION`; `LABEL org.opencontainers.image.version=$APP_VERSION` is
   present after the `ARG`. The `HEALTHCHECK`, `CMD` and uv pin tests in
   `tests/unit/test_packaging.py` still pass. `.dockerignore` still lists `.git`.
8. **No value dependency.** No test asserts a specific installed version string;
   `factory/validate all` passes in a checkout with no tags and a shallow history.

## Design <!-- required -->

**UI.** One addition to `base.html`, after `</main>` and before `</body>`, outside all blocks:

```html
<footer data-testid="app-version">Mealie Manager {{ app_version }}</footer>
```

Page chrome becomes `body > header > nav`, `body > main`, `body > footer`. `data-testid=
"app-version"` is already in the design standard's vocabulary (no standards edit). Style in
`web/static/app.css` next to the "Page frame" rules:

- `body > footer`: `max-width: 1120px; margin: 0 auto; padding: 0 var(--space-8) var(--space-6);
  color: var(--ink-muted); font-size: 13px; text-align: center;`
- in the existing first `@media (max-width: 639px)` block that narrows `body > main`, give
  `body > footer` the same `padding-left/right: var(--space-4)`.

No new colours, no new focus rule, no `outline`.

**HTTP route surface.** `GET /healthz` (public) body changes from `{"status":"ok"}` to
`{"status":"ok","version":"<app_version>"}`; status 200 unchanged; return type stays
`dict[str, str]`.

**Data model.** None (no migration).

**Integration contracts.** None (no Mealie or LLM change).

## Approach <!-- required -->

Follow ADR-027 literally; it already fixes every choice.

- **`pyproject.toml`**: remove `version = "0.1.0"`, add `dynamic = ["version"]` in `[project]`;
  `[build-system] requires = ["hatchling", "hatch-vcs"]`; add

  ```toml
  [tool.hatch.version]
  source = "vcs"

  [tool.hatch.version.raw-options]
  fallback_version = "0.0.0"
  git_describe_command = ["git", "describe", "--dirty", "--tags", "--long", "--match", "v[0-9]*.[0-9]*.[0-9]*"]
  ```

  plus `[tool.uv] cache-keys = [{ file = "pyproject.toml" }, { git = { commit = true, tags = true } }]`
  so a `uv sync` after a new tag rebuilds the editable install (Decisions). Run `uv lock`, then
  `uv sync --locked`. `hatch-vcs` is a build requirement only: not `uv add`, not a runtime or dev
  dependency.
- **`src/mealie_manager/version.py`** (new, top level beside `config.py`, imported only by
  `main.py`):

  ```python
  def get_version() -> str:
      """Return the installed package version, or 0.0.0 when not installed (PRD 012 F1)."""
  ```

  using `importlib.metadata.version` / `PackageNotFoundError`; a module constant
  `FALLBACK_VERSION = "0.0.0"` and `DISTRIBUTION = "mealie-manager"`.
- **`main.py`**: `Overrides` gets `app_version: str | None = None` (last field, defaulted). In
  `create_app`: `app_version = overrides.app_version if overrides.app_version is not None else
  get_version()`; `app.state.app_version = app_version`; after building the Jinja `Environment`,
  `app.state.templates.globals["app_version"] = app_version`. A global, not a context processor,
  because tests render `base.html` bare (ADR-027).
- **`web/routes/health.py`**: `def healthz(request: Request) -> dict[str, str]` returning
  `{"status": "ok", "version": str(request.app.state.app_version)}` (the `str()` keeps mypy strict
  clean on the `Any` state attribute).
- **`base.html`** and **`app.css`**: as in Design.
- **`Dockerfile`**: after the `tzdata` `RUN` and `WORKDIR /app`, before
  `COPY pyproject.toml uv.lock ...`:

  ```dockerfile
  ARG APP_VERSION=0.0.0
  LABEL org.opencontainers.image.version=$APP_VERSION
  ```

  and the two sync lines become
  `RUN SETUPTOOLS_SCM_PRETEND_VERSION=$APP_VERSION uv sync --locked --no-dev --no-install-project`
  and `RUN SETUPTOOLS_SCM_PRETEND_VERSION=$APP_VERSION uv sync --locked --no-dev`. No `ENV` for it.
  The `ARG` sits after the apt layer so a new version does not bust that cache. `.dockerignore`
  already has `.git`; leave it.
- **Tests**: remove the seven skip markers in `test_f63_version_in_app.py`; update
  `test_healthz_returns_ok`; add the small tests in the Test Plan.

Files touched: `pyproject.toml`, `uv.lock`, `Dockerfile`, `src/mealie_manager/version.py` (new),
`src/mealie_manager/main.py`, `src/mealie_manager/web/routes/health.py`,
`src/mealie_manager/web/templates/base.html`, `src/mealie_manager/web/static/app.css`,
`tests/acceptance/test_f63_version_in_app.py`, `tests/integration/test_health.py`,
`tests/unit/test_version.py` (new), `tests/unit/test_packaging.py`.

Not touched: `deploy/`, `.github/workflows/`, `README.md`, `factory/standards/`, `AGENTS.md`,
`factory/stack.toml`, `.dockerignore`.

## Slices <!-- required -->

1. **Version source.** Edit `pyproject.toml` (dynamic version, `hatch-vcs`, `[tool.hatch.version]`,
   raw options, `[tool.uv] cache-keys`); `uv lock`; `uv sync --locked`. Confirm
   `uv run python -c "import importlib.metadata as m; print(m.version('mealie-manager'))"` prints a
   version (dev string or `0.0.0`) and the build does not error. Remove the skip on
   `test_f63_pyproject_takes_its_version_from_git_tags`.
2. **Version function and app state.** Add `version.py`, `Overrides.app_version`, the single call in
   `create_app`, `app.state.app_version` and the templates global. Add `tests/unit/test_version.py`.
   Remove the skip on `test_f63_version_is_read_once_at_startup`.
3. **`/healthz`.** Change `health.py`; update `test_healthz_returns_ok`.
4. **Footer.** `base.html` footer and `app.css` rules. Remove the skips on the login/healthz,
   every-page and unstubbed tests.
5. **Docker.** `ARG`, `LABEL`, both `RUN` prefixes; add the no-persistent-`ENV` packaging test.
   Remove the skips on the Dockerfile and `.dockerignore` tests.
6. **Validate.** `uv run ruff format .`, then `factory/validate all`.

## Test Plan <!-- required -->

| Criterion | Tests |
|---|---|
| 1 Version source | `test_f63_pyproject_takes_its_version_from_git_tags`; `uv sync --locked` inside `factory/validate` |
| 2 One function, read once, override | `test_f63_version_is_read_once_at_startup` (state equals installed version); `test_f63_login_footer_and_healthz_show_the_stubbed_version` (override wins); new `tests/unit/test_version.py`: `test_get_version_returns_the_installed_version` (equals `importlib.metadata.version("mealie-manager")`) and `test_get_version_falls_back_to_zero_when_not_installed` (monkeypatch `mealie_manager.version.version` to raise `PackageNotFoundError`, expect `"0.0.0"`) |
| 3 Footer on every page | `test_f63_login_footer_and_healthz_show_the_stubbed_version` (`/login`, tag is `footer`), `test_f63_every_page_has_the_footer_including_setup_and_signed_in_pages` (`/setup`, `/`), `test_f63_unstubbed_footer_equals_the_installed_version` |
| 4 Bare render | existing `tests/integration/test_web_shell.py` (unchanged) |
| 5 Footer style | existing `test_app_css_uses_tokens_and_one_focus_rule` |
| 6 `/healthz` | updated `test_healthz_returns_ok` (asserts `{"status": "ok", "version": importlib.metadata.version("mealie-manager")}`); `test_old_health_route_is_gone`; `tests/integration/test_auth_routes.py` (public path, 200); AT-064 stubbed and unstubbed tests |
| 7 Dockerfile | `test_f63_dockerfile_passes_the_version_to_both_uv_syncs`, `test_f63_dockerignore_still_leaves_out_git`; new `test_dockerfile_sets_no_persistent_pretend_version` in `tests/unit/test_packaging.py` (no line matching `^ENV .*SETUPTOOLS_SCM_PRETEND_VERSION` after joining continuations); existing `test_dockerfile_has_a_healthcheck_on_healthz`, `test_dockerfile_pins_the_uv_image`, `test_dockerfile_runs_one_non_root_uvicorn_worker_with_a_data_volume` |
| 8 No value dependency | every new or updated assertion compares to `importlib.metadata.version(...)` or a stubbed `9.9.9`, never a literal installed value; `factory/validate all` |

All tests are deterministic: no network, no clock; the stub goes through `Overrides`.

## Risks

- **setuptools-scm option spelling.** Recent setuptools-scm may deprecate `git_describe_command` in
  favour of `scm.git.describe_command`. A deprecation warning is fine; if it is a hard error, use
  the newer spelling with the same command (Decisions) and say so in `build.md`.
- **Build needs PyPI.** `uv lock` / `uv sync` now fetch `hatch-vcs` and `setuptools-scm` at build
  time. PyPI is already in the sandbox hosts; if offline, Build cannot finish and should report it,
  not work around it.
- **Lock churn.** With a dynamic version, uv may record the root package without a fixed version;
  `uv sync --locked` must stay valid when tags change. Verify by running `uv sync --locked` twice
  after `uv lock`.
- **Stale dev version.** Without the `cache-keys` entry, `uv sync` would keep an old editable
  build's version; tests compare against `importlib.metadata` so they still pass either way.
- **Docker layer cache.** The dependency layer now rebuilds whenever `APP_VERSION` changes; that is
  accepted by ADR-027 (both syncs need the value). The CI `docker` job builds without the arg and
  gets `0.0.0`; it only checks for a 200.
- **Shallow or tagless checkout.** setuptools-scm gives a dev string or the fallback; no test
  depends on the value.

## Decisions

- `ARG APP_VERSION` and the OCI `LABEL` go after the `tzdata` `RUN`, just before the first `COPY`
  and `uv sync`, so a new version keeps the apt layer cached; ADR-027 only requires the `ARG` before
  the first `uv sync`.
- Add `[tool.uv] cache-keys` (pyproject plus git commit and tags) so a `uv sync` after a new tag
  picks up the new version, as the PRD's "until the next uv sync" expects.
- The footer sits outside every Jinja block and is styled as `body > footer` (13px,
  `--ink-muted`, centred, main's width and padding, narrower under 640px); `tokens.css` has no
  font-size tokens and 13px is the existing small-text size.
- Keep ADR-027's `git_describe_command`; if setuptools-scm rejects it outright, use the same
  command under `scm.git.describe_command` and note it in `build.md`.
- Add a unit test for `get_version` (installed value and the `0.0.0` fallback) and a packaging test
  that no persistent `ENV` sets `SETUPTOOLS_SCM_PRETEND_VERSION`; AT-064 covers neither.
