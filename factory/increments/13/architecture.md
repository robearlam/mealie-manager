# Architecture Review — Increment 13

Date: 2026-12-24

## Summary

The app's architecture holds: no code, schema or dependency changes. Deployment changes. ADR-028
replaces the checkout-based `create-lxc.sh` with a community-scripts style pair (`ct/`, `install/`),
moves the default port to 6325, and adds a `proxmox-install` CI job. The design was checked against
the maintainer's copy of `community-scripts/ProxmoxVE` and `community-scripts/core` in
`factory/increments/13/upstream/`. Where their conventions differ from the PRD's wording, ADR-028
records it under Consequences. `LICENSE`, the README text and the port change need no further
decision.

## ADR Changes

- New: ADR-028 (community-style Proxmox installer, native install, update with fallback, port 6325,
  testing).
- ADR-026: superseded by ADR-028 for its Proxmox parts, `ci.yml` and port statements. The Docker
  script rules stand.
- ADR-027: superseded by ADR-028 for its `create-lxc.sh` bullet only.

## Contract Impact

- `tests/acceptance/test_f61_proxmox_lxc.py` — `create-lxc.sh`: superseded by the PRD
- `tests/acceptance/test_f61_proxmox_lxc.py` — `FakeHost` (`pct`, `pveam`, `pvesh`, `HOST_TIMEZONE`, `SHORT_SHA`): superseded by the PRD
- `tests/acceptance/test_f67_proxmox_version.py` — `create-lxc.sh`: superseded by the PRD
- `tests/acceptance/test_f62_readme_deploying.py` — README `create-lxc.sh`, `docker login ghcr.io`, `read:packages`, `--gateway`, `--update`: superseded by the PRD
- `tests/acceptance/test_f62_readme_deploying.py` — README `## Deploying` position, the three `###` headings, `test_f62_existing_sections_stay`: design keeps it working — headings and order are unchanged; only the content named by the PRD changes
- `tests/acceptance/test_f68_readme_releases.py` — `docker login ghcr.io`, `read:packages` (`test_f68_published_image_says_only_releases_publish`): superseded by the PRD
- `tests/acceptance/test_f68_readme_releases.py` — README `## Releases` section and section list: design keeps it working — no heading is added, moved or renamed
- `tests/acceptance/test_f60_docker_deploy.py` — `deploy.sh` options, env file, volume, upgrade, and `FakeHost` (`docker`, `chown`, `env_without_docker`): design keeps it working — only the default port and container port change; the fake keeps these stubs
- `tests/acceptance/test_f66_docker_build_version.py` — `deploy.sh` port mapping `-p 9000:8000`: superseded by the PRD
- `tests/acceptance/test_f66_docker_build_version.py` — `deploy.sh --build`, `FakeHost(real_git=...)`, `checkout_with_scripts`, `copy_scripts`: design keeps it working — only the Proxmox stubs and `create-lxc.sh` parts leave the shared helpers; names and parameters stay
- `tests/acceptance/test_f63_version_in_app.py` — `Dockerfile` (`ARG APP_VERSION`, two `uv sync` lines, `SETUPTOOLS_SCM_PRETEND_VERSION`, version label): design keeps it working — only the port lines of the `Dockerfile` change
- `tests/acceptance/test_f64_version_helper.py` — `deploy/release/version.py`: design keeps it working — unchanged
- `tests/acceptance/test_f65_release_workflow.py` — `ci.yml`, `release.yml` (check runs `validate` and `docker`, no publishing or tag triggers): design keeps it working — `release.yml` is unchanged, and the new `proxmox-install` job publishes nothing and adds no trigger
- `tests/acceptance/test_f57_sandbox_hosts.py` — `[sandbox] domains` in `factory/stack.toml`: design keeps it working — the list is unchanged; the tests need no network

Not in the list above, because its registry entry was superseded before this increment and cannot be
superseded again: AT-061 (the Docker deploy tests in test_f60). PRD 013 change 3 still changes its
`-p <port>:8000` run lines and printed URL. T079 removes those two port tests, and AT-070 replaces
them. The rest of that file keeps working.

## Stack Changes

None. `shellcheck-py` is already a dev dependency, the new scripts are checked from pytest, and the
CI job is not a validate command. The sandbox domains stay as they are: no session or test needs
GitHub, and the upstream reference was supplied by the maintainer.

## Standards Changes

- `coding-standard.md`: a new section for `ct/` and `install/` scripts.
- `testing-standard.md`: deployment tests cover `ct/` and `install/`, the fake `core/build.func`
  rule, and the CI job.
- `AGENTS.md`: layout, default port, and the deployment convention.
