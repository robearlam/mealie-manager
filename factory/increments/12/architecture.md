# Architecture Review — Increment 12

Date: 2026-12-09

## Summary

The existing architecture holds. `hatchling` is already the build backend, so `hatch-vcs` is a
build requirement and nothing more. The app change is small: one `version.py` function, read once in
`create_app`, shown through a Jinja global (so `base.html` still renders with no request) and
returned by `/healthz`. The deploy scripts keep ADR-026's rules (read-only lookups are plain, never
fail), so a missing git history gives version `0.0.0`. The one real change is that the publish
path moves from `image.yml` to a manual `release.yml`; ADR-027 records that and the details the PRD
leaves open (`hatch-vcs` options that match the helper's format, the `Overrides.app_version` stub,
the workflow's check-run and tag order). `ci.yml` has no tag trigger and is unchanged. No packs.

## ADR Changes

- **New: ADR-027** (versions from git tags, one version helper, manual Release workflow).
- **ADR-026** is amended, not superseded: its Status notes that the "Image workflow" section is
  replaced by ADR-027. Its script, Dockerfile-as-source and testing rules stand.

## Contract Impact

- `tests/acceptance/test_f59_image_workflow.py` — `image.yml`: superseded by the PRD (AT-060; the intake lists it under Behaviour Changes)
- `tests/acceptance/test_f60_docker_deploy.py` — `docker build`: superseded by the PRD (AT-061, `test_f60_dry_run_build_builds_this_checkout`; the intake lists it under Behaviour Changes)
- `tests/acceptance/test_f60_docker_deploy.py` — `deploy.sh`: design keeps it working — only the `--build` line changes; usage, dry run, env file and upgrade output are untouched, and the version lookup is silent apart from that line.
- `tests/acceptance/test_f61_proxmox_lxc.py` — `uv sync`: design keeps it working — `SETUPTOOLS_SCM_PRETEND_VERSION=…` is added beside `UV_PYTHON_INSTALL_DIR=…` on the same line, so the `UV_PYTHON_INSTALL_DIR=…` then `uv sync --locked --no-dev` substring and order checks (lines 159 and 239) still match.
- `tests/acceptance/test_f61_proxmox_lxc.py` — `Deploying commit`: design keeps it working — the new `Deploying Mealie Manager <version> (commit <sha>).` line is separate; the dirty-tree notice keeps its exact wording and a clean tree still does not print "uncommitted changes".
- `tests/acceptance/test_f62_readme_deploying.py` — `Published image`: design keeps it working — the subsection keeps `latest`, `sha-`, `docker login ghcr.io` and `read:packages` while saying only releases publish.

Ordinary tests outside the registry are updated by the delivering task, not listed as contracts:
`tests/integration/test_health.py::test_healthz_returns_ok` (new `version` key),
`tests/integration/test_docker_deploy.py:230` (new `--build-arg`). `test_web_shell.py` (bare
`base.html` render), `test_auth_routes.py` (`/healthz` public, 200) and `test_packaging.py` keep
working: the footer uses a template global, and `Overrides` gains only a defaulted field.

## Stack Changes

`factory/stack.toml`: `[environment] commands` gains `git`, because the version helper's tests build
throwaway git repos. Validate commands, permissions (`uv lock` and `uv sync` are already allowed),
sandbox domains (PyPI already listed, which covers `hatch-vcs`) and self-test are unchanged.
`pyproject.toml` and `uv.lock` change as ADR-027 and the PRD describe.

## Standards Changes

- `factory/standards/design-standard.md`: `app-version` added to the `data-testid` vocabulary.
- `AGENTS.md`: a version convention (tags via `hatch-vcs`, one function, one helper, only
  `release.yml` publishes), and the layout lines for `release.yml` and `deploy/release/version.py`.
