# QA Review — T067: Deploy to a Docker host with one script

Task: T067
Run: RUN-2026-12-09-T067-QA-REV3
Date: 2026-12-09
Base commit: eb6251e525dd4ee9598ed6db7407aea9330df4f1
Reviewed: HEAD 4e7a942 (implementation in fac883f)

## Verdict

**Pass With Minor Issues**

The script does what PRD 011 feature 2, ADR-026 and the plan ask for. All 13 plan criteria are met, and
all 11 AT-061 tests are on, unchanged apart from removing the skip lines. `factory/validate all` passes
when re-run by QA. All issues are non-blocking. Several come from the PRD's own defaults (a stateless
script with a cwd-relative env file), or are inputs outside the documented ones that fail only after the
old container has been removed. They are grouped as one follow-up.

Not run (and not counted as passed): a real Docker daemon (excluded by PRD 011 "Out of scope"), and
bash 3.2 itself (QA may run only `factory/validate` and read-only git). Criterion 5 against real Docker
and the bash 3.2 part of the coding rules rest on reading the code. See the Test Coverage Review.

## Acceptance Criteria Review

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | 11 AT-061 tests pass, only skip lines removed; shellcheck not skipped | Met | `git diff` of `tests/acceptance/test_f60_docker_deploy.py` shows only the 11 `@pytest.mark.skip` lines removed. `factory/validate all`: 1950 passed, 37 skipped (same count as the build record). The visible skips are contract tests only. The `shellcheck-py` lock has a `macosx_11_0_arm64` and a `manylinux x86_64` wheel, so the binary starts here and in CI. The build record's focused run shows 19 passed, none skipped. |
| 2 | `--help` exits 0 on stdout; unknown or missing-value option exits 2 with usage on stderr; no machine check | Met | `deploy.sh:64-97` parses before any check. `usage_error` writes to stderr and exits 2. A value that is empty or starts with `--` counts as missing (`:80`). Tests: `test_f60_help_*`, `test_f60_unknown_option_*`, `test_missing_option_value_is_a_usage_error` (x2). |
| 3 | No docker gives exit 1 with the exact message and creates nothing, dry run included | Met | `:112-115` comes before the env-file step and does not depend on `dry_run`. Test: `test_f60_missing_docker_is_reported`. |
| 4 | PRD defaults; TZ from `/etc/timezone`, else UTC | Met | `:6-13`, `default_tz` `:49-56` with `read ... \|\| true` for a missing final newline. Computed only when it's needed (`:124`). Test: `test_time_zone_defaults_to_etc_timezone_else_utc`. |
| 5 | Step order, and the exact `docker run` words | Met (stub only) | Order `:112`, `:123`, `:153`, `:161`, `:166`, `:179`. The run words match the PRD exactly. Tests: `test_f60_dry_run_*`, `test_f60_first_run_*`. |
| 6 | New env file is 0600 with two lines; an existing one is never changed | Met | `umask 077` in a subshell, `printf` builtin (`:131-135`). Guarded by `[ ! -e ]`. Tests: `test_f60_first_run_*`, `test_f60_second_run_*` (byte-for-byte). |
| 7 | Key in no output and no command arguments | Met | The key is made inside the subshell and written by the `printf` builtin. `od` and `tr` get no key, and there is no `set -x`. Test: `test_f60_never_prints_the_secret_key` checks both stdout/stderr and every docker argument. |
| 8 | Host path: mkdir when missing, `chown 10001:10001` through sudo when not root; named volume gets neither; no `docker volume`; `rm` without `-v` | Met | `:141-151`, with the sudo prefix as `${sudo_cmd:+"$sudo_cmd"}`. Tests: `test_f60_host_path_volume_*`, `test_f60_second_run_*` (no `-v` on `rm`). |
| 9 | Dry run: `+ ` lines, docker never called, nothing created | Met | Every change goes through `run()`. `docker container inspect` is skipped by the `\|\|` short-circuit (`:161`). The env file only gets a `Would create` line. Tests: `test_f60_dry_run_*`, `test_dry_run_host_path_creates_nothing`. |
| 10 | Success message and exit 0; timeout gives last 50 log lines and exit 1; `0` skips the poll | Met | `:169-202`. The poll stops on counted sleeps or on `SECONDS`, and `docker logs ... \|\| true`. Tests: `test_healthy_container_is_reported`, `test_unhealthy_container_prints_the_logs_and_fails`, `test_missing_curl_stops_before_any_change`, plus AT-061 tests at timeout 0. |
| 11 | `shellcheck-py` in dev group and `uv.lock`; `.gitignore` ignores `mealie-manager.env` | Met | `pyproject.toml` dev `shellcheck-py>=0.11.0.1`; `uv.lock` 0.11.0.1; `.gitignore:14`. |
| 12 | Script committed as `100755` | Met | `git ls-files -s deploy/docker/deploy.sh` shows `100755 1be3388...`. |
| 13 | `factory/validate all` passes | Met | Re-run by QA: lint pass, typecheck pass (257 files), test pass (1950 passed, 37 skipped, 12 deselected). |

No mockup applies (CLI only), so `factory/validate screens` was not needed. `.github/workflows/` is
unchanged. No `src/` change.

**Bash 3.2 reading** (as the carry-forward asked): there is no `mapfile`, associative array, `${var,,}`,
`;&` or `[[ -v ]]`. The one array (`health_check`) is never empty under `set -u`, and the possibly empty
sudo prefix uses `${var:+"$var"}`, which bash 3.2 expands correctly. `$((10#...))`, `SECONDS`, `local`,
`[[ == pattern ]]`, `BASH_SOURCE` and quoted `"$(...)"` nesting all work in 3.2. BSD `od -An -N32 -tx1`
and `tr -d` give the same 64 hex characters as GNU. I found no construct that would fail on bash 3.2.

**Plan conformance:** this matches the plan's Design and Approach, including the dry-run wording, the
curl-only poll, the host path prepared before the pull and removal, and the `CDPATH` guard on the repo
root. The integration tests use `FakeHost` from `tests/fakes/` and plain shell stubs for `curl`/`sleep`.
No internal interface gets a stand-in (D-044).

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | `:11`/`:123`: cwd-relative default env file, and a missing file counts as a first install. A run from another directory writes a new key over the same named volume. | **Spec question** (non-blocking, I-1). The behaviour is confirmed, but PRD 011 F2 fixes both the default `./mealie-manager.env` and "if the env file doesn't exist, it creates it". Decision logged. |
| 2 | `:161`: the env file is only checked with `-e`. `docker run --env-file` reads it only after stop/rm, so an unreadable (root-owned 0600 after a sudo run) or directory path leaves nothing running. | **Confirmed defect, non-blocking** (I-2, Low). Only a mixed sudo/non-sudo run or a wrong path type triggers it. The volume and env file are untouched, and re-running correctly restores the app. |
| 3 | `:141`: a relative `--volume` such as `./data` or `srv/data` gets no mkdir/chown, and Docker may reject it after the old container is removed. | **Confirmed, non-blocking** (I-3, Low). PRD 011 F2 documents only "Named volume, or an absolute host path". The plan decided that only `/...` is a host path. Rejecting other path-like values before any change is part of the follow-up. |
| 4 | `:166`: `--port` is never validated. A bad or busy port fails after removal, and `127.0.0.1:9000` breaks the health URL. | **Confirmed, non-blocking** (I-3, Low). The busy port is a plan-accepted risk (Risks, last but one). `80OO` and `IP:PORT` are outside the PRD's "Host port". Validating digits before any change is part of the follow-up. |
| 5 | A plain re-run after a custom first run comes back up with the default volume, port and image. | **Spec question** (non-blocking, I-4). The script is stateless with these defaults, as PRD 011 F2 says. Decision logged. Belongs in the README task (PRD F4 "Docker host" section). |
| 6 | `:109`: `--image` is silently ignored with `--build`. | **Spec question** (non-blocking, I-5). This matches the plan decision (decision log, T067 Plan) and the PRD's fixed `mealie-manager:local` tag. Decision logged. |
| 7 | `mealie-manager.env` is not in `.dockerignore`, so `--build` from the repo root sends it in the build context. | **Confirmed, non-blocking** (I-6, Low). The `Dockerfile` copies only named paths (`pyproject.toml uv.lock .python-version README.md`, `src`, `alembic.ini`), so the key never enters an image. The context goes only to the host's own daemon. The plan lists this risk and puts `.dockerignore` out of scope. |

## Issues

All non-blocking. No blocking issue.

| ID | Severity | Issue | Why it does not block |
|---|---|---|---|
| I-1 | Medium (spec question) | A run from a different working directory, with the default `--env-file`, creates a new key and replaces the container on the same named volume. The stored Mealie/LLM keys then cannot be decrypted, and the health check still passes. | The PRD fixes the default and the create-when-missing rule. Proposed mitigation (needs a PRD change): refuse to create a new key when a container of that name already exists. |
| I-2 | Low | An existing env file that the user cannot read, or that is not a regular file, is caught only by `docker run`, after the old container is gone. | Outside normal use (mixed sudo use or a wrong path type). No data is lost, and a corrected re-run recovers. Fix: check `-f` and `-r` before any change. |
| I-3 | Low | A malformed `--port` (`80OO`, `127.0.0.1:9000`) or a relative `--volume` fails only after the old container has been removed, or reports a false health failure. | These inputs are outside the PRD's documented ones. Data and env file are kept, and a corrected re-run recovers. Fix: validate the port as digits 1-65535 and reject path-like volumes not starting with `/`, both at parse time. |
| I-4 | Low (spec question) | A re-run without the first run's options recreates the container with the defaults. | PRD-defined stateless behaviour. Document "repeat the same options to upgrade" in the README task. |
| I-5 | Low (spec question) | `--image` with `--build` is ignored silently. | A recorded plan decision. A stderr note would be enough. |
| I-6 | Low | `.dockerignore` lacks `mealie-manager.env`. | The key is not copied into the image, and the context stays with the local daemon. One-line hardening. |
| I-7 | Low | `default_tz` does not trim surrounding whitespace or a trailing `\r` from `/etc/timezone`, while the integration test's expected value is `.strip()`ed. | Real `/etc/timezone` files hold the bare zone name. It would matter only on an unusual host. |

## Test Coverage Review

- Each plan criterion has a test that would fail without the script: the 11 AT-061 tests plus 8
  integration tests in `tests/integration/test_docker_deploy.py`, covering health ok/fail, missing curl,
  missing option values, a bad timeout, the default TZ and a dry run with a host path. Criteria 11 and 12
  were checked by reading the files and with `git ls-files -s`, as the plan says.
- The tests are deterministic: `FakeHost` docker stub, shell stubs for `curl` and `sleep`, `tmp_path`
  only, no network, no waiting, no `sudo` (the host-path test runs through the fake host's `sudo`/`chown`).
- Gaps (non-blocking): no test for an existing unreadable env file (I-2) or a malformed port (I-3). No
  test pins the timeout path's "elapsed `SECONDS`" stop, because that needs real time.
- **Checks not run:** a real Docker daemon (excluded by PRD 011; the first real run is manual). Criteria
  5 and 10 against real `docker`/`curl` depend on it. Bash 3.2 itself was not run by QA, and the version
  the test suite used was not recorded. Compatibility was judged by reading only (see above).
- No earlier active acceptance test was weakened: only skip markers were removed from AT-061.

## Follow-ups

**Candidate follow-up task — harden deploy.sh inputs before the old container is removed:**

- Validate `--port` as an integer from 1 to 65535 at parse time (I-3).
- Reject a `--volume` that contains `/` but does not start with `/` (I-3).
- Before any change, require an existing env file to be a readable regular file (I-2).
- Refuse to create a new key when a container with that name already exists, unless the user confirms or
  passes the env file (I-1; needs a PRD 011 F2 amendment).
- Print a stderr note when `--image` is given with `--build` (I-5).
- Add `mealie-manager.env` to `.dockerignore` (I-6).
- Trim whitespace from the `/etc/timezone` line (I-7).
- README (PRD F4 task): tell users to repeat the first run's options when upgrading (I-4).
