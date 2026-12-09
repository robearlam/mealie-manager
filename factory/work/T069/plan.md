# Task Plan — T069: Install and upgrade on Proxmox VE with one script

Task: T069
Run: RUN-2026-12-09-T069-PLAN
Date: 2026-12-09

## Goal

`deploy/proxmox/create-lxc.sh`, run as root on a Proxmox VE 8 host from a checkout of this repo, creates an
unprivileged Debian 12 LXC with Mealie Manager installed natively (uv, a virtualenv, systemd) and running,
and `--update ID` later replaces the code and restarts the service, keeping the secret key and the data.
This is PRD 011 feature 3 under ADR-026. No `src/`, `Dockerfile`, `.github/` or Docker script change.

## Acceptance Criteria

Tests that turn on: AT-062, which is `tests/acceptance/test_f61_proxmox_lxc.py` (11 tests, each now carrying
`@pytest.mark.skip(reason="pending: F61 proxmox LXC script")`). Build deletes those marker lines and changes
nothing else in the file. The shellcheck test runs, not skips.

1. `bash -n` and `shellcheck` (the locked `shellcheck-py`) are clean.
2. `--help` prints the usage to stdout (script name, every option incl. `--update`) and exits 0. An unknown
   option prints the usage to stderr and exits 2.
3. Options and defaults are the PRD table: ctid (next free id from `pvesh get /cluster/nextid`; `100` in a
   dry run), hostname `mealie-manager`, storage `local-lvm`, template-storage `local`, bridge `vmbr0`, ip
   `dhcp`, cores 2, memory 1024, disk 4, port 8000, tz from `timedatectl show -p Timezone --value` else `UTC`.
4. Usage errors exit 2 before any check of the machine, with the usage on stderr: unknown option; missing
   value (a value starting with `--`, or empty, counts as missing, so `--update --dry-run` is a usage error);
   static `--ip` without `--gateway` prints exactly `--gateway is required with a static --ip.`
5. Outside a dry run, in this order and each before anything is changed: not root or no `pct`/`pveam` ->
   `Run this on a Proxmox VE host as root.` exit 1; `--ctid` taken (`pct status ID` succeeds) ->
   `Container ID <ID> already exists.` exit 1; `--update` target missing or without `/opt/mealie-manager` ->
   `Container <ID> has no Mealie Manager install to update.` exit 1. A dry run skips all of these.
6. Create follows PRD steps 1 to 9; Update follows the PRD's update steps (see Design for the printed lines).
7. The network wait (`getent hosts deb.debian.org` in the container) and the health check each give up after
   60 s. A failed health check prints `Mealie Manager did not answer at <url> within 60 seconds. Last 50 log
   lines:`, runs `journalctl -u mealie-manager -n 50` in the container and exits 1. Success prints
   `Mealie Manager is running at http://<container IP>:PORT (CT <ID>)` and exits 0.
8. The uv version is read from the `Dockerfile`'s `COPY --from=ghcr.io/astral-sh/uv:X.Y.Z` line at run time
   (no version number in the script). The unit's `ExecStart` is the `Dockerfile` `CMD` with `/app/` ->
   `/opt/mealie-manager/` and the port replaced.
9. The key is never printed or passed as an argument. Every file holding it is created under `umask 077`,
   pushed, then removed from the host (and from the container's `/tmp`). A dry run prints `<generated>`.
10. `--update` archives and pushes the source first, then clears `/opt/mealie-manager` except `python/`,
    extracts, syncs, chowns, restarts. It writes neither the env file, the data folder nor the unit, and the
    health check's port comes from the installed unit. Its dry-run output contains none of
    `/etc/mealie-manager`, `/var/lib/mealie-manager`, `MEALIE_MANAGER_SECRET_KEY`.
11. Dirty tree: `Deploying commit <short sha>; uncommitted changes are not included.` (stdout or stderr); a
    clean tree prints no such notice. A dry run creates no file at all (temp files included).
12. Script is `#!/usr/bin/env bash`, `set -euo pipefail`, bash 3.2 safe, committed git mode `100755`.
13. The build record says no real Proxmox run was made, and that the real-run paths (messages, waits, clean-up,
    `pct`/`pveam`/`pvesh` calls) were reviewed by reading only.
14. `factory/validate all` passes.

## Design

Only the CLI surface applies (no UI, route, data or Mealie/LLM contract change).

**CLI.** Exactly the PRD usage:

```
deploy/proxmox/create-lxc.sh [--ctid ID] [--hostname NAME] [--storage STORAGE]
    [--template-storage STORAGE] [--bridge BRIDGE] [--ip dhcp|CIDR] [--gateway IP]
    [--cores N] [--memory MB] [--disk GB] [--port PORT] [--tz TZ] [--dry-run] [--help]
deploy/proxmox/create-lxc.sh --update ID [--dry-run]
```

Parsing follows `deploy/docker/deploy.sh` (`usage`, `usage_error` exit 2, `run`, a `case` loop, value check
`[ $# -lt 2 ] || [ -z "$2" ] || [[ "$2" == --* ]]`). Extra usage checks, all before any machine check:
numeric options (`--ctid --cores --memory --disk --port --update`) must be whole numbers; `--ip` must be
`dhcp` or contain `/`; `--update` with any option other than `--dry-run` is a usage error; `--gateway` with
`--ip dhcp` is ignored.

**Repo root** `repo_root` from `${BASH_SOURCE[0]}` with `pwd -P`; `Dockerfile` is `$repo_root/Dockerfile`.

**`run`**: prints `+ <words joined by single spaces>` in a dry run, else executes. Carries every `pct`,
`pveam` and `git archive` call and the host-side `pct push`. Real-run lookups whose output is needed
(`pvesh get /cluster/nextid`, `pveam available`, `pveam list`, `pct status`, reading the unit's port,
`hostname -I`) are plain calls inside `[ "$dry_run" -eq 0 ]` branches. `pvesh` output may be quoted: strip `"`
and check it is numeric. Read-only local lookups (`git status --porcelain`, `git rev-parse --short HEAD`,
`timedatectl`, the `Dockerfile`) run in a dry run too, as `git -C "$repo_root" ...`, always with `|| true` so
a non-checkout folder never fails the script (the uv-version test copies the script into a folder with a
Dockerfile and no real git).

**Dry-run temp names.** Real run: `workdir="$(mktemp -d)"` under `umask 077`, `trap 'rm -rf "$workdir"' EXIT`.
Dry run: `workdir` is only a name (`${TMPDIR:-/tmp}/mealie-manager-deploy`), nothing created. Archive is
`$workdir/mealie-manager-src.tar.gz`; container-side files are `/tmp/mealie-manager-src.tar.gz`,
`/tmp/mealie-manager.env`, `/tmp/mealie-manager.service`.

**Template text (single source each, rendered by a function):**
- `env_text KEY`: `printf` (builtin) of `MEALIE_MANAGER_SECRET_KEY=%s`, `MEALIE_MANAGER_DATA_DIR=/var/lib/mealie-manager`,
  `TZ=%s`. Real: key is `od -An -N32 -tx1 /dev/urandom | tr -d ' \n'` inside a `( umask 077; ... >"$file" )`
  subshell. Dry run: `env_text '<generated>'` printed.
- `unit_text PORT EXEC_START`: `[Unit]` (Description, `After=`/`Wants=network-online.target`), `[Service]`
  with `User=mealie-manager`, `EnvironmentFile=/etc/mealie-manager/env`, `WorkingDirectory=/opt/mealie-manager`,
  `ExecStart=<exec_start>`, `Restart=on-failure`, `NoNewPrivileges=true`, `ProtectSystem=strict`,
  `ReadWritePaths=/var/lib/mealie-manager`, `PrivateTmp=true`, and `[Install] WantedBy=multi-user.target`.
- Dry run prints each text verbatim, one line each, unindented, no `+ `, with a plain heading line before it
  (create only; headings must not appear in an update run).
- `exec_start` is built from the `Dockerfile`: bash regex (`re='^CMD \[(.*)\]$'` in a variable, a `read` loop,
  no `head`) gives the JSON array body; strip `"`, turn `, ` into a space; replace a leading `/app/` with
  `/opt/mealie-manager/` (`${cmd/#\/app\//...}`); replace the word after `--port` with the port
  (`"${exec_start%--port *}--port $port"`). Same loop style reads the uv version
  (`ghcr\.io/astral-sh/uv:([0-9]+\.[0-9]+\.[0-9]+)`). Either missing -> message and exit 1. Update does not
  read the `Dockerfile` (it needs neither).

**Printed command lines (what the tests match; words joined by single spaces).** `C` = ctid. Create, in order:

1. (real only) host checks, ctid check. Notice for a dirty tree.
2. `+ pveam update`; real: newest template by
   `pveam available --section system | grep -o 'debian-12-standard_[^ ]*_amd64\.tar\.zst' | sort -V | tail -n 1`
   (empty -> error exit 1); if `pveam list TSTORAGE` lacks it, `+ pveam download TSTORAGE NAME`. Dry run uses
   `debian-12-standard_12.0-1_amd64.tar.zst` and prints the download line. Template ref
   `TSTORAGE:vztmpl/NAME`.
3. `+ pct create C TSTORAGE:vztmpl/NAME --hostname H --cores N --memory M --swap 512 --rootfs STORAGE:DISK --net0 name=eth0,bridge=B,ip=IP[,gw=GW] --unprivileged 1 --features nesting=1 --onboot 1 --timezone TZ`
   (the `--net0` value must be followed by more options), then the exact line `+ pct start C`.
4. Network wait: `+ pct exec C -- getent hosts deb.debian.org`, polled every 2 s, 60 s cap (the `SECONDS` plus
   counted-sleep guard from `deploy.sh`); failure message `Container <C> has no network access after 60 seconds.` exit 1.
5. `+ pct exec C -- apt-get update`; `+ pct exec C -- env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ca-certificates curl tzdata`;
   `+ pct exec C -- useradd --system --user-group --no-create-home --shell /usr/sbin/nologin mealie-manager`;
   `+ pct exec C -- env UV_UNMANAGED_INSTALL=/usr/local/bin sh -c 'curl -LsSf -o /tmp/uv-install.sh https://astral.sh/uv/X.Y.Z/install.sh && sh /tmp/uv-install.sh && rm -f /tmp/uv-install.sh'`.
6. `install_source` (shared with Update): `+ git -C <root> archive --format=tar.gz -o <workdir>/mealie-manager-src.tar.gz HEAD`;
   `+ pct push C <workdir>/mealie-manager-src.tar.gz /tmp/mealie-manager-src.tar.gz`;
   `+ pct exec C -- mkdir -p /opt/mealie-manager`;
   `+ pct exec C -- find /opt/mealie-manager -mindepth 1 -maxdepth 1 ! -name python -exec rm -rf {} +`;
   `+ pct exec C -- tar -xzf /tmp/mealie-manager-src.tar.gz -C /opt/mealie-manager`;
   `+ pct exec C -- rm -f /tmp/mealie-manager-src.tar.gz`;
   `+ pct exec C -- env UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python UV_COMPILE_BYTECODE=1 /usr/local/bin/uv sync --locked --no-dev --directory /opt/mealie-manager`;
   `+ pct exec C -- chown -R root:root /opt/mealie-manager`. Host archive removed by the trap.
7. Env file: render to `$workdir`, `+ pct push C <workdir>/mealie-manager.env /tmp/mealie-manager.env --perms 600`,
   `+ pct exec C -- install -D -m 640 -o root -g mealie-manager /tmp/mealie-manager.env /etc/mealie-manager/env`,
   `+ pct exec C -- rm -f /tmp/mealie-manager.env`, host copy `rm -f` right after the push (real only);
   `+ pct exec C -- install -d -m 750 -o mealie-manager -g mealie-manager /var/lib/mealie-manager`.
8. Unit: render, `+ pct push C <workdir>/mealie-manager.service /etc/systemd/system/mealie-manager.service --perms 644`,
   `+ pct exec C -- systemctl daemon-reload`, `+ pct exec C -- systemctl enable --now mealie-manager`.
9. Health: `+ pct exec C -- curl -fsS --max-time 2 http://127.0.0.1:PORT/healthz` polled every 2 s, 60 s cap.
   Container IP: first word of `pct exec C -- hostname -I` (fallback `localhost`-style: the hostname option).
   A dry run prints the one health line and exits 0.

Update (`--update C`, dry run uses `C` as given, no existence check): host checks (real); `pct status C` fails
-> the "no Mealie Manager install" message; status not `running` -> `Container <C> is not running. Start it
with: pct start <C>` exit 1; `pct exec C -- test -d /opt/mealie-manager` fails -> the "no install" message;
read the port from `pct exec C -- cat /etc/systemd/system/mealie-manager.service` (regex `--port ([0-9]+)`,
none -> `Could not read the port from the installed service.` exit 1), all before any change. Then
`install_source` (so push precedes sync), `+ pct exec C -- systemctl restart mealie-manager`, then the health
check. Dry run shows the port as `<port from the installed unit>`. Nothing in an update run mentions the env
file, data folder or the secret key, and no heading lines are printed.

**Order of top-level code:** usage/option parsing -> usage-only validation (gateway, numbers, update combos)
-> (real) machine checks -> Dockerfile reads (create only) -> steps. `--help` exits before anything.

## Approach

One bash script modelled on `deploy/docker/deploy.sh`, with small functions (`usage`, `usage_error`, `run`,
`env_text`, `unit_text`, `read_dockerfile`, `install_source`, `wait_for_network`, `health_check`, `create`,
`update`). Template text lives in the script and is rendered by the same function for the dry-run print and
the real push, so what the dry run shows is what is installed. The `Dockerfile` stays the one source for the
uv version and the start command (ADR-026). The only repo changes: the new script (mode `100755`) and the
removal of the 11 skip markers in `tests/acceptance/test_f61_proxmox_lxc.py`. No new dependency
(`shellcheck-py` and `FakeHost` already exist). Build must write the script with the Write tool, then
`git add --chmod=+x deploy/proxmox/create-lxc.sh` and confirm `git ls-files -s` shows `100755`; no `chmod`.
Shell rules from the coding standard: bash 3.2, no `mapfile`/assoc arrays/`${v,,}`, no bare empty-array
expansion, no `printf %q`, key via `od` (no `head` under pipefail), never print or pass the key as an argument.

## Slices

1. Skeleton: shebang, `set -euo pipefail`, defaults, `usage`, `usage_error`, `run`, option loop with value
   check and numeric/`--ip`/`--update` combination checks, static-IP gateway check. Delete the skip markers
   for syntax, shellcheck, help, unknown option and no-gateway tests; run them.
2. Host facts and templates: repo root, `Dockerfile` readers (uv version, CMD -> `exec_start`), `tz` default,
   dirty-tree notice, `workdir` handling and trap, `env_text`, `unit_text`.
3. Create flow in dry run (steps 2 to 9 as printed lines, headings and verbatim templates). Enable the dry-run
   create, defaults, native-install, unit/env, uv-version and dirty/clean tests.
4. Real-run branches for create: host and ctid checks, `pvesh` ctid, `pveam` template pick, key generation under
   `umask 077`, push-then-remove of key file, network wait, health poll and failure output, container IP.
5. Update flow: existence/running/port checks, `install_source` reuse, restart, health. Enable the update test.
6. Finish: `git add --chmod=+x`, check `100755`, `bash -n`, `factory/validate all`; write the build record
   saying no real Proxmox run was made.

## Test Plan

All in `tests/acceptance/test_f61_proxmox_lxc.py` (already written; only markers removed), using `FakeHost`
(stub `git`/`timedatectl`; `pct`, `pveam`, `pvesh` fail with exit 97 and each dry run asserts they were never
called) and the `deploy_helpers` helpers.

| Criterion | Test |
|---|---|
| 1 | `test_f61_script_passes_bash_syntax_check`, `test_f61_script_passes_shellcheck` |
| 2 | `test_f61_help_prints_the_usage`, `test_f61_unknown_option_prints_the_usage_to_stderr` |
| 3 | `test_f61_dry_run_defaults_to_id_100_dhcp_and_the_host_time_zone`, `..._with_a_static_ip_creates_starts_and_pushes` |
| 4 | `test_f61_static_ip_without_a_gateway_is_a_usage_error` (exit 2, message, no `pct create`). Missing-value / `--update --dry-run` has no PRD example: Build may add a small extra test in `tests/integration/` (new file `test_proxmox_usage.py`) for `--update --dry-run`, `--cores`, and `--update 5 --port 9`, each exit 2 |
| 5, 7, 9 (messages, waits, clean-up) | No test is allowed to reach them (ADR-026); reviewed by reading, stated in the build record |
| 6 | `..._dry_run_installs_natively_and_starts_the_service` (also no `docker` in any command), create test above |
| 8 | `test_f61_dry_run_shows_the_unit_and_env_file_without_a_key` (ExecStart vs CMD, no 64-hex), `test_f61_uv_version_is_read_from_the_dockerfile` |
| 9 (dry run) | same unit/env test and update test (no key text) |
| 10 | `test_f61_dry_run_update_replaces_the_code_and_keeps_key_and_data` |
| 11 | `test_f61_dirty_tree_is_reported`, `test_f61_clean_tree_prints_no_notice`; `_run` asserts the work folder stays empty |
| 12 | shellcheck and syntax tests; mode via `git ls-files -s` by Build |
| 14 | `factory/validate all` |

## Risks

- No real Proxmox run: `pct` option spelling, `pveam` output format, `pvesh get /cluster/nextid` quoting,
  `pct push --perms`, and the unit's hardening inside an unprivileged LXC are unverified. Mitigated by using
  only the PRD's commands plus plain `install`/`tar`/`find`.
- The uv installer's `UV_UNMANAGED_INSTALL` variable and the `astral.sh/uv/X.Y.Z/install.sh` URL are taken from
  uv's documented installer, not exercised here.
- `sort -V` is not POSIX; it is only on the real-run template pick (Proxmox is GNU; macOS sort also has it).
- Exact output text the tests match is tight (trailing space after the template and `--net0`, exact
  `+ pct start C`, single-space joins). Build must not use `printf %q` or extra spaces in `run` words.
- `shellcheck` strictness: avoid unquoted expansions and `local x=$(...)`; `[[ =~ ]]` patterns in variables.
- `core.fileMode=false`: a wrong on-disk mode is invisible, so the `git ls-files -s` check is mandatory.
- A key file left in the container `/tmp` only if a step between push and `install` fails; the host copy is
  always removed by the trap.

## Decisions

- Option values starting with `--` or empty are "missing value" (same as the Docker script). Reason: PRD AC says `--update --dry-run` must not run for real.
- Numeric options, `--ip` shape, and `--update` combined with create options are usage errors (exit 2). Reason: they fail cheaply before any machine check instead of deep inside `pct`.
- `--gateway` with `--ip dhcp` is ignored. Reason: PRD only requires it for a static IP; `gw=` is added only then.
- Create archives and pushes at PRD step 6 (after the container exists), not earlier. Reason: the task says to follow the PRD's step order.
- A stopped container on `--update` exits 1 with a start hint, changing nothing. Reason: `pct exec` fails on a stopped container, which would otherwise show the misleading "no install" message.
- Update dry run prints the port as a placeholder, because nothing is read from the container in a dry run.
- Files are pushed with `pct push --perms` and installed with `install -D -m ... -o ... -g ...` inside the container. Reason: `pct push --group` takes numeric ids, and `install` sets the `mealie-manager` group by name.
- uv installer is downloaded to a file then run, with `UV_UNMANAGED_INSTALL=/usr/local/bin`. Reason: a failed download in `curl | sh` would be silent under dash.
- The unit has `[Unit]` ordering after `network-online.target` and an `[Install]` section beyond the PRD's lines. Reason: `enable --now` needs `WantedBy`.
- A failed health check runs `journalctl -u mealie-manager -n 50` in the container and prints its output. Reason: the PRD says to print it.
- Extra tests for usage errors with no PRD example go in a new integration file, not the acceptance file. Reason: acceptance has one test per PRD example.
