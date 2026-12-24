#!/usr/bin/env bash
# Create or upgrade a Mealie Manager container on this Docker host (ADR-026).
# Must run on bash 3.2 with BSD or GNU tools.
set -euo pipefail

image="ghcr.io/robearlam/mealie-manager:latest"
build=0
name="mealie-manager"
port="6325"
volume="mealie-manager-data"
env_file="./mealie-manager.env"
tz=""
dry_run=0
image_given=0

usage() {
  cat <<'EOF'
Usage: deploy/docker/deploy.sh [--image IMAGE] [--build] [--name NAME] [--port PORT]
                               [--volume VOLUME] [--env-file FILE] [--tz TZ] [--dry-run] [--help]

Create or upgrade a Mealie Manager container on this Docker host.

  --image IMAGE     image to pull and run (default ghcr.io/robearlam/mealie-manager:latest)
  --build           build this checkout and tag it mealie-manager:local instead of pulling
  --name NAME       container name (default mealie-manager)
  --port PORT       host port mapped to the container's 6325 (default 6325)
  --volume VOLUME   named volume or absolute host path for /data (default mealie-manager-data)
  --env-file FILE   secret key and TZ file (default ./mealie-manager.env)
  --tz TZ           time zone for a new env file (default /etc/timezone, else UTC)
  --dry-run         print the commands, run none
  --help            show this help
EOF
}

usage_error() {
  printf '%s\n' "$1" >&2
  usage >&2
  exit 2
}

# Every command that changes the machine goes through here, so a dry run misses none.
run() {
  if [ "$dry_run" -eq 1 ]; then
    printf '+ %s\n' "$*"
  else
    "$@"
  fi
}

default_tz() {
  local line=""
  if [ -r /etc/timezone ]; then
    # read fails on a last line with no newline, but still fills the variable.
    IFS= read -r line </etc/timezone || true
  fi
  line="${line%$'\r'}"
  line="${line#"${line%%[![:space:]]*}"}"
  line="${line%"${line##*[![:space:]]}"}"
  printf '%s' "${line:-UTC}"
}

report_running() {
  local host_name
  host_name="$(hostname 2>/dev/null)" || host_name=""
  printf 'Mealie Manager is running at http://%s:%s\n' "${host_name:-localhost}" "$port"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --help)
      usage
      exit 0
      ;;
    --build)
      build=1
      shift
      ;;
    --dry-run)
      dry_run=1
      shift
      ;;
    --image | --name | --port | --volume | --env-file | --tz)
      # A following option is not a value: --name --dry-run must not do a real run.
      if [ $# -lt 2 ] || [ -z "$2" ] || [[ "$2" == --* ]]; then
        usage_error "Missing value for $1."
      fi
      case "$1" in
        --image)
          image="$2"
          image_given=1
          ;;
        --name) name="$2" ;;
        --port) port="$2" ;;
        --volume) volume="$2" ;;
        --env-file) env_file="$2" ;;
        --tz) tz="$2" ;;
      esac
      shift 2
      ;;
    *)
      usage_error "Unknown option: $1"
      ;;
  esac
done

# Bad values are refused here, before any machine check, so nothing has changed yet.
case "$port" in
  '' | *[!0-9]*) usage_error "Invalid value for --port: $port (use a whole number from 1 to 65535)." ;;
esac
if [ "${#port}" -gt 5 ]; then
  usage_error "Invalid value for --port: $port (use a whole number from 1 to 65535)."
fi
# Read as decimal: 0080 is port 80, and the -p flag and the health URL then agree.
port=$((10#$port))
if [ "$port" -lt 1 ] || [ "$port" -gt 65535 ]; then
  usage_error "Invalid value for --port: $port (use a whole number from 1 to 65535)."
fi

case "$volume" in
  /*) ;;
  */*) usage_error "Invalid value for --volume: $volume (use a volume name or an absolute path)." ;;
esac

health_timeout="${MM_DEPLOY_HEALTH_TIMEOUT:-60}"
case "$health_timeout" in
  *[!0-9]*)
    printf 'MM_DEPLOY_HEALTH_TIMEOUT must be a whole number of seconds.\n' >&2
    exit 2
    ;;
esac
health_timeout=$((10#$health_timeout))

if [ "$build" -eq 1 ]; then
  if [ "$image_given" -eq 1 ]; then
    printf 'Note: --image is ignored with --build; the image is built and tagged mealie-manager:local.\n' >&2
  fi
  image="mealie-manager:local"
fi

if ! command -v docker >/dev/null 2>&1; then
  printf 'Docker is not installed or not on the PATH.\n' >&2
  exit 1
fi

if [ "$dry_run" -eq 0 ] && [ "$health_timeout" -gt 0 ] && ! command -v curl >/dev/null 2>&1; then
  printf 'curl is needed for the health check and is not on the PATH.\n' >&2
  exit 1
fi

# A path that is there but cannot be read as a file stops the run before the old container goes.
if [ -e "$env_file" ] || [ -L "$env_file" ]; then
  if [ ! -f "$env_file" ] || [ ! -r "$env_file" ]; then
    printf 'Cannot read the env file %s: it is not a readable regular file.\n' "$env_file" >&2
    exit 1
  fi
fi

# An existing env file is never changed: it holds the key that reads the stored secrets.
if [ ! -e "$env_file" ]; then
  if [ -z "$tz" ]; then
    tz="$(default_tz)"
  fi
  if [ "$dry_run" -eq 1 ]; then
    printf 'Would create %s (mode 0600) with a new secret key and TZ=%s.\n' "$env_file" "$tz"
  else
    # The key stays in this subshell and is written by a builtin, so no process sees it.
    (
      umask 077
      key="$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"
      printf 'MEALIE_MANAGER_SECRET_KEY=%s\nTZ=%s\n' "$key" "$tz" >"$env_file"
    )
    printf 'Created %s with a new secret key.\n' "$env_file"
  fi
fi

# A host path is prepared before the old container goes, so a sudo failure leaves it running.
if [[ "$volume" == /* ]]; then
  sudo_cmd=""
  if [ "$(id -u)" -ne 0 ]; then
    sudo_cmd="sudo"
  fi
  if [ ! -d "$volume" ]; then
    run ${sudo_cmd:+"$sudo_cmd"} mkdir -p "$volume"
  fi
  # The app runs as user 10001 in the container.
  run ${sudo_cmd:+"$sudo_cmd"} chown 10001:10001 "$volume"
fi

if [ "$build" -eq 1 ]; then
  repo_root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
  # Not wrapped in run, so a dry run shows the real version. Any failure gives 0.0.0 (ADR-027).
  version="$(cd "$repo_root" && python3 deploy/release/version.py describe 2>/dev/null)" || version=""
  version="${version:-0.0.0}"
  run docker build --build-arg "APP_VERSION=$version" -t "$image" "$repo_root"
else
  run docker pull "$image"
fi

# A dry run asks Docker nothing, so it shows the upgrade steps every time.
if [ "$dry_run" -eq 1 ] || docker container inspect "$name" >/dev/null 2>&1; then
  run docker stop "$name"
  run docker rm "$name"
fi

run docker run -d --name "$name" --restart unless-stopped -p "$port:6325" \
  -v "$volume:/data" --env-file "$env_file" "$image"

health_url="http://127.0.0.1:$port/healthz"
health_check=(curl -fsS --max-time 2 --noproxy 127.0.0.1 "$health_url")

if [ "$dry_run" -eq 1 ]; then
  if [ "$health_timeout" -gt 0 ]; then
    run "${health_check[@]}"
  fi
  exit 0
fi

if [ "$health_timeout" -eq 0 ]; then
  report_running
  exit 0
fi

# Give up on the counted sleeps or the elapsed time, whichever gets there first.
waited=0
SECONDS=0
while true; do
  if "${health_check[@]}" >/dev/null 2>&1; then
    report_running
    exit 0
  fi
  if [ "$waited" -ge "$health_timeout" ] || [ "$SECONDS" -ge "$health_timeout" ]; then
    break
  fi
  sleep 2
  waited=$((waited + 2))
done

printf 'Mealie Manager did not answer at %s within %s seconds. Last 50 log lines:\n' \
  "$health_url" "$health_timeout" >&2
docker logs --tail 50 "$name" || true
exit 1
