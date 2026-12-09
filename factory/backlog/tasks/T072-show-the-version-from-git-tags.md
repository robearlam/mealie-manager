# T072 — Show the version from git tags in the app
Epic: E29
Milestone: M14
Depends on: None
Size: M
Priority: 10
Acceptance tests: AT-064

## Summary

The project's version comes from `vX.Y.Z` git tags through `hatch-vcs`, and the app shows it in a
footer on every page and in `/healthz` (PRD 012 feature 1 and change 1, ADR-027). The Docker build
takes the version as `APP_VERSION`.

## Scope

In scope:

- `pyproject.toml`: `dynamic = ["version"]` with no static `version`;
  `[build-system] requires = ["hatchling", "hatch-vcs"]`; `[tool.hatch.version] source = "vcs"` with
  `[tool.hatch.version.raw-options]` (`fallback_version = "0.0.0"` and the `git_describe_command` of
  ADR-027). `uv.lock` regenerated with `uv lock`.
- `src/mealie_manager/version.py` with `get_version()`; `create_app` calls it once into
  `app.state.app_version`, and `Overrides` gains `app_version: str | None = None`.
- `app.state.templates.globals["app_version"]`, and the footer
  `<footer data-testid="app-version">Mealie Manager {{ app_version }}</footer>` after `</main>` in
  `base.html`, styled in `web/static/app.css` with design tokens only (small, muted, centred).
- `/healthz` returns `{"status": "ok", "version": <app.state.app_version>}`; the existing
  `test_healthz_returns_ok` is updated to match.
- `Dockerfile`: `ARG APP_VERSION=0.0.0` before the first `uv sync`, `SETUPTOOLS_SCM_PRETEND_VERSION`
  set from it on both `uv sync` `RUN` lines (not as a persistent `ENV`), and
  `LABEL org.opencontainers.image.version=$APP_VERSION`. `.dockerignore` keeps `.git` out.
- Turning on AT-064.

Out of scope: `deploy/release/version.py` (T073); the deploy scripts, the Release workflow and the
README (M15); editing `factory/standards/`, `AGENTS.md` or `factory/stack.toml`; the CI `docker`
job's use of `/healthz` (it only checks for a 200).

## Acceptance Criteria

- [ ] AT-064 is enabled (marker removed and nothing else changed) and passes.
- [ ] `pyproject.toml` has `dynamic = ["version"]`, no `version =` in `[project]`, `hatch-vcs` in the
      build requirements and `source = "vcs"`, and `uv sync --locked` passes.
- [ ] `create_app` reads the version once, through the one function; the footer and `/healthz` both
      use that value, and `Overrides(app_version="9.9.9")` replaces it.
- [ ] `GET /login` and `GET /setup` show `Mealie Manager 9.9.9` in `[data-testid="app-version"]` when
      stubbed, and `Mealie Manager <importlib.metadata.version("mealie-manager")>` when not.
- [ ] `base.html` still renders with no request or context (`test_web_shell.py` passes), and the nav
      and form assertions in the existing tests still hold.
- [ ] The footer's CSS uses only tokens from `tokens.css` (`test_app_css_uses_tokens_and_one_focus_rule`
      passes).
- [ ] `GET /healthz` returns `{"status": "ok", "version": "<version>"}`; `test_healthz_returns_ok`
      asserts that, and `test_old_health_route_is_gone` and `test_auth_routes.py` still pass.
- [ ] The Dockerfile declares `ARG APP_VERSION` once, before the first `uv sync`, uses it as
      `SETUPTOOLS_SCM_PRETEND_VERSION` on both `uv sync` steps and sets the OCI version label; the
      `HEALTHCHECK` and the uv pin tests in `test_packaging.py` still pass.
- [ ] `factory/validate all` passes in a checkout with no tags and a shallow history.

## Notes

`hatch-vcs` downloads from PyPI at build time (already in the sandbox domains). If the build cannot
find git history, the fallback `0.0.0` applies, so no check may depend on a specific value.

AT-064 stubs the version through `Overrides.app_version`, as ADR-027 says; the test builds the app
with `Overrides` cast to `Any` so it type-checks before the field exists.
