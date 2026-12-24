# T080 — Install on Proxmox with one command
Epic: E32
Milestone: M16
Depends on: T079
Size: L
Priority: 20
Acceptance tests: AT-071, AT-073

## Summary

`ct/mealie-manager.sh` creates a container on a Proxmox host and `install/mealie-manager-install.sh`
installs the latest release in it natively, replacing `create-lxc.sh`. A CI job runs the install
script in a Debian 13 container with systemd (PRD 013 features 1 and 2, change 1; ADR-028).

## Scope

In scope:
- `ct/mealie-manager.sh` and `install/mealie-manager-install.sh`, both mode `100755`, as ADR-028
  describes them: the one marked block, the defaults, the closing lines, the install steps, the
  private env file, the unit and the health wait.
- `ct/mealie-manager.sh` needs an `update_script` (the shared scripts call it). T081 writes the real
  one; here it only says that updating is not supported yet and exits, changing nothing.
- `tests/ci/proxmox-install.sh`, `tests/ci/fake-release.func` and the `proxmox-install` job in
  `ci.yml`, covering the install: health and version, non-root service, env file mode, no key in the
  output, and a restart of the container. No publishing step or new trigger.
- Delete `deploy/proxmox/`, `tests/acceptance/test_f61_proxmox_lxc.py`,
  `tests/acceptance/test_f67_proxmox_version.py` (both superseded) and
  `tests/integration/test_proxmox_usage.py`.
- Remove the `pct`, `pveam` and `pvesh` stubs from `tests/fakes/fake_host.py` and adjust
  `test_lookups_answer_and_proxmox_commands_fail` in `tests/integration/test_fake_host.py`. Other
  helpers keep their names and parameters.

Out of scope: the update and fallback (T081), the README and `LICENSE` (T082; the README still
describes `create-lxc.sh` until then), questions of its own, statistics of its own, ARM, Docker in
the container, opening the community pull request, publishing a release or changing repository
visibility.

## Acceptance Criteria

- [ ] AT-071 and AT-073 are enabled and pass.
- [ ] No shared function is copied or redefined in `ct/` or `install/`, and the product scripts have
      no test hook. Each `shellcheck` `disable` is narrow and has a reason.
- [ ] No test runs the install script or reaches the network, Docker or Proxmox.
- [ ] The `proxmox-install` job runs the checks listed in Scope, and `validate` and `docker` keep
      their names.
- [ ] Any further difference from the PRD forced by the community conventions is recorded with
      `factory-state decision add`.
- [ ] `factory/validate all` passes.
- [ ] The task record says the installer is not yet confirmed on real Proxmox.

## Notes

The upstream reference is in `factory/increments/13/upstream/` (git-ignored, so a task worktree may
not have it; never commit or copy it). ADR-028 states the facts the design needs; if more is needed
and the reference is not available, say so rather than guess a shared function's name.

The acceptance test runs `ct/mealie-manager.sh` against `tests/fakes/fake_build_func.py` with the
local `bash`, which may be 3.2 on macOS: keep the top level of the ct script free of bash 4 syntax.
The `proxmox-install` job can only be proved in GitHub CI.
