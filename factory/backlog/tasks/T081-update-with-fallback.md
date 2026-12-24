# T081 — Update the container, falling back if it fails
Epic: E32
Milestone: M16
Depends on: T080
Size: M
Priority: 30
Acceptance tests: AT-072

## Summary

Running the script inside the container (or `update`) installs the latest release, and puts the
previous version and database back if anything fails (PRD 013 feature 3, ADR-028 "Update and fall
back").

## Scope

In scope:
- `update_script` in `ct/mealie-manager.sh`: the release check, the interrupted-update recovery, the
  single database backup, the previous folder, the build and health wait in a subshell, the
  restore and its message.
- Extending `tests/ci/proxmox-install.sh` with: update to a newer release, update again (no
  restart), a release that fails to build, and one that migrates and then fails to start. Both
  failures restore the previous version and data.

Out of scope: rewriting the systemd unit on update, upgrading anything else in the container, more
than one backup, the README (T082).

## Acceptance Criteria

- [ ] AT-072 is enabled and passes.
- [ ] Already on the latest release: a message, no restart, nothing changed.
- [ ] A failed download, build or start (no `/healthz` answer within 60 seconds) restores the
      previous program and database, leaves the service running and exits non-zero with `Update to
      vX failed: vY has been restored and is running` (or says it is not running).
- [ ] An update never writes `/etc/mealie-manager/env` or the unit file.
- [ ] The `proxmox-install` job runs the four update scenarios in Scope and checks version and data
      after each.
- [ ] No test runs `update_script`; `factory/validate all` passes.

## Notes

ADR-028 says why the subshell must not be tested with `||` or `if`.
