#!/usr/bin/env bash
# CI only (ADR-028): run install/mealie-manager-install.sh and then the update in
# ct/mealie-manager.sh in a Debian 13 container with systemd. The commit under test is served as
# releases 999.0.x, which no real release has, so a lookup that misses the shim fails.
# Needs Docker and the network.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
work="$(mktemp -d)"
image="mealie-manager-systemd:ci"
ct="mm-proxmox-install"
# The version that should be running; each successful update moves it on.
version="999.0.0"
env_file="/etc/mealie-manager/env"
unit_file="/etc/systemd/system/mealie-manager.service"
database="/var/lib/mealie-manager/mealie-manager.db"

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
  build_release "$version"
  printf 'v%s\n' "$version" >"$work/releases/latest"
}

# Make the archive of release $1 from the commit under test; $2, if given, is a function that
# edits the sources first.
build_release() {
  local release="$1" mutation="${2:-}"
  local prefix="mealie-manager-$release" archive="$work/releases/v$release.tar.gz"
  git -C "$repo_root" archive --format=tar.gz --prefix="$prefix/" -o "$archive" HEAD
  [ -n "$mutation" ] || return 0
  mkdir "$work/src-$release"
  tar -xzf "$archive" -C "$work/src-$release"
  "$mutation" "$work/src-$release/$prefix"
  tar -czf "$archive" -C "$work/src-$release" "$prefix"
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
  docker cp "$repo_root/ct/mealie-manager.sh" "$ct:/root/mealie-manager.sh"
  shim_root_disk_usage
}

# The container's / is the CI runner's disk, so the update's shared storage check (over 80% full
# stops it) would depend on the runner. Answer only that check's "df / -P"; pass the rest through.
shim_root_disk_usage() {
  cat >"$work/df" <<'EOF'
#!/bin/sh
if [ "$*" = "/ -P" ]; then
  printf 'Filesystem 1024-blocks Used Available Capacity Mounted on\n'
  printf 'overlay 100 10 90 10%% /\n'
  exit 0
fi
exec /usr/bin/df "$@"
EOF
  chmod +x "$work/df"
  docker cp "$work/df" "$ct:/usr/local/bin/df"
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
  run_in_ct test -f "$database" || fail "The database is missing"
}

# Publish release $1 as the latest one; $2 is passed to build_release.
publish() {
  build_release "$1" "${2:-}"
  printf 'v%s\n' "$1" >"$work/releases/latest"
  docker cp "$work/releases/v$1.tar.gz" "$ct:/opt/fake-release/v$1.tar.gz"
  docker cp "$work/releases/latest" "$ct:/opt/fake-release/latest"
}

break_build() {
  printf 'CI: this is not a lock file\n' >"$1/uv.lock"
}

# A release that migrates the database and then fails to start.
break_start() {
  local versions="$1/src/mealie_manager/db/migrations/versions" head=""
  head="$(find "$versions" -name '[0-9][0-9][0-9][0-9]_*.py' -exec basename {} \; |
    sort | tail -n 1 | cut -d_ -f1)"
  [ -n "$head" ] || fail "No migration found to follow"
  cat >"$versions/ci_fail.py" <<EOF
"""CI: a migration that a restored update must undo."""

import sqlalchemy as sa
from alembic import op

revision = "ci_fail"
down_revision = "$head"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("ci_migrated", sa.Column("id", sa.Integer(), primary_key=True))


def downgrade() -> None:
    op.drop_table("ci_migrated")
EOF
  cat >>"$1/src/mealie_manager/main.py" <<'EOF'


_ci_create_app = create_app


def create_app() -> FastAPI:
    _ci_create_app()
    raise RuntimeError("CI: this release fails to start")
EOF
}

# The update as `update` runs it, unattended. var_cpu and var_ram keep the shared resource check
# (which stops an unattended update) from depending on the size of the CI runner.
run_update() {
  docker exec \
    -e PHS_SILENT=1 -e DIAGNOSTICS=no -e TERM=dumb -e COMMUNITY_SCRIPTS_CORE_DIR=/opt/cs-core \
    -e var_cpu=1 -e var_ram=1 \
    "$ct" bash /root/mealie-manager.sh 2>&1 | tee "$work/update.log"
}

expect_in_update_log() {
  grep -qF -- "$1" "$work/update.log" || fail "The update did not say: $1"
}

# Run Python on the database as the service user; $1 is the code, the rest its arguments.
in_database() {
  local code="$1"
  shift
  run_in_ct runuser -u mealie-manager -- /opt/mealie-manager/.venv/bin/python -c \
    "import sqlite3, sys; db = sqlite3.connect('$database', timeout=10); $code" "$@"
}

add_marker() {
  in_database 'db.execute("CREATE TABLE IF NOT EXISTS ci_marker (name TEXT)"); db.execute("INSERT INTO ci_marker VALUES (?)", (sys.argv[1],)); db.commit()' "$1"
}

check_markers() {
  local found=""
  found="$(in_database 'print(*[row[0] for row in db.execute("SELECT name FROM ci_marker ORDER BY rowid")])')"
  [ "$found" = "$1" ] || fail "The data is '$found', not '$1'"
}

config_checksums() {
  run_in_ct sha256sum "$env_file" "$unit_file"
}

service_instance() {
  run_in_ct systemctl show -p MainPID -p ActiveEnterTimestampMonotonic mealie-manager
}

# What must hold after every update, successful or not. $1 is the expected data.
check_updated_state() {
  local installed="" path=""
  wait_healthy
  check_service
  check_markers "$1"
  installed="$(run_in_ct cat /root/.mealie-manager)"
  [ "$installed" = "$version" ] || fail "The recorded version is $installed, not $version"
  [ "$(config_checksums)" = "$checksums" ] || fail "The env file or the unit changed"
  for path in /opt/mealie-manager.previous /opt/mealie-manager.discard /root/.mealie-manager.pending; do
    run_in_ct test ! -e "$path" || fail "$path was left behind"
  done
}

check_update_to_newer_release() {
  add_marker before-update
  publish 999.0.1
  run_update || fail "The update to 999.0.1 failed"
  version="999.0.1"
  expect_in_update_log "Updated successfully!"
  run_in_ct test -f "$database.backup" || fail "There is no database backup"
  check_updated_state "before-update"
}

check_update_again() {
  local before=""
  before="$(service_instance)"
  run_update || fail "Updating again failed"
  expect_in_update_log "No update available"
  [ "$(service_instance)" = "$before" ] || fail "Updating again restarted the service"
  check_updated_state "before-update"
}

check_build_failure_is_undone() {
  add_marker before-build-failure
  publish 999.0.2 break_build
  if run_update; then
    fail "The update to a release that does not build succeeded"
  fi
  expect_in_update_log "Update to v999.0.2 failed: v$version has been restored and is running"
  check_updated_state "before-update before-build-failure"
}

check_start_failure_is_undone() {
  local tables=""
  add_marker before-start-failure
  publish 999.0.3 break_start
  if run_update; then
    fail "The update to a release that does not start succeeded"
  fi
  expect_in_update_log "Update to v999.0.3 failed: v$version has been restored and is running"
  run_in_ct journalctl -u mealie-manager --no-pager >"$work/journal.txt"
  grep -qF "CI: this release fails to start" "$work/journal.txt" ||
    fail "The new release did not get as far as starting"
  check_updated_state "before-update before-build-failure before-start-failure"
  tables="$(in_database 'print(*[row[0] for row in db.execute("SELECT name FROM sqlite_master")])')"
  [[ " $tables " != *" ci_migrated "* ]] || fail "The failed release's migration was not undone"
}

prepare_sources
start_container
run_install
wait_healthy
check_service
check_files
check_key_is_private
check_restart
checksums="$(config_checksums)"
check_update_to_newer_release
check_update_again
check_build_failure_is_undone
check_start_failure_is_undone
echo "The install and update scripts work in a Debian 13 container with systemd."
