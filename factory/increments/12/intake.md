# Change Intake — Increment 12

PRD: factory/prds/012-mealie-manager-versioning.md
Date: 2026-12-09

## Summary

The PRD adds real versioning. Releases become `vX.Y.Z` git tags, and the version is derived from them with `hatch-vcs` (`dynamic = ["version"]`, fallback `0.0.0`), so nothing commits a bump to `main`. The app reads its version once through one function, shows it in a footer on every page that extends `base.html`, and returns it from `/healthz`. A stdlib helper, `deploy/release/version.py` (`describe`, `next --bump`), is the one place versions are worked out. A manual `release.yml` (`workflow_dispatch`, `bump` and `dry_run` inputs) replaces the publish-on-every-merge `image.yml`. It requires green CI, builds amd64 and arm64 with `APP_VERSION`, pushes `X.Y.Z`, `X.Y` and `latest`, then tags and creates the GitHub Release. The Docker deploy script and the Proxmox script pass the version through. The README gains a `## Releases` section.

## Behaviour Changes

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| "`/healthz` reports the version." Today `{"status": "ok"}`; instead `{"status": "ok", "version": "<running version>"}`. | None in the registry. The exact assertion is `tests/integration/test_health.py::test_healthz_returns_ok`, which is not an acceptance test. The design updates it as an ordinary test. | New healthz and footer tests from Feature 1 (stubbed version `9.9.9`). |
| "Publishing moves from every merge to a manual release (AT-060)." "`image.yml` is deleted"; "AT-060 is replaced by Feature 3's acceptance test." | AT-060 (`tests/acceptance/test_f59_image_workflow.py`, all 5 tests: push/tag triggers, permissions, platforms, tag rules, pinned actions) | New acceptance test(s) on `release.yml` (Feature 3), including that `image.yml` no longer exists and that no workflow triggers on pushed tags. |
| "`deploy/docker/deploy.sh --build` labels its build with the version (AT-061)." `docker build --build-arg APP_VERSION=<version> -t mealie-manager:local <repo root>`. | AT-061, only `test_f60_dry_run_build_builds_this_checkout` (asserts the exact `+ docker build -t mealie-manager:local <ROOT>` line). The other AT-061 tests are unaffected. | An updated AT-061 test asserting `--build-arg APP_VERSION=<version>`. Also `tests/integration/test_docker_deploy.py:230`, which asserts the old `+ docker build -t mealie-manager:local ` prefix. It is not in the registry, so the design updates it. |
| "`deploy/proxmox/create-lxc.sh` installs with the version, and says which version it deploys (AT-062)." `SETUPTOOLS_SCM_PRETEND_VERSION=<version>` on `uv sync`, and always print `Deploying Mealie Manager <version> (commit <short sha>).` | AT-062 (`tests/acceptance/test_f61_proxmox_lxc.py`). No existing test strictly breaks, because the checks use substrings. The PRD names AT-062 as changed, so it is listed. | A new or updated AT-062 test for the version line and the `uv sync` environment variable. |

## New Behaviour

- **Feature 1, version from git tags, shown in the app:**
  - `pyproject.toml` switches to `dynamic = ["version"]` with `hatch-vcs` in `[build-system] requires`, `[tool.hatch.version] source = "vcs"` and fallback `0.0.0`.
  - One version function reads `importlib.metadata.version("mealie-manager")` once at startup. The footer and `/healthz` both use it.
  - `<footer data-testid="app-version">Mealie Manager <version></footer>` goes in `base.html`, styled from the design tokens.
  - The Dockerfile gains `ARG APP_VERSION=0.0.0`, passes it as `SETUPTOOLS_SCM_PRETEND_VERSION` to both `uv sync` steps, and sets the OCI version label.
  - `uv.lock` is regenerated.
  - A packaging test checks `pyproject.toml` and the Dockerfile.
- **Feature 2, `deploy/release/version.py`:** a stdlib-only `describe` and `next --bump minor|patch|major`, with exit codes 1 and 2 and the stated messages. Tests build throwaway git repos with fixed dates and check every case, plus an optional `hatch-vcs` parity test that skips with a reason offline.
- **Feature 3, `.github/workflows/release.yml`:** manual only. Inputs `bump` (default `minor`) and `dry_run` (default `false`). It has the stated permissions and concurrency, and refuses off `main`. It requires `validate` and `docker` green, computes the next version, builds multi-arch with `APP_VERSION`, pushes the three tags and labels, then creates the annotated tag and the GitHub Release. The image push comes before the tag. A dry run pushes nothing. Actions are pinned to a major version. A test parses the workflow.
- **Feature 4, README `## Releases`:** placed after `## Deploying`, covering version numbers, making a release, the tags, and seeing what's running. "Published image" text says only releases publish.

## Contract Impact

- `tests/acceptance/test_f59_image_workflow.py` — `image.yml` (workflow file and its triggers, permissions, tag rules, pinned actions): superseded by the PRD (AT-060).
- `tests/acceptance/test_f60_docker_deploy.py` — `docker build -t mealie-manager:local` (`deploy.sh --build`): superseded by the PRD (AT-061, `test_f60_dry_run_build_builds_this_checkout`)
- `tests/acceptance/test_f60_docker_deploy.py` — `deploy.sh` (usage, dry run, env file, upgrade, other tests): design keeps it working
- `tests/acceptance/test_f61_proxmox_lxc.py` — `uv sync --locked --no-dev` (create and `--update` lines, lines 159 and 239): design keeps it working. The substring must still match with `SETUPTOOLS_SCM_PRETEND_VERSION=…` added. The `UV_PYTHON_INSTALL_DIR=…` and the `uv sync` pieces must still sit on one line.
- `tests/acceptance/test_f61_proxmox_lxc.py` — `Deploying commit <short sha>; uncommitted changes are not included.`: design keeps it working. The dirty-tree and clean-tree tests must still pass, so the clean tree must not print "uncommitted changes".
- `tests/acceptance/test_f62_readme_deploying.py` — README `## Deploying` / "Published image" (needs `latest`, `sha-`, `docker login ghcr.io`, `read:packages`): design keeps it working
- `tests/integration/test_health.py` — `/healthz` (`test_healthz_returns_ok`, exact body): not an acceptance test, so it isn't in the registry. The PRD changes it. Design updates it. `test_old_health_route_is_gone` is kept.
- `tests/integration/test_auth_routes.py` — `/healthz` (still public and 200): design keeps it working
- `tests/unit/test_packaging.py` — Dockerfile `HEALTHCHECK` on `/healthz`, uv image pin, CI checks: design keeps it working
- `tests/integration/test_docker_deploy.py` — `+ docker build -t mealie-manager:local ` (line 230): not in the registry, but it breaks with the new `--build-arg`. Design updates it.
- `tests/integration/test_web_shell.py` — `base.html` rendered with no context (`app.state.templates.get_template("base.html").render()`): design keeps it working. The footer must render without a request, for example through a Jinja global. The nav-link and form-count assertions must stay true.

## Conflicts

- **README "Published image" text vs AT-063.** The PRD says the text changes to say only releases publish, but AT-063 requires `latest` and `sha-` in that subsection. The PRD also says AT-063's README checks still pass. Reading chosen: keep both words in the subsection, for example by saying that older `sha-…` images remain.
- **Dirty-tree notice.** The PRD says it stays, and AT-062 asserts its exact wording. Reading chosen: keep the exact wording, printed after the new `Deploying Mealie Manager <version> (commit <sha>).` line.
- **`/healthz` is "public".** The PRD says only `test_health.py` reads the body. Reading chosen: nothing else changes. `HEALTHCHECK`, the `ci.yml` docker job and `deploy.sh` still only check for 200.
- **"nothing in the repo triggers on `push` with tags any more".** `ci.yml` is not named. Reading chosen: `ci.yml` stays as it is, and the new test only checks that no workflow has a tag trigger. A tag trigger in `ci.yml` would need to be removed, and I could not read `.github/` here to check it (a guard blocks the path).

## Assumptions

- The registry has no tests for `/healthz` or the other non-acceptance tests above, so the "supersede" permission only matters for AT-060, AT-061 and AT-062. Ordinary tests may be edited directly.
- AT-060's five tests are removed together with `image.yml`, and the replacement acceptance test or tests are registered as new AT entries in this increment.
- `hatch` is the existing build backend, or the design switches to it. `[tool.hatch.version]` implies a hatchling backend. Architecture Review must check `pyproject.toml`.
- CI's shallow checkout gives a fallback or dev version, and `factory/validate all` must not depend on a specific value.
- No packs are in use (no `factory/packs/` was checked). The only external need is `GITHUB_TOKEN`.
- Creating the first release (`v0.1.0`) is a human step after this ships, and is out of scope.
- The version function is stubbed in tests (e.g. through a module-level function or an app setting), and the design chooses the mechanism.

## Risks

- **Release workflow can't be run in tests.** Only parsing `release.yml` is checked, so a mistake in the `gh api` check-run logic or the tag and push ordering shows up only on the first real run. A dry run is the mitigation.
- **Build with no git history.** `hatch-vcs` falls back to `0.0.0` in Docker and in CI's shallow checkout, and the Proxmox archive has no `.git`. Missing `SETUPTOOLS_SCM_PRETEND_VERSION` in any path silently gives `0.0.0`.
- **`uv.lock` and offline builds.** Adding `hatch-vcs` as a build requirement needs PyPI at build time, so sandbox and offline test runs may fail. The `hatch-vcs` parity test is meant to skip in that case.
- **Version string agreement.** `version.py describe` must match `hatch-vcs` exactly (`X.Y.(Z+1).devN+g<sha>`), or deployed and dev versions disagree.
- **Footer on every page.** It touches `base.html`, which every page and several browser and integration tests use. Tests that read `main` or count elements could shift, and CSS must use tokens only (`test_app_css_uses_tokens_and_one_focus_rule`).
- **Breaking tests outside the registry.** `test_healthz_returns_ok` and `tests/integration/test_docker_deploy.py:230` fail until updated. They are not guarded by the registry, so they are easy to miss.
- **Existing images.** The `latest` and `sha-…` images from increment 11 stay in the registry, and `latest` stays stale until the first release.
