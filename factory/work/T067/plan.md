# Task Plan — T067: Deploy to a Docker host with one script

Task: T067
Run: RUN-2026-12-09-T067-PLAN
Date: 2026-12-09

## Goal

`deploy/docker/deploy.sh` creates a Mealie Manager container on any machine with Docker, and
running it again upgrades that container (PRD 011 feature 2, `factory/prds/011-mealie-manager-deploy.md`;
ADR-026). The secret key is made once, kept in a private env file and never shown, and the data
volume survives every upgrade.

## Acceptance Criteria

PRD acceptance test turned on: **AT-061** (`tests/acceptance/test_f60_docker_deploy.py`, 11 tests).

1. All 11 tests in that file pass with their `@pytest.mark.skip` lines removed and no other change
   to the file. The `shellcheck` test passes; it is not reported as skipped.
2. `--help` prints the usage to stdout and exits 0. An unknown option, or an option with a missing
   value, prints the usage to stderr and exits 2. Neither makes any check of the machine or creates
   anything.
3. With no `docker` on `PATH` the script exits 1 with exactly
   `Docker is not installed or not on the PATH.` and creates nothing. This holds for a dry run too.
4. Defaults are the PRD's table. `--tz` defaults to the first line of `/etc/timezone` when that file
   is readable and not empty, else `UTC`.
5. Step order: docker check, env file, pull or build, stop and remove an existing container of that
   name, `docker run`, health check. The `docker run` words are exactly
   `run -d --name NAME --restart unless-stopped -p PORT:8000 -v VOLUME:/data --env-file FILE IMAGE`.
6. A new env file has mode `0600` and the two lines `MEALIE_MANAGER_SECRET_KEY=<64 hex chars>` and
   `TZ=<tz>`. An existing env file is never changed.
7. The key appears in no output and in no command's arguments.
8. A host-path `--volume` is created when missing and given `chown 10001:10001`, through `sudo` when
   not root. A named volume gets neither. No `docker volume` command is ever run, and `docker rm`
   has no `-v`.
9. A dry run prints each command as a `+ ` line, runs none of them (`docker` is never called) and
   creates no file or folder.
10. When `/healthz` answers, the script prints `Mealie Manager is running at http://<host>:PORT` and
    exits 0. When it does not answer within `MM_DEPLOY_HEALTH_TIMEOUT` seconds (default 60, polled
    every 2 seconds), it prints the last 50 lines of `docker logs` and exits 1. `0` skips the poll
    and reports success.
11. `shellcheck-py` is in the `dev` dependency group and in `uv.lock`; `.gitignore` ignores
    `mealie-manager.env`.
12. The script is committed with git mode `100755`.
13. `factory/validate all` passes.

## Design

CLI surface only. No UI, route, data model or `src/` change.

### Usage text (stdout for `--help`, stderr after a one-line reason on a usage error)

```
Usage: deploy/docker/deploy.sh [--image IMAGE] [--build] [--name NAME] [--port PORT]
                               [--volume VOLUME] [--env-file FILE] [--tz TZ] [--dry-run] [--help]

Create or upgrade a Mealie Manager container on this Docker host.

  --image IMAGE     image to pull and run (default ghcr.io/robearlam/mealie-manager:latest)
  --build           build this checkout and tag it mealie-manager:local instead of pulling
  --name NAME       container name (default mealie-manager)
  --port PORT       host port mapped to the container's 8000 (default 8000)
  --volume VOLUME   named volume or absolute host path for /data (default mealie-manager-data)
  --env-file FILE   secret key and TZ file (default ./mealie-manager.env)
  --tz TZ           time zone for a new env file (default /etc/timezone, else UTC)
  --dry-run         print the commands, run none
  --help            show this help
```

### Behaviour, in execution order

1. **Parse arguments.** `--help` prints and exits 0. Unknown argument: `Unknown option: <arg>`, usage,
   exit 2. A value option with no next word, an empty one, or one starting `--`:
   `Missing value for <option>.`, usage, exit 2. `--opt=value` and `-h` are unknown options.
2. `MM_DEPLOY_HEALTH_TIMEOUT` (`${MM_DEPLOY_HEALTH_TIMEOUT:-60}`): not all digits exits 2 with a
   one-line message on stderr; read it as base 10.
3. With `--build`, the image is `mealie-manager:local` whatever `--image` says.
4. **Docker check** (`command -v docker`), also in a dry run. Message to stderr, exit 1.
5. **curl check**, only when not a dry run and the timeout is above 0:
   `curl is needed for the health check and is not on the PATH.`, exit 1.
6. **Env file**, only when `[ ! -e "$env_file" ]`:
   - real run: in a subshell under `umask 077`, set the key from
     `od -An -N32 -tx1 /dev/urandom | tr -d ' \n'`, then write both lines with the `printf` builtin
     redirected to the file. Then print `Created <file> with a new secret key.`
   - dry run: print the plain line `Would create <file> (mode 0600) with a new secret key and TZ=<tz>.`
7. **Host path**, only when the volume starts with `/`: set a `sudo` prefix if `id -u` is not 0;
   `mkdir -p` when the folder is missing, then `chown 10001:10001` (every run), both with the prefix.
8. `docker pull IMAGE`, or `docker build -t mealie-manager:local <repo root>`.
9. Real run: if `docker container inspect NAME` succeeds (output discarded), `docker stop NAME` and
   `docker rm NAME`. Dry run: print both without asking.
10. `docker run ...` as in criterion 5.
11. **Health**, URL `http://127.0.0.1:PORT/healthz`:
    - dry run: if the timeout is above 0, print
      `+ curl -fsS --max-time 2 --noproxy 127.0.0.1 <url>`; exit 0 with no success message.
    - timeout 0: print the success message, exit 0.
    - else loop: try `curl` with those arguments, output discarded; on success print the success
      message and exit 0. Stop when the counted sleep time or the elapsed bash `SECONDS` has reached
      the timeout; otherwise `sleep 2` and add 2 to the count.
    - on giving up: print `Mealie Manager did not answer at <url> within <N> seconds. Last 50 log lines:`
      to stderr, run `docker logs --tail 50 NAME` (its failure must not change the exit code), exit 1.

`<host>` is the output of `hostname`, else `localhost`.

## Approach

One bash script, about 150 lines, with no library file. Everything that acts on the machine
(`docker pull|build|stop|rm|run`, `mkdir`, `chown`) goes through one helper so a dry run cannot miss
one:

```bash
run() {
  if [ "$dry_run" -eq 1 ]; then
    printf '+ %s\n' "$*"
  else
    "$@"
  fi
}
```

Rules from ADR-026 and the coding standard that shape the code:

- `#!/usr/bin/env bash`, `set -euo pipefail`; bash 3.2 and BSD/GNU tools: no `mapfile`, associative
  arrays or `${var,,}`; never expand a possibly empty array bare (keep the `sudo` prefix as two
  explicit branches, or `${prefix[@]+"${prefix[@]}"}`).
- Repo root: `dirname` of `${BASH_SOURCE[0]}`, then `/../..`, resolved with `pwd -P` (the test
  compares it with Python's resolved path). Guard against `CDPATH`.
- Before the docker check use only builtins, `dirname`, `cat`, `head` and the like: the
  missing-docker test runs with a `PATH` holding only the tools listed in
  `tests/fakes/fake_host.py` (`_BASIC_TOOLS`; no `sleep`, no `curl`).
- `read` on a file without a final newline returns non-zero; do not let `set -e` end the script
  when reading `/etc/timezone`.
- Compute the time zone only when it is needed for the env file and `--tz` was not given.

Files affected:

| File | Change |
|---|---|
| `deploy/docker/deploy.sh` | new |
| `pyproject.toml`, `uv.lock` | `uv add --dev shellcheck-py` |
| `.gitignore` | add the line `mealie-manager.env` |
| `tests/acceptance/test_f60_docker_deploy.py` | delete the 11 skip lines |
| `factory/backlog/acceptance.toml` | AT-061 `enabled = true` |
| `tests/integration/test_docker_deploy.py` | new (see Test Plan) |

Not to change: `src/`, `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `ci.yml`,
`tests/unit/test_packaging.py`, pytest `addopts`, `factory/stack.toml`,
`tests/fakes/fake_host.py`, `tests/acceptance/deploy_helpers.py`.

## Slices

1. `uv add --dev shellcheck-py`; add `mealie-manager.env` to `.gitignore`.
2. Script skeleton: shebang, options, usage, exit codes, docker check. Remove the skip lines for the
   syntax, shellcheck, help, unknown-option and missing-docker tests.
3. `run` helper, env file, host-path volume, pull/build, stop/remove, `docker run`, dry run. Remove
   the remaining skip lines.
4. curl check and health poll, with `tests/integration/test_docker_deploy.py`.
5. Set AT-061 enabled; run `factory/validate all` and confirm the `-rs` summary lists no skip for
   `test_f60_script_passes_shellcheck`.
6. Last, after every other edit to the script: `git add --chmod=+x deploy/docker/deploy.sh`, and
   check with `git ls-files -s deploy/docker/deploy.sh` (must start `100755`). Check again on the
   commit. If the mode does not stick, record that in the task record; do not work around the guard.

## Test Plan

Acceptance (AT-061, existing, `tests/acceptance/test_f60_docker_deploy.py`):

| Criterion | Test |
|---|---|
| 1, 13 (lint) | `..._passes_bash_syntax_check`, `..._passes_shellcheck` |
| 2 | `..._help_prints_the_usage`, `..._unknown_option_prints_the_usage_to_stderr` |
| 3 | `..._missing_docker_is_reported` |
| 5, 9 | `..._dry_run_prints_the_commands_and_creates_nothing`, `..._dry_run_build_builds_this_checkout` |
| 5, 6, 10 (timeout 0) | `..._first_run_creates_a_private_env_file_and_starts_the_container` |
| 6, 8 | `..._second_run_upgrades_and_keeps_the_env_file` |
| 7 | `..._never_prints_the_secret_key` |
| 8 | `..._host_path_volume_is_created_and_owned_by_the_app_user` |

New `tests/integration/test_docker_deploy.py`, for what the PRD examples leave open. Use
`FakeHost`, `run_script` and `tmp_path`; every run passes `--env-file` under `tmp_path`. For `curl`
and `sleep`, the test writes small `#!/bin/sh` stubs that log their arguments into its own folder,
placed ahead of `host.bin` on `PATH`. No test waits, and none reaches the network.

| Test | Proves |
|---|---|
| `test_healthy_container_is_reported` (timeout 60, `curl` exits 0, `--port 9000`) | 10: exit 0, success message, curl got `http://127.0.0.1:9000/healthz`, no sleep, no `docker logs` |
| `test_unhealthy_container_prints_the_logs_and_fails` (timeout 4, `curl` exits 7) | 10: exit 1, sleeps are `2` each, at most 3 curl calls, docker call `logs --tail 50 mealie-manager` |
| `test_missing_curl_stops_before_any_change` (`PATH` = the `env_without_docker` tools plus a folder with a link to `host.bin/docker`; timeout 60) | exit 1, the message, no env file, `host.calls("docker") == []` |
| `test_missing_option_value_is_a_usage_error` (parametrized: `--port` last; `--name --dry-run`) | 2: exit 2, usage on stderr, no docker call, nothing created |
| `test_non_numeric_health_timeout_is_a_usage_error` | exit 2, nothing created |
| `test_time_zone_defaults_to_etc_timezone_else_utc` (no `--tz`) | 4: expected value is worked out in the test from `/etc/timezone` if present, else `UTC` |
| `test_dry_run_host_path_creates_nothing` (`--dry-run --volume <tmp>/data`, default timeout, with a `curl` stub) | 9: `+ ... mkdir -p`, `+ ... chown 10001:10001` and `+ curl` lines; folder and env file absent; `chown`, `sudo`, `docker`, `curl` never called |

QA checks by reading or by command: criterion 11 (`pyproject.toml`, `uv.lock`, `.gitignore`),
criterion 12 (`git ls-files -s`), the bash 3.2 rules, and that no path prints the key (including
no `set -x`).

## Risks

- `git add --chmod=+x` sets the index only. A later plain `git add` of the script (or `git add -A`)
  can put it back to `100644`, so it must be the last staging step and be re-checked after commit.
- `shellcheck-py` needs a wheel for the platform; its source build downloads from GitHub, which the
  sandbox may refuse. If `uv add` or the shellcheck test fails for that reason, report it: a skipped
  shellcheck test does not meet criterion 1.
- The `shellcheck` on this machine and in CI is the locked one, but bash differs (3.2 on macOS, 5.x
  in CI); keep to constructs both accept.
- No run against a real Docker daemon. `docker` behaviour is proven only against the stub; the first
  real run is by hand.
- The old container is removed before the new one starts, so a failing `docker run` (port in use)
  leaves nothing running until the script is run again. The data volume and env file are unaffected.
- `--build` sends the checkout as build context, which includes a `mealie-manager.env` in the repo
  root (`.dockerignore` is out of scope). The `Dockerfile` copies only named paths, so the key does
  not enter the image.

## Decisions

Each is also in the decision log.

- Health poll uses `curl` only; a real run with a non-zero timeout and no `curl` exits 1 before
  changing anything. One tool behaves the same everywhere, and a missing one must not report a
  healthy app as failed.
- The poll stops when either the counted 2-second sleeps or the elapsed seconds reach the timeout.
  This keeps the 60-second limit when a request hangs, and a stub `sleep` lets it be tested without
  waiting.
- A dry run describes env-file creation on a plain line, prints the `curl` line only when the timeout
  is above 0, and prints no success message. A file write is not a command, and nothing was started.
- A host-path volume is prepared before the pull and removal, with `sudo` on `mkdir` and `chown`
  when not root, and `chown` on every run. A `sudo` failure then leaves the old container running.
- An option value that is empty or starts `--` counts as missing, and a non-numeric health timeout
  exits 2. This stops `--name --dry-run` doing a real run.
- `--build` ignores `--image`; only a `--volume` starting `/` is a host path; `<host>` is `hostname`,
  else `localhost`.
