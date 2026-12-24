# Task Plan — T079: Make 6325 the default port

Task: T079
Run: RUN-2026-12-24-T079-PLAN
Date: 2026-12-24

## Goal

Mealie Manager listens on and is published on port 6325 in the Docker image, Compose and
`deploy/docker/deploy.sh`. Someone who already runs it learns from one README line that the default
was 8000 and that `--port 8000` keeps the old address.

## Acceptance Criteria

1. `Dockerfile`: `EXPOSE 6325`; the `HEALTHCHECK` URL is `http://127.0.0.1:6325/healthz`; `CMD` has
   `"--port", "6325"`.
2. `docker-compose.yml` maps `"6325:6325"`. Mealie stays `"9925:9000"`.
3. `ci.yml` `docker` job runs with `-p 6325:6325` and curls `http://localhost:6325/healthz`. Job names
   and every other line are unchanged.
4. `deploy.sh`: with no `--port`, the run line has `-p 6325:6325`, and the health URL and printed URL
   use 6325. With `--port 9000` it has `-p 9000:6325`. `--help` says the container port and default
   are 6325.
5. No `8000` remains in `Dockerfile`, `docker-compose.yml`, `ci.yml` or `deploy/docker/`.
6. README: outside "Proxmox VE LXC", `8000` appears on exactly one line, in "Docker host", which also
   contains `--port 8000`. All other addresses and examples say 6325.
7. Only `_run_line` and the three superseded tests are removed; every other test of AT-061 and AT-067
   passes unchanged.
8. `factory/validate all` passes.

Acceptance tests turned on: AT-070 (`tests/acceptance/test_f69_default_port.py`).

## Design

No UI, API or data model change. The only surface change is `deploy.sh`.

- `port="6325"`.
- Help line: `--port PORT       host port mapped to the container's 6325 (default 6325)`.
- Run line: `-p "$port:6325"`.

README upgrade note, its own paragraph after the defaults paragraph of "Docker host", kept on one
physical line (do not wrap it):

```
The default port was 8000 before this change; pass `--port 8000` to keep the old address.
```

## Approach

A literal replacement of the port in the files below. No app code, no port variable and no fallback
(ADR-028). `ExecStart`, uv version and everything else in the `Dockerfile` stay.

| File | Change |
|---|---|
| `Dockerfile` | `EXPOSE`, `HEALTHCHECK`, `CMD` (lines 33, 36, 38) |
| `docker-compose.yml` | line 18 |
| `.github/workflows/ci.yml` | lines 63 and 67; edit with the Edit tool (Bash may not touch `.github/`) |
| `deploy/docker/deploy.sh` | lines 9, 26, 205 |
| `README.md` | lines 34, 42, 45, 56, 95 (both numbers) and 199, plus the upgrade note |
| `tests/unit/test_packaging.py` | line 19: `^EXPOSE 6325$` |
| `tests/integration/test_docker_deploy.py` | line 87 URL becomes `:6325/healthz`; line 174 becomes ` -p 80:6325 ` |
| `tests/acceptance/test_f60_docker_deploy.py` | remove `_run_line`, the dry-run test, the first-run test and `import stat` |
| `tests/acceptance/test_f66_docker_build_version.py` | remove `test_f66_dry_run_build_passes_the_tagged_version` |
| `tests/acceptance/test_f69_default_port.py` | delete the five `@pytest.mark.skip` lines only |

Leave alone: the README "Proxmox VE LXC" subsection (line 137 still says 8000),
`deploy/proxmox/create-lxc.sh` and its tests (T080, T082), `src/`, and factory records. The `8000`
inside UUIDs in `tests/fakes/fake_mealie.py` and `tests/integration/test_suggestion_service.py` is
not a port.

## Slices

1. Remove the skip markers in `test_f69_default_port.py`; remove the superseded tests and
   `import stat`; update `test_packaging.py` and `test_docker_deploy.py`.
2. Change `Dockerfile`, `docker-compose.yml`, `deploy.sh` and `ci.yml`.
3. Change the README and add the upgrade note.
4. Run `factory/validate all`.

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | `test_f69_image_listens_on_6325`, `test_packaging.py` |
| 2, 3 | `test_f69_compose_and_ci_use_6325`; the CI `docker` job starts the image and curls 6325 |
| 4 | `test_f69_dry_run_publishes_to_6325`, `test_f69_first_run_starts_the_container_and_prints_the_url_on_6325`, `test_f69_build_from_a_tagged_checkout_publishes_to_6325`, `test_docker_deploy.py`; help text by review, with `test_f60_help_prints_the_usage` and the shellcheck test still passing |
| 5 | `test_f69_no_use_of_port_8000_remains` |
| 6 | `test_f69_compose_and_ci_use_6325` covers one 6325 address; QA searches the README for `8000` and expects only the upgrade note and the Proxmox subsection |
| 7 | diff review of the two superseded test files |
| 8 | `factory/validate all` |

`test_f61_*` (Proxmox) must still pass unedited: it reads the `Dockerfile` `CMD` but replaces its
port value before comparing.

## Risks

- Images published before this change listen on 8000. Until a release that includes it is published,
  a plain `deploy.sh` run (default `latest`) from this checkout maps to 6325 and fails its health
  check after replacing the old container. The same applies to `--image` pinned to an older tag.
  `--port` does not help, because it sets only the host side. `--build` works. Accepted: no fallback
  (ADR-028); the maintainer should release before upgrading a host this way.
- Until T080 and T082 land, the old Proxmox script and its README text still use 8000.

## Decisions

- The upgrade note is one physical line in "Docker host": PRD 013 asks for one line, and the pending
  AT-074 test requires it.
- `import stat` is also removed from `test_f60_docker_deploy.py`, because only a removed test used it
  and ruff would fail. Other helpers and constants there stay.
- `deploy.sh` gets no check for older images that listen on 8000: the breaking change is allowed with
  no fallback.
