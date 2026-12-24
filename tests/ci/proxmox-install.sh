#!/usr/bin/env bash
# CI only (ADR-028): run install/mealie-manager-install.sh in a Debian 13 container with systemd,
# with the commit under test served as release v0.1.0. Needs Docker and the network.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
work="$(mktemp -d)"
image="mealie-manager-systemd:ci"
ct="mm-proxmox-install"
version="0.1.0"
env_file="/etc/mealie-manager/env"

fail() {
  printf '%s\n' "$1" >&2
  exit 1
}

run_in_ct() {
  docker exec "$ct" "$@"
}

cleanup() {
  local status=$?
  if [ "$status" -ne 0 ]; then
    run_in_ct journalctl -u mealie-manager -n 100 --no-pager || true
  fi
  docker rm -f "$ct" >/dev/null 2>&1 || true
  rm -rf "$work"
}
trap cleanup EXIT

wait_for_systemd() {
  local state="" deadline=$((SECONDS + 60))
  while true; do
    state="$(run_in_ct systemctl is-system-running 2>/dev/null || true)"
    case "$state" in
      running | degraded) return 0 ;;
    esac
    [ "$SECONDS" -lt "$deadline" ] || fail "systemd did not start in the container: $state"
    sleep 2
  done
}

wait_healthy() {
  local body="" deadline=$((SECONDS + 60))
  until body="$(run_in_ct curl -fsS --max-time 2 http://127.0.0.1:6325/healthz 2>/dev/null)"; do
    [ "$SECONDS" -lt "$deadline" ] || fail "/healthz did not answer within 60 seconds"
    sleep 2
  done
  [[ "$body" == *'"status":"ok"'* ]] || fail "/healthz is not ok: $body"
  [[ "$body" == *"\"version\":\"$version\""* ]] || fail "/healthz has the wrong version: $body"
}

prepare_sources() {
  git clone --depth 1 https://github.com/community-scripts/core "$work/core"
  cat "$repo_root/tests/ci/fake-release.func" >>"$work/core/lib/tools.func"
  mkdir "$work/releases"
  git -C "$repo_root" archive --format=tar.gz --prefix="mealie-manager-$version/" -o "$work/releases/v$version.tar.gz" HEAD
  printf 'v%s\n' "$version" >"$work/releases/latest"
}

start_container() {
  docker build -t "$image" - <<'EOF'
FROM debian:13
RUN apt-get update && apt-get install -y --no-install-recommends \
    systemd systemd-sysv dbus ca-certificates curl tzdata iproute2
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
EOF
  docker run -d --name "$ct" --privileged --cgroupns=host \
    -v /sys/fs/cgroup:/sys/fs/cgroup:rw --tmpfs /run --tmpfs /run/lock "$image"
  wait_for_systemd
  docker cp "$work/core" "$ct:/opt/cs-core"
  docker cp "$work/releases" "$ct:/opt/fake-release"
  docker cp "$repo_root/install/mealie-manager-install.sh" "$ct:/root/mealie-manager-install.sh"
}

# The environment is what the shared scripts set for an install script on a Proxmox host.
run_install() {
  # shellcheck disable=SC2016  # the command is expanded by bash inside the container
  docker exec \
    -e app=mealie-manager -e APPLICATION=Mealie-Manager \
    -e COMMUNITY_SCRIPTS_CORE_DIR=/opt/cs-core -e DIAGNOSTICS=no -e VERBOSE=yes -e CTTYPE=1 \
    -e PCT_OSTYPE=debian -e PCT_OSVERSION=13 -e tz=Europe/London -e TERM=dumb \
    "$ct" bash -c 'export FUNCTIONS_FILE_PATH="$(cat /opt/cs-core/lxc/install.func)"; bash /root/mealie-manager-install.sh' \
    2>&1 | tee "$work/install.log"
}

check_service() {
  local pid="" uid="" expected=""
  [ "$(run_in_ct systemctl is-active mealie-manager)" = "active" ] || fail "The service is not active"
  [ "$(run_in_ct systemctl is-enabled mealie-manager)" = "enabled" ] || fail "The service is not enabled"
  pid="$(run_in_ct systemctl show -p MainPID --value mealie-manager)"
  uid="$(run_in_ct awk '/^Uid:/ {print $2}' "/proc/$pid/status")"
  expected="$(run_in_ct id -u mealie-manager)"
  [ "$uid" = "$expected" ] || fail "The service runs as uid $uid, not as mealie-manager"
  [ "$uid" != "0" ] || fail "The service runs as root"
}

check_files() {
  local found="" env_tz=""
  found="$(run_in_ct stat -c '%U:%G %a' "$env_file")"
  [ "$found" = "root:mealie-manager 640" ] || fail "The env file is $found"
  env_tz="$(run_in_ct sed -n 's/^TZ=//p' "$env_file")"
  [ -n "$env_tz" ] && [ "$env_tz" = "$(run_in_ct cat /etc/timezone)" ] ||
    fail "The env file's TZ is not the container's time zone"
  [ "$(run_in_ct stat -c '%U:%G' /opt/mealie-manager)" = "root:root" ] ||
    fail "/opt/mealie-manager is not owned by root"
}

# grep's exit status must be 1 (searched, not found); 0 is a leak and 2 is a failed search.
expect_no_key() {
  local where="$1" status=0
  shift
  "$@" >/dev/null 2>&1 || status=$?
  [ "$status" -eq 1 ] || fail "The secret key is in $where, or the search failed ($status)"
}

# The key reaches grep only through a pattern file: never an argument, never printed.
check_key_is_private() {
  run_in_ct bash -c "umask 077; sed -n 's/^MEALIE_MANAGER_SECRET_KEY=//p' $env_file >/root/key.pattern"
  run_in_ct grep -qxE '[0-9a-f]{64}' /root/key.pattern || fail "The secret key is not 64 hex characters"
  (umask 077 && run_in_ct cat /root/key.pattern >"$work/key.pattern")
  run_in_ct bash -c 'journalctl --no-pager >/root/journal.txt'
  expect_no_key "the install output" grep -qF -f "$work/key.pattern" "$work/install.log"
  expect_no_key "/tmp or /var/log" run_in_ct grep -rqF -D skip -f /root/key.pattern /tmp /var/log
  expect_no_key "the journal" run_in_ct grep -qF -f /root/key.pattern /root/journal.txt
  run_in_ct rm -f /root/key.pattern /root/journal.txt
  rm -f "$work/key.pattern"
}

check_restart() {
  docker restart "$ct"
  wait_for_systemd
  wait_healthy
  run_in_ct test -f /var/lib/mealie-manager/mealie-manager.db || fail "The database is missing"
}

prepare_sources
start_container
run_install
wait_healthy
check_service
check_files
check_key_is_private
check_restart
echo "The install script works in a Debian 13 container with systemd."
