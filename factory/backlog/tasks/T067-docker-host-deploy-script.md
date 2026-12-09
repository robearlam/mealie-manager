# T067 — Deploy to a Docker host with one script
Epic: E27
Milestone: M12
Depends on: None
Size: M
Priority: 100
Acceptance tests: AT-061

## Summary

`deploy/docker/deploy.sh` creates or upgrades a Mealie Manager container on any machine with Docker
(PRD 011 feature 2, ADR-026).

## Scope

In scope:
- `deploy/docker/deploy.sh` with the PRD's options, defaults, six steps, messages and exit codes.
- The dev dependency `shellcheck-py` (`uv add --dev shellcheck-py`), with `uv.lock`.
- `mealie-manager.env` added to `.gitignore`.
- Turning on AT-061.

Out of scope: the image workflow (T068), the Proxmox script and the README (milestone M13); any
change to `src/`, `Dockerfile`, `docker-compose.yml`, `ci.yml`, `tests/unit/test_packaging.py`,
pytest's `addopts` or `factory/stack.toml`; running against a real Docker host.

## Acceptance Criteria

- [ ] AT-061 is enabled and passes, with its `shellcheck` test run rather than skipped.
- [ ] The options, defaults and step order are the PRD's table and steps. `--tz` defaults to the
      content of `/etc/timezone`, else `UTC`.
- [ ] When the health check does not succeed within `MM_DEPLOY_HEALTH_TIMEOUT` seconds (default 60,
      polled every 2 seconds), the script prints the last 50 lines of `docker logs` and exits 1.
      `0` skips the poll and reports success.
- [ ] An existing env file is never changed. The key is never printed or passed as a command
      argument, and the file is created under `umask 077`.
- [ ] A dry run runs no command and creates nothing, and still makes the `docker` PATH check.
- [ ] A usage error (unknown option or missing value) exits 2 with the usage on stderr.
- [ ] The script follows the coding standard's shell rules (`set -euo pipefail`, bash 3.2, BSD and
      GNU tools) and is committed with git mode `100755`.
- [ ] `factory/validate all` passes.

## Notes

The editor tools do not set the executable bit. `git add --chmod=+x deploy/docker/deploy.sh` sets it
in the index; check the committed mode with `git show` or `git diff --cached`. If the mode does not
stick, say so in the task record; do not work around the guard.

`tests/fakes/fake_host.py` is the stand-in host and `tests/acceptance/deploy_helpers.py` runs and
lints a script; T068 and M13 use them too. The health-failure criterion has no acceptance test,
because the PRD says no test waits.
