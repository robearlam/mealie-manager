#!/usr/bin/env bash
# Create or update a Mealie Manager LXC on this Proxmox VE host (ADR-026).
# Must run on bash 3.2 with BSD or GNU tools. The Dockerfile is the one source for the uv version
# and the start command.
set -euo pipefail

ctid=""
hostname_opt="mealie-manager"
storage="local-lvm"
template_storage="local"
bridge="vmbr0"
ip="dhcp"
gateway=""
cores="2"
memory="1024"
disk="4"
port="8000"
tz=""
dry_run=0
update_id=""
create_options=0
version=""

usage() {
  cat <<'EOF'
Usage: deploy/proxmox/create-lxc.sh [--ctid ID] [--hostname NAME] [--storage STORAGE]
                                    [--template-storage STORAGE] [--bridge BRIDGE]
                                    [--ip dhcp|CIDR] [--gateway IP] [--cores N] [--memory MB]
                                    [--disk GB] [--port PORT] [--tz TZ] [--dry-run] [--help]
       deploy/proxmox/create-lxc.sh --update ID [--dry-run]

Create an unprivileged Debian 12 LXC with Mealie Manager installed, or update an existing one.
Run as root on a Proxmox VE host, from a checkout of this repository.

  --ctid ID                  container ID (default: the next free ID)
  --hostname NAME            container hostname (default mealie-manager)
  --storage STORAGE          storage for the root disk (default local-lvm)
  --template-storage STORAGE storage for the Debian template (default local)
  --bridge BRIDGE            network bridge (default vmbr0)
  --ip dhcp|CIDR             dhcp, or a static address such as 192.168.1.50/24 (default dhcp)
  --gateway IP               gateway, required with a static --ip
  --cores N                  CPU cores (default 2)
  --memory MB                memory in MB (default 1024)
  --disk GB                  root disk size in GB (default 4)
  --port PORT                port the app listens on (default 8000)
  --tz TZ                    time zone (default: this host's, else UTC)
  --update ID                replace the code in container ID and restart; the key and data stay
  --dry-run                  print the commands, run none
  --help                     show this help
EOF
}

usage_error() {
  printf '%s\n' "$1" >&2
  usage >&2
  exit 2
}

fail() {
  printf '%s\n' "$1" >&2
  exit 1
}

# Every command that changes the machine goes through here, so a dry run misses none.
run() {
  if [ "$dry_run" -eq 1 ]; then
    printf '+ %s\n' "$*"
  else
    "$@"
  fi
}

require_number() {
  case "$2" in
    '' | *[!0-9]*) usage_error "$1 must be a whole number." ;;
  esac
}

while [ $# -gt 0 ]; do
  case "$1" in
    --help)
      usage
      exit 0
      ;;
    --dry-run)
      dry_run=1
      shift
      ;;
    --ctid | --hostname | --storage | --template-storage | --bridge | --ip | --gateway | --cores | \
      --memory | --disk | --port | --tz | --update)
      # A following option is not a value: --update --dry-run must not do a real run.
      if [ $# -lt 2 ] || [ -z "$2" ] || [[ "$2" == --* ]]; then
        usage_error "Missing value for $1."
      fi
      case "$1" in
        --ctid) ctid="$2" ;;
        --hostname) hostname_opt="$2" ;;
        --storage) storage="$2" ;;
        --template-storage) template_storage="$2" ;;
        --bridge) bridge="$2" ;;
        --ip) ip="$2" ;;
        --gateway) gateway="$2" ;;
        --cores) cores="$2" ;;
        --memory) memory="$2" ;;
        --disk) disk="$2" ;;
        --port) port="$2" ;;
        --tz) tz="$2" ;;
        --update) update_id="$2" ;;
      esac
      if [ "$1" != "--update" ]; then
        create_options=$((create_options + 1))
      fi
      shift 2
      ;;
    *)
      usage_error "Unknown option: $1"
      ;;
  esac
done

# Usage checks come first: they fail before anything on the machine is looked at.
if [ -n "$update_id" ]; then
  if [ "$create_options" -gt 0 ]; then
    usage_error "--update cannot be combined with options that create a container."
  fi
  require_number "--update" "$update_id"
  update_id=$((10#$update_id))
else
  for pair in "--ctid:$ctid" "--cores:$cores" "--memory:$memory" "--disk:$disk" "--port:$port"; do
    if [ -n "${pair#*:}" ]; then
      require_number "${pair%%:*}" "${pair#*:}"
    fi
  done
  if [ "$ip" != "dhcp" ] && [[ "$ip" != */* ]]; then
    usage_error "--ip must be dhcp or an address with a prefix, such as 192.168.1.50/24."
  fi
  if [ "$ip" != "dhcp" ] && [ -z "$gateway" ]; then
    usage_error "--gateway is required with a static --ip."
  fi
fi

repo_root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
dockerfile="$repo_root/Dockerfile"

# Host checks, each before anything is changed.
if [ "$dry_run" -eq 0 ]; then
  if [ "$(id -u)" -ne 0 ] || ! command -v pct >/dev/null 2>&1 || ! command -v pveam >/dev/null 2>&1; then
    fail "Run this on a Proxmox VE host as root."
  fi
  if [ -z "$update_id" ]; then
    if [ -z "$ctid" ]; then
      if ! command -v pvesh >/dev/null 2>&1; then
        fail "Run this on a Proxmox VE host as root."
      fi
      ctid="$(pvesh get /cluster/nextid)" || ctid=""
      ctid="${ctid//\"/}"
      case "$ctid" in
        '' | *[!0-9]*) fail "Could not get a free container ID from Proxmox." ;;
      esac
    fi
    if pct status "$ctid" >/dev/null 2>&1; then
      fail "Container $ctid already exists."
    fi
  fi
else
  if [ -z "$update_id" ] && [ -z "$ctid" ]; then
    ctid="100"
  fi
fi

if [ -n "$update_id" ]; then
  ctid="$update_id"
fi

if [ -z "$tz" ]; then
  tz="$(timedatectl show -p Timezone --value 2>/dev/null)" || tz=""
  tz="${tz:-UTC}"
fi

# Where files are built on this host. A dry run only needs the names.
if [ "$dry_run" -eq 1 ]; then
  workdir="${TMPDIR:-/tmp}/mealie-manager-deploy"
else
  workdir="$(umask 077 && mktemp -d)"
  # shellcheck disable=SC2064  # the folder name is fixed here on purpose
  trap "rm -rf '$workdir'" EXIT
fi
archive="$workdir/mealie-manager-src.tar.gz"

uv_version=""
exec_start=""

# The uv version and the start command come from the Dockerfile.
read_dockerfile() {
  local line="" cmd_body=""
  local re_cmd='^CMD \[(.*)\]$'
  local re_uv='ghcr\.io/astral-sh/uv:([0-9]+\.[0-9]+\.[0-9]+)'
  [ -r "$dockerfile" ] || fail "Cannot read $dockerfile."
  while IFS= read -r line || [ -n "$line" ]; do
    if [ -z "$uv_version" ] && [[ "$line" =~ $re_uv ]]; then
      uv_version="${BASH_REMATCH[1]}"
    fi
    if [[ "$line" =~ $re_cmd ]]; then
      cmd_body="${BASH_REMATCH[1]}"
    fi
  done <"$dockerfile"
  [ -n "$uv_version" ] || fail "No uv version found in $dockerfile."
  [ -n "$cmd_body" ] || fail "No CMD found in $dockerfile."
  local app_prefix="/app/"
  local new_prefix="/opt/mealie-manager/"
  exec_start="${cmd_body//\"/}"
  exec_start="${exec_start//, / }"
  exec_start="${exec_start/#$app_prefix/$new_prefix}"
  case "$exec_start" in
    *"--port "*) exec_start="${exec_start%--port *}--port $port" ;;
    *) fail "No --port found in the Dockerfile CMD." ;;
  esac
}

env_text() {
  printf 'MEALIE_MANAGER_SECRET_KEY=%s\n' "$1"
  printf 'MEALIE_MANAGER_DATA_DIR=/var/lib/mealie-manager\n'
  printf 'TZ=%s\n' "$tz"
}

unit_text() {
  printf '[Unit]\n'
  printf 'Description=Mealie Manager\n'
  printf 'After=network-online.target\n'
  printf 'Wants=network-online.target\n'
  printf '\n[Service]\n'
  printf 'User=mealie-manager\n'
  printf 'EnvironmentFile=/etc/mealie-manager/env\n'
  printf 'WorkingDirectory=/opt/mealie-manager\n'
  printf 'ExecStart=%s\n' "$exec_start"
  printf 'Restart=on-failure\n'
  printf 'NoNewPrivileges=true\n'
  printf 'ProtectSystem=strict\n'
  printf 'ReadWritePaths=/var/lib/mealie-manager\n'
  printf 'PrivateTmp=true\n'
  printf '\n[Install]\n'
  printf 'WantedBy=multi-user.target\n'
}

report_tree() {
  local sha="" changes=""
  version="$(cd "$repo_root" && python3 deploy/release/version.py describe 2>/dev/null)" ||
    version=""
  version="${version:-0.0.0}"
  changes="$(git -C "$repo_root" status --porcelain 2>/dev/null || true)"
  sha="$(git -C "$repo_root" rev-parse --short HEAD 2>/dev/null || true)"
  printf 'Deploying Mealie Manager %s (commit %s).\n' "$version" "${sha:-unknown}"
  if [ -n "$changes" ]; then
    printf 'Deploying commit %s; uncommitted changes are not included.\n' "${sha:-unknown}"
  fi
}

# Poll a command in the container every 2 seconds, for at most 60 seconds.
# Give up on the counted sleeps or the elapsed time, whichever gets there first.
poll() {
  local waited=0
  SECONDS=0
  while true; do
    if "$@" >/dev/null 2>&1; then
      return 0
    fi
    if [ "$waited" -ge 60 ] || [ "$SECONDS" -ge 60 ]; then
      return 1
    fi
    sleep 2
    waited=$((waited + 2))
  done
}

wait_for_network() {
  if [ "$dry_run" -eq 1 ]; then
    run pct exec "$ctid" -- getent hosts deb.debian.org
    return 0
  fi
  poll pct exec "$ctid" -- getent hosts deb.debian.org ||
    fail "Container $ctid has no network access after 60 seconds."
}

health_check() {
  local health_port="$1" health_url="" address=""
  health_url="http://127.0.0.1:$health_port/healthz"
  if [ "$dry_run" -eq 1 ]; then
    run pct exec "$ctid" -- curl -fsS --max-time 2 "$health_url"
    return 0
  fi
  if ! poll pct exec "$ctid" -- curl -fsS --max-time 2 "$health_url"; then
    printf 'Mealie Manager did not answer at %s within 60 seconds. Last 50 log lines:\n' \
      "$health_url" >&2
    pct exec "$ctid" -- journalctl -u mealie-manager -n 50 --no-pager || true
    exit 1
  fi
  address="$(pct exec "$ctid" -- hostname -I 2>/dev/null)" || address=""
  read -r address _ <<<"$address" || true
  printf 'Mealie Manager is running at http://%s:%s (CT %s)\n' \
    "${address:-$hostname_opt}" "$health_port" "$ctid"
}

# Archive the committed source, push it, and replace the code (the interpreter folder stays).
install_source() {
  run git -C "$repo_root" archive --format=tar.gz -o "$archive" HEAD
  run pct push "$ctid" "$archive" /tmp/mealie-manager-src.tar.gz
  run pct exec "$ctid" -- mkdir -p /opt/mealie-manager
  run pct exec "$ctid" -- find /opt/mealie-manager -mindepth 1 -maxdepth 1 ! -name python \
    -exec rm -rf {} +
  run pct exec "$ctid" -- tar -xzf /tmp/mealie-manager-src.tar.gz -C /opt/mealie-manager
  run pct exec "$ctid" -- rm -f /tmp/mealie-manager-src.tar.gz
  run pct exec "$ctid" -- env UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python \
    SETUPTOOLS_SCM_PRETEND_VERSION="$version" UV_COMPILE_BYTECODE=1 /usr/local/bin/uv sync --locked --no-dev --directory /opt/mealie-manager
  run pct exec "$ctid" -- chown -R root:root /opt/mealie-manager
}

pick_template() {
  local name="" listed=""
  if [ "$dry_run" -eq 1 ]; then
    name="debian-12-standard_12.0-1_amd64.tar.zst"
    run pveam update
    run pveam download "$template_storage" "$name"
  else
    run pveam update
    name="$(pveam available --section system |
      grep -o 'debian-12-standard_[^ ]*_amd64\.tar\.zst' | sort -V | tail -n 1)" || name=""
    [ -n "$name" ] || fail "No Debian 12 template is available from Proxmox."
    listed="$(pveam list "$template_storage" || true)"
    if [[ "$listed" != *"$name"* ]]; then
      run pveam download "$template_storage" "$name"
    fi
  fi
  template="$template_storage:vztmpl/$name"
}

install_env_file() {
  local file="$workdir/mealie-manager.env" key=""
  printf 'Env file /etc/mealie-manager/env:\n'
  if [ "$dry_run" -eq 1 ]; then
    env_text '<generated>'
  else
    # The key stays in this subshell and is written by a builtin, so no process sees it.
    (
      umask 077
      key="$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"
      env_text "$key" >"$file"
    )
  fi
  run pct push "$ctid" "$file" /tmp/mealie-manager.env --perms 600
  if [ "$dry_run" -eq 0 ]; then
    rm -f "$file"
  fi
  run pct exec "$ctid" -- install -D -m 640 -o root -g mealie-manager \
    /tmp/mealie-manager.env /etc/mealie-manager/env
  run pct exec "$ctid" -- rm -f /tmp/mealie-manager.env
  run pct exec "$ctid" -- install -d -m 750 -o mealie-manager -g mealie-manager \
    /var/lib/mealie-manager
}

install_unit() {
  local file="$workdir/mealie-manager.service"
  printf 'Service file /etc/systemd/system/mealie-manager.service:\n'
  if [ "$dry_run" -eq 1 ]; then
    unit_text
  else
    unit_text >"$file"
  fi
  run pct push "$ctid" "$file" /etc/systemd/system/mealie-manager.service --perms 644
  run pct exec "$ctid" -- systemctl daemon-reload
  run pct exec "$ctid" -- systemctl enable --now mealie-manager
}

create() {
  local template="" net0=""
  read_dockerfile
  report_tree
  pick_template
  net0="name=eth0,bridge=$bridge,ip=$ip"
  if [ "$ip" != "dhcp" ]; then
    net0="$net0,gw=$gateway"
  fi
  run pct create "$ctid" "$template" --hostname "$hostname_opt" --cores "$cores" \
    --memory "$memory" --swap 512 --rootfs "$storage:$disk" --net0 "$net0" \
    --unprivileged 1 --features nesting=1 --onboot 1 --timezone "$tz"
  run pct start "$ctid"
  wait_for_network
  run pct exec "$ctid" -- apt-get update
  run pct exec "$ctid" -- env DEBIAN_FRONTEND=noninteractive apt-get install -y \
    --no-install-recommends ca-certificates curl tzdata
  run pct exec "$ctid" -- useradd --system --user-group --no-create-home \
    --shell /usr/sbin/nologin mealie-manager
  run pct exec "$ctid" -- env UV_UNMANAGED_INSTALL=/usr/local/bin sh -c \
    "curl -LsSf -o /tmp/uv-install.sh https://astral.sh/uv/$uv_version/install.sh && sh /tmp/uv-install.sh && rm -f /tmp/uv-install.sh"
  install_source
  install_env_file
  install_unit
  health_check "$port"
}

# The container must exist, run, and hold an install, before anything is changed.
check_update_target() {
  local missing="Container $ctid has no Mealie Manager install to update."
  local status="" unit="" re_port='--port ([0-9]+)'
  status="$(pct status "$ctid" 2>/dev/null)" || fail "$missing"
  if [ "$status" != "status: running" ]; then
    fail "Container $ctid is not running. Start it with: pct start $ctid"
  fi
  pct exec "$ctid" -- test -d /opt/mealie-manager >/dev/null 2>&1 || fail "$missing"
  unit="$(pct exec "$ctid" -- cat /etc/systemd/system/mealie-manager.service 2>/dev/null)" ||
    unit=""
  if [[ "$unit" =~ $re_port ]]; then
    port="${BASH_REMATCH[1]}"
  else
    fail "Could not read the port from the installed service."
  fi
}

update() {
  report_tree
  if [ "$dry_run" -eq 1 ]; then
    port="<port from the installed unit>"
  else
    check_update_target
  fi
  install_source
  run pct exec "$ctid" -- systemctl restart mealie-manager
  health_check "$port"
}

if [ -n "$update_id" ]; then
  update
else
  create
fi
