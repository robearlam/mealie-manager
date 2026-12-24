# T079 — Make 6325 the default port
Epic: E31
Milestone: M16
Depends on: None
Size: S
Priority: 10
Acceptance tests: AT-070

## Summary

The Docker image, Compose, `deploy.sh`, CI and the README use port 6325 instead of 8000 (PRD 013
change 3, ADR-028).

## Scope

In scope:
- `Dockerfile` (`EXPOSE`, `HEALTHCHECK`, `CMD`), `docker-compose.yml` (`6325:6325`),
  `deploy/docker/deploy.sh` (default host port, container side of `-p`, help), the `docker` job in
  `.github/workflows/ci.yml`.
- README: every address, `docker run` example and description of the default port outside the
  "Proxmox VE LXC" subsection, and one line in "Docker host" saying the default port was 8000 and
  `--port 8000` keeps the old address.
- `tests/unit/test_packaging.py` (`EXPOSE`) and `tests/integration/test_docker_deploy.py` (the health
  check message and the `-p 80:8000` line).
- Remove the superseded tests only: `_run_line`,
  `test_f60_dry_run_prints_the_commands_and_creates_nothing` and
  `test_f60_first_run_creates_a_private_env_file_and_starts_the_container` from
  `test_f60_docker_deploy.py`, and `test_f66_dry_run_build_passes_the_tagged_version` from
  `test_f66_docker_build_version.py`. Every other test in both files stays unchanged.

Out of scope: `deploy/proxmox/create-lxc.sh` and its README subsection (T080 deletes the script,
T082 rewrites the text), app code, a fallback for port 8000, past factory records.

## Acceptance Criteria

- [ ] AT-070 is enabled and passes.
- [ ] No use of port 8000 remains in the `Dockerfile`, `docker-compose.yml`, `ci.yml` or
      `deploy/docker/`.
- [ ] Only the superseded tests listed in Scope are removed; the other tests of AT-061 and AT-067
      pass unchanged.
- [ ] `factory/validate all` passes.

## Notes

AT-070 replaces the port assertions of AT-061 and AT-067 (change intake, Behaviour Changes).
