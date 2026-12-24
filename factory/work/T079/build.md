# Build Record — T079: Make 6325 the default port

Task: T079
Run: RUN-2026-12-24-T079-BUILD
Date: 2026-12-24

## Summary

The default port is now 6325 in the Docker image, Compose, CI's `docker` job and
`deploy/docker/deploy.sh`. The README says 6325 outside the Proxmox subsection and has a one-line
upgrade note in "Docker host" (`--port 8000` keeps the old address). No app code changed.

CI change: the `docker` job in `.github/workflows/ci.yml` runs the image with `-p 6325:6325` and
curls `http://localhost:6325/healthz`, because the image now listens on 6325. No step was removed,
skipped or narrowed.

The superseded tests were removed as the plan says (two in `test_f60_docker_deploy.py`, with
`_run_line` and the now unused `import stat`, and one in `test_f66_docker_build_version.py`).

Follow-ups:

- Images published before this change listen on 8000. Until a release includes it, a plain
  `deploy.sh` run (default `latest`) fails its health check after replacing the container. Release
  before upgrading a host this way; `--build` works meanwhile.
- The Proxmox script and README subsection still use 8000 until T080 and T082.

## Files Changed

- `Dockerfile`
- `docker-compose.yml`
- `.github/workflows/ci.yml`
- `deploy/docker/deploy.sh`
- `README.md`
- `factory/backlog/acceptance.toml`
- `tests/acceptance/test_f60_docker_deploy.py`
- `tests/acceptance/test_f66_docker_build_version.py`
- `tests/acceptance/test_f69_default_port.py`
- `tests/integration/test_docker_deploy.py`
- `tests/unit/test_packaging.py`

## Validation Evidence

`factory/validate all`: PASS (3/3).

- lint (`ruff check`, `ruff format --check`): PASS, 281 files already formatted.
- typecheck (`mypy`): PASS, no issues in 275 source files.
- test (`pytest`): PASS, 2056 passed, 44 skipped, 12 deselected, 11 warnings. The skips include the
  contract tests, which need `MEALIE_TEST_URL`.

The image was not built or started here; the CI `docker` job does that.

A search for `8000` in `README.md`, `Dockerfile`, `docker-compose.yml` and `deploy.sh` finds only
the README upgrade note and the Proxmox subsection. `ci.yml` is covered by
`test_f69_no_use_of_port_8000_remains`.

## Acceptance Tests Enabled

- AT-070 (`tests/acceptance/test_f69_default_port.py`): skip markers removed, `enabled = true`,
  passing.
