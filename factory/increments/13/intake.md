# Change Intake — Increment 13

PRD: factory/prds/013-change.md
Date: 2026-12-24

## Summary

The PRD replaces the checkout-based Proxmox script (`deploy/proxmox/create-lxc.sh`) with a one-command installer in the style of the Proxmox community scripts: `ct/mealie-manager.sh` runs on the Proxmox host (and updates the app when run inside the container), and `install/mealie-manager-install.sh` installs the latest GitHub release natively in a Debian 13 LXC. Both load the community repository's shared functions at run time. The default port moves from 8000 to 6325 everywhere. The README's Proxmox section is rewritten, the `docker login ghcr.io` instructions go, an MIT `LICENSE` is added, and a new CI job runs the install and update steps in a Debian 13 container with systemd. The app's own behaviour does not change.

## Behaviour Changes

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| "`deploy/proxmox/create-lxc.sh` is deleted. The new installer (New Features, 1 to 3) is the only Proxmox install." | AT-062 (`tests/acceptance/test_f61_proxmox_lxc.py`, every test) | New acceptance tests for New Features 1 to 3 (the `ct/` and `install/` scripts). |
| Same change. The PRD names AT-068 with AT-062. | AT-068 (`tests/acceptance/test_f67_proxmox_version.py`, every test) | The same new tests. The release version reaches `uv sync` through `SETUPTOOLS_SCM_PRETEND_VERSION`. |
| "The `docker login ghcr.io` and `read:packages` instructions are removed"; "\"Proxmox VE LXC\" keeps its heading and place, and its content is replaced"; "only the Docker host script needs a checkout". | AT-063 (`tests/acceptance/test_f62_readme_deploying.py`): `test_f62_deploying_follows_docker_compose_and_names_the_three_ways` and `test_f62_deploying_has_the_three_subsections`. `test_f62_existing_sections_stay` is unchanged. | A replacement README test. It expects `ct/mealie-manager.sh` instead of `deploy/proxmox/create-lxc.sh`, keeps the three headings, drops `docker login ghcr.io`, `read:packages`, `--gateway` and `--update`, and expects the New Features 4 texts. The unchanged test is carried over. |
| "The `docker login ghcr.io` and `read:packages` instructions are removed, because the maintainer makes the image package public too." Example: "the README no longer contains `docker login ghcr.io` or `create-lxc.sh`." | AT-069 (`tests/acceptance/test_f68_readme_releases.py`), only `test_f68_published_image_says_only_releases_publish`, which requires both removed texts in "Published image". The PRD says AT-069 passes unedited; that is wrong for this one test (see Conflicts). | A replacement test that still requires "release", `latest` and `sha-` in "Published image" and requires `docker login ghcr.io` and `read:packages` to be absent. The other three tests in the file are carried over unchanged. |
| "port **6325** replaces 8000 everywhere"; "AT-061 (`tests/acceptance/test_f60_docker_deploy.py`): the expected `docker run` lines and the printed URL." | AT-061: `_run_line`, `test_f60_dry_run_prints_the_commands_and_creates_nothing` and `test_f60_first_run_creates_a_private_env_file_and_starts_the_container`. The registry already marks AT-061 superseded by AT-067 (for its build test only), but the file's other tests still run. | The same assertions with 6325 (`-p 6325:6325`, `http://...:6325`). Every other assertion stays. |
| "AT-067 (`tests/acceptance/test_f66_docker_build_version.py`): `-p 9000:8000` becomes `-p 9000:6325`." | AT-067, only `test_f66_dry_run_build_passes_the_tagged_version` | The same test with `-p 9000:6325`. The other tests in the file are unchanged. |

## New Behaviour

- **One-command install (Feature 1).** `ct/mealie-manager.sh` and `install/mealie-manager-install.sh`, using the community repository's shared functions, menu, defaults screen, messages, storage selection, container creation and install statistics. One clearly marked block makes the shared build step fetch the install script from `robearlam/mealie-manager`. Defaults: unprivileged Debian 13, 2 cores, 2048 MB, 6 GB, hostname `mealie-manager`, DHCP, amd64. It ends with the URL on port 6325 and prints no URL on failure. The design first reads the current community repository and records any difference in convention as a decision.
- **Native install (Feature 2).** Latest GitHub release source tarball; `uv` at the version named in that release's `Dockerfile`; `uv sync --locked --no-dev` with `SETUPTOOLS_SCM_PRETEND_VERSION`; program in `/opt/mealie-manager` owned by root; data in `/var/lib/mealie-manager`; `/etc/mealie-manager/env` (`root:mealie-manager`, `0640`) with a generated key, data dir and `TZ`; a hardened `mealie-manager` systemd service on `0.0.0.0:6325` that starts on boot and restarts after a crash.
- **Update (Feature 3).** Run inside the container or with `update`: no change when already latest; otherwise stop, back up the database (only the latest backup kept), install, start, check `/healthz` for up to 60 seconds, and restore the previous version and database on any failure. The env file is never changed. `update` runs this repository's script.
- **README (Feature 4).** New "Proxmox VE LXC" content; the `## Deploying` introduction says only the Docker host script needs a checkout; one line in "Docker host" says the default port was 8000 and `--port 8000` keeps the old address.
- **Licence (Feature 5).** `LICENSE` at the root, MIT, `Copyright (c) 2026 robearlam`.
- **Port change, mechanics.** `Dockerfile` (`EXPOSE`, health check, `CMD`), `docker-compose.yml`, `deploy/docker/deploy.sh` (default, container side, help), the `docker` job in `ci.yml`, and the README.
- **Testing.** `shellcheck` on both new scripts in the test suite, and a new `ci.yml` job that runs install and update in a Debian 13 container with systemd from a source archive of the commit under test.
- **Ordinary tests and helpers.** `tests/integration/test_proxmox_usage.py` is removed. `tests/unit/test_packaging.py` (`EXPOSE`) and `tests/integration/test_docker_deploy.py` (lines 87 and 174) take the new port. The Proxmox stubs in `tests/fakes/fake_host.py` (`pct`, `pveam`, `pvesh`) go, so `test_lookups_answer_and_proxmox_commands_fail` in `tests/integration/test_fake_host.py` changes too, although the PRD doesn't name it.

## Contract Impact

- `tests/acceptance/test_f61_proxmox_lxc.py` — `create-lxc.sh`: superseded by the PRD
- `tests/acceptance/test_f61_proxmox_lxc.py` — `FakeHost` (`pct`, `pveam`, `pvesh`, `HOST_TIMEZONE`, `SHORT_SHA`): superseded by the PRD
- `tests/acceptance/test_f67_proxmox_version.py` — `create-lxc.sh`: superseded by the PRD
- `tests/acceptance/test_f62_readme_deploying.py` — README `create-lxc.sh`, `docker login ghcr.io`, `read:packages`, `--gateway`, `--update`: superseded by the PRD
- `tests/acceptance/test_f62_readme_deploying.py` — README `## Deploying` position, the three `###` headings, `test_f62_existing_sections_stay`: design keeps it working
- `tests/acceptance/test_f68_readme_releases.py` — `docker login ghcr.io`, `read:packages` (`test_f68_published_image_says_only_releases_publish`): superseded by the PRD
- `tests/acceptance/test_f68_readme_releases.py` — README `## Releases` section and section list: design keeps it working
- `tests/acceptance/test_f60_docker_deploy.py` — `deploy.sh` options, env file, volume, upgrade, and `FakeHost` (`docker`, `chown`, `env_without_docker`): design keeps it working
- `tests/acceptance/test_f66_docker_build_version.py` — `deploy.sh` port mapping `-p 9000:8000`: superseded by the PRD
- `tests/acceptance/test_f66_docker_build_version.py` — `deploy.sh --build`, `FakeHost(real_git=...)`, `checkout_with_scripts`, `copy_scripts`: design keeps it working
- `tests/acceptance/test_f63_version_in_app.py` — `Dockerfile` (`ARG APP_VERSION`, exactly two `uv sync` lines, `SETUPTOOLS_SCM_PRETEND_VERSION`, version label): design keeps it working
- `tests/acceptance/test_f64_version_helper.py` — `deploy/release/version.py`: design keeps it working
- `tests/acceptance/test_f65_release_workflow.py` — `ci.yml`, `release.yml` (check runs `validate` and `docker`, no publishing or tag triggers in any workflow): design keeps it working
- `tests/acceptance/test_f57_sandbox_hosts.py` — `[sandbox] domains` in `factory/stack.toml` (exact list): design keeps it working

Not in the list above, because its registry entry was superseded before this increment and cannot be
superseded again: AT-061 (the Docker deploy tests in test_f60). PRD 013 change 3 still changes its
`-p <port>:8000` run lines and printed URL. AT-070 replaces those two port tests (see Behaviour
Changes and Conflicts). The rest of that file keeps working.

## Conflicts

- **AT-069 "passes unedited" against removing the registry login.** `test_f68_published_image_says_only_releases_publish` asserts that "Published image" contains `docker login ghcr.io` and `read:packages`. Both cannot hold. The removal is explicit in Changes to Existing Features, with an example, so that one test is listed under Behaviour Changes. The PRD's statement about AT-069 is read as covering the Releases section tests, which do stay unedited.
- **AT-061 is already marked superseded in the registry.** The PRD treats it as a live test. Its remaining tests do run and assert port 8000. Architecture Review must cover them with the port change (a new registry entry for the replacement assertions, with the old port assertions replaced); it cannot rely on superseding AT-061 a second time.
- **Network access against AT-058.** The PRD says the factory and CI need read access to `github.com` and `raw.githubusercontent.com`. AT-058 fixes the `[sandbox] domains` list in `factory/stack.toml` to four hosts, and no change to it is stated. Reading chosen: the list stays. Any access needed to read the community repository is granted outside the repository by the maintainer or host, and no test needs it.
- **ADR-026.** It describes `create-lxc.sh`, says `ci.yml` does not change for deployment, and requires scripts to run under bash 3.2. The new scripts follow community conventions and run on Proxmox and Debian. Architecture Review records an ADR that supersedes the Proxmox parts. The `deploy.sh` rules stay.
- **Project guidance text.** `AGENTS.md` (layout and summary) and the testing standard name `create-lxc.sh`. They should describe the new scripts; this changes no behaviour.

## Assumptions

- The PRD's own "(assumed)" items are taken as written: the install-script override, `uv` version from the release's `Dockerfile`, default container size, `TZ`, only the latest backup kept, the 60 second health wait, `update` using this repository's script, the README port note, the licence holder and the CI job.
- Increment 13 has no packs: `factory/packs/` does not exist.
- The community repository's current files are the reference for convention. The Spend Tracker installer the PRD mentions is not in this repository and is not needed.
- Tests run by `factory/validate` check the scripts statically or against stubs, with no network, Docker or Proxmox. The install and update behaviour is exercised by the new CI job only.
- The new CI job is an extra job. `release.yml` still requires only `validate` and `docker`, as the PRD says those names and `release.yml` don't change.
- Making the repository and package public, publishing a release and testing on real Proxmox are the maintainer's steps. The increment reports the installer as not yet confirmed on real Proxmox.
- The run-together line in Out of Scope (password reset and repository visibility) is read as two separate items.

## Risks

- **Community repository access.** The design depends on reading it first. If the sandbox cannot reach GitHub, the design would rest on recollection; it should stop and say so rather than guess the shared function names.
- **Unpinned shared scripts.** They are downloaded at run time, so an upstream change can break the installer with no change here. The install-script override is the most fragile part.
- **Little local proof.** Menus, container creation, cancel, static IP and the closing message need a real Proxmox host. The CI job has to imitate the environment the shared functions expect inside a container, and systemd in a CI container can be difficult.
- **Rollback.** A failed update must restore both program and database, including after a migration has run. A virtual environment has absolute paths, so moving the previous install aside must keep it runnable.
- **Private repository.** The "latest release" download cannot be tried against GitHub until the maintainer makes it public. CI uses a local archive, so the release lookup itself is untested.
- **Port change for existing Docker users.** Re-running `deploy.sh` with no `--port` moves the app to 6325. This is intended, with no fallback; the README note is the only warning.
- **Secret handling.** The key must not appear in output or command arguments, including under the shared scripts' verbose mode.
- **shellcheck.** Community-style scripts source remote functions and use variables set elsewhere, so they need narrow, justified disable directives to pass.
