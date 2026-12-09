# T070 — Refuse bad Docker deploy inputs before the old container is removed
Epic: E27
Milestone: M13
Depends on: T067
Size: S
Priority: 20
Acceptance tests: None

## Summary

`deploy/docker/deploy.sh` stops on inputs that today fail only after the running container has been
removed (follow-up from T067's review, issues I-2, I-3 and I-5 to I-7).

## Scope

In scope: `deploy/docker/deploy.sh`, `.dockerignore` and `tests/integration/test_docker_deploy.py`.

Out of scope: refusing to create a new key when a container already exists (needs a PRD change); a
check that the port is free; storing the first run's options; the README (T071); the Proxmox script;
`Dockerfile`, `docker-compose.yml` and `.github/`.

## Acceptance Criteria

- [ ] A `--port` that is not a whole number from 1 to 65535 (for example `80OO` or `127.0.0.1:9000`)
      exits 2 with a message and the usage on stderr, before any check of the machine.
- [ ] A `--volume` that contains `/` but does not start with `/` exits 2 the same way.
- [ ] An existing `--env-file` path that is not a readable regular file exits 1 with a message that
      names the path, before the image is pulled or built and before any container is stopped.
- [ ] `--image` together with `--build` prints a note on stderr that `--image` is ignored, and the run
      continues as today.
- [ ] The default time zone has no surrounding spaces or carriage return.
- [ ] `.dockerignore` lists `mealie-manager.env`.
- [ ] Each of the first four has a test in `tests/integration/test_docker_deploy.py` that fails
      without the change and shows that `docker stop` and `docker rm` were not called where the
      script stops.
- [ ] AT-061 passes unchanged, and the script keeps git mode `100755`.
- [ ] `factory/validate all` passes.

## Notes

The coding standard's shell rules still apply (bash 3.2, `shellcheck` clean). The existing tests use
`tests/fakes/fake_host.py`; no test calls Docker or `sudo` for real (ADR-026).
