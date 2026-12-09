# T069 — Install and upgrade on Proxmox VE with one script
Epic: E28
Milestone: M13
Depends on: T067
Size: M
Priority: 10
Acceptance tests: AT-062

## Summary

`deploy/proxmox/create-lxc.sh`, run as root on a Proxmox VE 8 host, creates an unprivileged Debian 12
LXC with Mealie Manager running as a service, and `--update ID` upgrades it later (PRD 011 feature 3,
ADR-026).

## Scope

In scope:
- `deploy/proxmox/create-lxc.sh`: the PRD's options and defaults, Create steps 1 to 9, Update, the
  dry run, messages and exit codes, as ADR-026 "Both scripts" and "Proxmox script" describe them.
- The systemd unit and env file as template text in the script.
- Turning on AT-062.

Out of scope: the README (T071); any change to `deploy/docker/deploy.sh` (T070), `src/`,
`Dockerfile`, `docker-compose.yml`, `.github/` or `factory/stack.toml`; a `--print-unit` option;
Docker in the container; templates other than Debian 12; running against a real Proxmox host.

## Acceptance Criteria

- [ ] AT-062 is enabled and passes, with its `shellcheck` test run rather than skipped.
- [ ] The options and defaults are the PRD's table, and Create and Update follow the PRD's step order.
- [ ] A usage error (unknown option, missing value, static `--ip` without `--gateway`) exits 2 before
      any check of the machine. An option is never taken as another option's value, so
      `--update --dry-run` is a usage error and not a real run.
- [ ] Outside a dry run the script stops with the PRD's exact messages for a host that is not Proxmox
      or not root, a taken `--ctid`, and an `--update` of a container with no install. Each stops
      before anything is changed.
- [ ] The network wait and the health check give up after 60 seconds. A failed health check prints
      `journalctl -u mealie-manager -n 50` and exits 1.
- [ ] The uv version is read from the `Dockerfile`, and the unit's `ExecStart` matches its `CMD` apart
      from the install root and the port.
- [ ] The secret key is never printed or passed as a command argument, and every file that holds it
      is created under `umask 077` and removed from the host afterwards.
- [ ] `--update` archives and pushes the source before it touches the old tree, keeps only `python/`,
      writes neither the env file, the data folder nor the unit, and takes the health check's port
      from the installed unit.
- [ ] The script follows the coding standard's shell rules (`set -euo pipefail`, bash 3.2, BSD and
      GNU tools) and is committed with git mode `100755`.
- [ ] The build record says that no real Proxmox run was made.
- [ ] `factory/validate all` passes.

## Notes

File mode: write the script with the Write tool, then
`git add --chmod=+x deploy/proxmox/create-lxc.sh`, and check with `git ls-files -s` that it shows
`100755`. This repo has `core.fileMode=false` (set during T067's recovery), so a `0644` file on disk
no longer shows as a change. Do not try `chmod` or `git restore`; both are denied.

Tests may run the script only with `--help`, a bad option or `--dry-run` (ADR-026), so the real-run
messages, waits and clean-up have no test. Review them by reading and say so in the records.

`tests/fakes/fake_host.py` stubs `git` and `timedatectl`, and makes `pct`, `pveam` and `pvesh` fail.
AT-062's update dry run must print no `/etc/mealie-manager`, `/var/lib/mealie-manager` or
`MEALIE_MANAGER_SECRET_KEY` anywhere in its output.

`deploy/docker/deploy.sh` is the pattern for the `run` helper, option parsing and usage errors.
