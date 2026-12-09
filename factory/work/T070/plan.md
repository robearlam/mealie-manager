# Task Plan — T070: Refuse bad Docker deploy inputs before the old container is removed

Task: T070
Run: RUN-2026-12-09-T070-PLAN
Date: 2026-12-09

## Goal

`deploy/docker/deploy.sh` refuses inputs that today fail only after the running container has been
stopped and removed: a malformed `--port`, a malformed `--volume`, and an `--env-file` path that
exists but cannot be read as a file. A mistake in these now leaves the old container running. Three
small clean-ups ride along: a note when `--image` is ignored by `--build`, a trimmed default time
zone, and `mealie-manager.env` in `.dockerignore` so the key never enters a build context.

## Acceptance Criteria

1. `--port VALUE` where VALUE is not a whole number from 1 to 65535 (`80OO`, `127.0.0.1:9000`, `0`,
   `65536`, `-1`, `123456`) exits 2. Stderr has a message naming `--port` and the value, then the
   usage text. Nothing else has run: no `docker` call, no file created, and this happens even when
   `docker` is not on the PATH (a usage error comes before any machine check, ADR-026).
2. `--volume VALUE` that contains `/` but does not start with `/` (`data/x`, `./data`, `~/x`) exits 2
   the same way. A bare name (`mealie-manager-data`) and an absolute path still pass.
3. An `--env-file` path that exists (or is a dangling symlink) but is not a readable regular file (a
   directory, a dangling symlink) exits 1. Stderr names the path. No `docker pull`, `build`, `stop`
   or `rm` has been called, and the existing container is still in the host's container list. A dry
   run stops the same way, since the check only reads.
4. `--image X --build` writes a note to stderr that `--image` is ignored. The run continues as today
   (`mealie-manager:local` is built and run). `--build` alone, and `--image` alone, print no note.
5. The default time zone, read from `/etc/timezone`, has no leading or trailing whitespace and no
   carriage return. An empty or blank file gives `UTC`.
6. `.dockerignore` has a line `mealie-manager.env`.
7. Tests for criteria 1 to 4 are in `tests/integration/test_docker_deploy.py`. Each fails against the
   current script. Where the script stops, each shows that `docker stop` and `docker rm` were not
   called (with a container pre-seeded in the fake host, so a regression would call them).
8. AT-061 (`tests/acceptance/test_f60_docker_deploy.py`) passes unchanged. `deploy.sh` keeps git mode
   `100755` and stays clean under `bash -n` and `shellcheck`. `factory/validate all` passes.

PRD acceptance test turned on: none. AT-061 is the regression guard.

## Design

CLI surface only (the script's options; no new options). Messages, all on stderr:

- `Invalid value for --port: <value> (use a whole number from 1 to 65535).` then usage, exit 2.
- `Invalid value for --volume: <value> (use a volume name or an absolute path).` then usage, exit 2.
- `Cannot read the env file <path>: it is not a readable regular file.` exit 1, no usage.
- `Note: --image is ignored with --build; the image is built and tagged mealie-manager:local.` exit
  code unchanged.

Order inside the script:

1. Option loop (unchanged), now recording `image_given=1` when `--image` is parsed.
2. Directly after the loop, before the `MM_DEPLOY_HEALTH_TIMEOUT` check: validate `--port` and
   `--volume` (both exit 2 through `usage_error`, which prints the message then the usage).
3. Existing health-timeout check, `--build` image override (now with the note), docker and curl PATH
   checks.
4. New: env file check, before the create-if-missing block, so before any pull, build, stop or rm.
5. The rest is unchanged.

No data model, route or UI change.

## Approach

All changes are in bash 3.2-safe constructs.

- Port: `case "$port" in '' | *[!0-9]*) fail ;; esac`, then reject a length over 5 (guards the
  arithmetic), then `port=$((10#$port))` and reject below 1 or above 65535. Using the normalised
  number means `0080` is passed to Docker as `80` and the health URL matches.
- Volume: `case "$volume" in /*) ok ;; */*) fail ;; esac`. A name with no slash is a named volume.
- Env file: `if [ -e "$env_file" ] || [ -L "$env_file" ]; then [ -f ] && [ -r ] || fail; fi`. `-f`
  follows symlinks, so a symlink to a real file is accepted. A path that does not exist is still
  created as today.
- `--image` note: a flag set in the option loop and tested where `build=1` overrides `image`. Use
  `printf ... >&2`.
- Default time zone: after the `read`, strip a trailing `\r` and surrounding whitespace with
  parameter expansion (`line="${line%$'\r'}"`, then trim with `[:space:]` patterns). The existing
  `${line:-UTC}` then covers an empty result.
- `.dockerignore`: add `mealie-manager.env`, next to `.env`.

Files changed: `deploy/docker/deploy.sh`, `.dockerignore`, `tests/integration/test_docker_deploy.py`.
Nothing else (the README, Proxmox script, `Dockerfile`, compose file and `.github/` are out of
scope).

## Slices

1. Tests first in `tests/integration/test_docker_deploy.py` for criteria 1 to 4 and 6. Confirm they
   fail on the current script.
2. Port and volume validation in `deploy.sh` (after the option loop).
3. Env file check in `deploy.sh`.
4. `--image` with `--build` note.
5. Default time zone trim.
6. `.dockerignore` line.
7. Run `factory/validate lint`, `typecheck`, `test` (including `test_f60_docker_deploy.py` and the
   shellcheck test), then `factory/validate all`. Check `git ls-files -s deploy/docker/deploy.sh`
   still shows `100755`.

## Test Plan

All in `tests/integration/test_docker_deploy.py`, using `FakeHost`, the `_deploy` helper and
`MM_DEPLOY_HEALTH_TIMEOUT=0`. Where the script must stop, seed a running container by writing
`["mealie-manager"]` to `host.state / "containers.json"` first, and check afterwards that the list
is unchanged.

- Criterion 1: `test_bad_port_is_a_usage_error`, parametrised over `80OO`, `127.0.0.1:9000`, `0`,
  `65536`, `-1`, `123456`. Run with `host.env_without_docker(...)` so a pass shows the check comes
  before the docker check. Assert exit 2, `--port` and the value in stderr, usage in stderr, and an
  empty work folder. Add one positive case: `--port 0080 --dry-run` prints `-p 80:8000`.
- Criterion 2: `test_bad_volume_is_a_usage_error`, parametrised over `data/x`, `./data`, `~/x`, same
  assertions with `--volume`. A positive check: `--volume mealie-manager-data --dry-run` still
  succeeds.
- Criterion 3: `test_unreadable_env_file_stops_before_any_change`, parametrised over a directory and
  a dangling symlink at the env path. Assert exit 1, the path in stderr, no `pull`, `build`, `stop`
  or `rm` in `host.calls("docker")`, and the seeded container still listed. Also run it with
  `--dry-run`. No `chmod 000` case: it would pass as root and needs a runtime skip, which the
  testing standard allows only for shellcheck.
- Criterion 4: `test_image_with_build_prints_a_note`: `--image x --build --dry-run`, assert
  `--image is ignored` in stderr, exit 0, and a `docker build` line for `mealie-manager:local` in
  stdout. A second case asserts `--build` alone has no note.
- Criterion 5: no new test. `/etc/timezone` is fixed by the host and the script has no override.
  The existing `test_time_zone_defaults_to_etc_timezone_else_utc` keeps passing, and the trim is
  reviewed by reading.
- Criterion 6: `test_dockerignore_lists_the_env_file` reads `.dockerignore` and checks for the line.
- Criterion 8: `test_f60_docker_deploy.py`, the existing shellcheck and `bash -n` tests, and
  `factory/validate all`.

## Risks

- The time zone trim has no automated test. The code is a few lines of parameter expansion, and
  shellcheck and the existing time zone test cover regressions.
- Quoting in `${line%$'\r'}` and the trim patterns on bash 3.2. Build should run the script under
  `/bin/bash` on macOS, which is 3.2.
- Rejecting `./data` as a volume stops someone who meant a bind mount. The usage text already says
  "absolute host path", so the message points to that.
- Root or `-r` true for unreadable files: a mode `000` file passes the check as root. Not testable
  without a runtime skip, and not worse than today.

## Decisions

- Port is normalised with `10#` arithmetic and the normalised value is used everywhere — it avoids
  octal reading of `0080` and keeps `-p` and the health URL equal.
- A dangling symlink at the env path is treated as unreadable (exit 1), not as a missing file to be
  created — writing through it would put the key somewhere the user did not choose.
- The env file check runs in a dry run too, and after the docker and curl PATH checks — it only
  reads, and a dry run should show the same refusal as a real run.
- Message wording is mine where the task gave none; tests assert the key phrases (option name,
  value, path, `--image is ignored`) — the PRD fixes none of these messages.
- No test for the time zone trim — the script reads a fixed system path, and a test seam would
  change the script's surface beyond this task.
