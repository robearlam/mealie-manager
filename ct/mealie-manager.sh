#!/usr/bin/env bash
# >>> mealie-manager repository (delete this block for the community PR) >>>
export COMMUNITY_SCRIPTS_URL="${COMMUNITY_SCRIPTS_URL:-https://raw.githubusercontent.com/robearlam/mealie-manager/main}"
export COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL="${COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL:-1}"
# <<< mealie-manager repository <<<
_cs_boot="${COMMUNITY_SCRIPTS_CORE_DIR:-$(dirname "${BASH_SOURCE[0]}")/../../core}/core/build.func"
# shellcheck disable=SC1090  # the shared functions are loaded from community-scripts at run time
source "$_cs_boot" 2>/dev/null || source <(curl -fsSL "${COMMUNITY_SCRIPTS_CORE_URL:-https://raw.githubusercontent.com/community-scripts/core/main}/core/build.func")
# Copyright (c) 2021-2026 community-scripts ORG
# Author: robearlam
# License: MIT | https://github.com/community-scripts/ProxmoxVE/raw/main/LICENSE
# Source: https://github.com/robearlam/mealie-manager

APP="Mealie-Manager"
var_tags="${var_tags:-recipes}"
var_cpu="${var_cpu:-2}"
var_ram="${var_ram:-2048}"
var_disk="${var_disk:-6}"
var_os="${var_os:-debian}"
var_version="${var_version:-13}"
var_arm64="${var_arm64:-no}"
var_unprivileged="${var_unprivileged:-1}"

header_info "$APP"
variables
color
catch_errors

# Helpers for update_script, which runs inside the container. An update keeps the old program in
# /opt/mealie-manager.previous until the new one answers; while that folder exists, it is restored.

function mm_wait_healthy() {
  local deadline=$((SECONDS + 60))
  until curl -fsS --max-time 2 http://127.0.0.1:6325/healthz >/dev/null 2>&1; do
    if ((SECONDS >= deadline)); then
      return 1
    fi
    sleep 2
  done
  return 0
}

# The build steps of install/mealie-manager-install.sh: change both together.
function mm_build_release() {
  local uv_version
  # The release's Dockerfile is the one source for the uv version.
  uv_version="$(sed -n -E 's|.*ghcr\.io/astral-sh/uv:([0-9]+\.[0-9]+\.[0-9]+).*|\1|p' /opt/mealie-manager/Dockerfile | head -n 1)"
  if [[ -z "$uv_version" ]]; then
    msg_error "No uv version found in /opt/mealie-manager/Dockerfile."
    return 1
  fi

  export UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python
  UV_VERSION="$uv_version" PYTHON_VERSION="3.12" setup_uv

  msg_info "Installing Mealie Manager"
  cd /opt/mealie-manager || return 1
  UV_PYTHON_PREFERENCE=only-managed UV_COMPILE_BYTECODE=1 \
    SETUPTOOLS_SCM_PRETEND_VERSION="$(<"$HOME/.mealie-manager")" \
    $STD uv sync --locked --no-dev
  chown -R root:root /opt/mealie-manager
  chmod -R u=rwX,go=rX /opt/mealie-manager
  msg_ok "Installed Mealie Manager"
}

# Runs only in update_script's subshell, where any failure ends the subshell.
function mm_deploy_release() {
  fetch_and_deploy_gh_release "mealie-manager" "robearlam/mealie-manager" "tarball"
  mm_build_release
  msg_info "Starting Mealie Manager"
  systemctl start mealie-manager
  if ! mm_wait_healthy; then
    msg_error "Mealie Manager did not answer on /healthz within 60 seconds."
    journalctl -u mealie-manager -n 50 --no-pager >&2 || true
    return 1
  fi
  msg_ok "Mealie Manager is running"
}

# Called where errexit does not apply, so every step returns on failure. The program folder is
# moved last: until then an interrupted or failed backup has not replaced anything.
function mm_backup() {
  local db=/var/lib/mealie-manager/mealie-manager.db
  rm -rf /opt/mealie-manager.discard || return 1
  rm -f "$db.backup" "$db.backup-wal" "$db.backup-journal" || return 1
  cp -p "$db" "$db.backup" || return 1
  if [[ -f "$db-wal" ]]; then
    cp -p "$db-wal" "$db.backup-wal" || return 1
  fi
  if [[ -f "$db-journal" ]]; then
    cp -p "$db-journal" "$db.backup-journal" || return 1
  fi
  cp "$HOME/.mealie-manager" "$HOME/.mealie-manager.previous" || return 1
  mv /opt/mealie-manager /opt/mealie-manager.previous || return 1
}

# Also called where errexit does not apply. The program folder is moved back last, so an
# interrupted restore is done again by the next update.
function mm_restore_previous() {
  local db=/var/lib/mealie-manager/mealie-manager.db
  systemctl stop mealie-manager || true
  if [[ -f "$db.backup" ]]; then
    rm -f "$db" "$db-wal" "$db-shm" "$db-journal" || return 1
    cp -p "$db.backup" "$db" || return 1
    if [[ -f "$db.backup-wal" ]]; then
      cp -p "$db.backup-wal" "$db-wal" || return 1
    fi
    if [[ -f "$db.backup-journal" ]]; then
      cp -p "$db.backup-journal" "$db-journal" || return 1
    fi
  fi
  if [[ -f "$HOME/.mealie-manager.previous" ]]; then
    cp "$HOME/.mealie-manager.previous" "$HOME/.mealie-manager" || return 1
  fi
  rm -f "$HOME/.mealie-manager.pending" || return 1
  if [[ -d /opt/mealie-manager.previous ]]; then
    rm -rf /opt/mealie-manager || return 1
    mv /opt/mealie-manager.previous /opt/mealie-manager || return 1
  fi
  # A release that crashed in a loop leaves the unit at its start limit.
  systemctl reset-failed mealie-manager || true
  systemctl start mealie-manager || return 1
  mm_wait_healthy
}

# $1 is the new version, $2 the old one, $3 is 0 when the old one is running again.
function mm_report_failure() {
  if (($3 == 0)); then
    msg_error "Update to v$1 failed: v$2 has been restored and is running"
  else
    msg_error "Update to v$1 failed: v$2 is not running. See: journalctl -u mealie-manager, then run update again"
  fi
}

function update_script() {
  local old="" new="" rc=0 status=0 down=0
  header_info
  check_container_storage
  check_container_resources

  if [[ -d /opt/mealie-manager.previous ]]; then
    if [[ -f "$HOME/.mealie-manager.previous" ]]; then
      old="$(<"$HOME/.mealie-manager.previous")"
    fi
    msg_warn "An earlier update was interrupted; restoring v${old}"
    if ! mm_restore_previous; then
      msg_error "v${old} could not be restored and is not running"
      exit 1
    fi
    msg_ok "Restored v${old}"
  fi

  if [[ ! -d /opt/mealie-manager ]]; then
    msg_error "No ${APP} Installation Found!"
    exit
  fi

  # 1 means up to date; any other status is a failed check. Nothing has been changed.
  check_for_gh_release "mealie-manager" "robearlam/mealie-manager" || rc=$?
  if ((rc == 1)); then
    exit 0
  elif ((rc != 0)); then
    exit "$rc"
  fi
  old="$(<"$HOME/.mealie-manager")"
  new="${CHECK_UPDATE_RELEASE#v}"

  msg_info "Stopping Mealie Manager"
  systemctl stop mealie-manager
  msg_ok "Stopped Mealie Manager"

  msg_info "Backing up Mealie Manager"
  if ! mm_backup; then
    # The program and database are still the old ones, and the backup may be partial.
    { systemctl start mealie-manager && mm_wait_healthy; } || down=1
    mm_report_failure "$new" "$old" "$down"
    exit 1
  fi
  msg_ok "Backed up Mealie Manager"

  # The shared functions may exit, so the deploy runs in a subshell with its own errexit. Testing
  # it with || or if would switch errexit off inside it (ADR-028).
  set +e
  trap - ERR
  (
    set -e
    mm_deploy_release
  )
  status=$?
  set -e
  trap 'error_handler' ERR
  stop_spinner

  if ((status != 0)); then
    # A failed $STD command inside the subshell prints nothing itself.
    tail -n 20 "$(get_active_logfile)" >&2 || true
    mm_restore_previous || down=1
    mm_report_failure "$new" "$old" "$down"
    exit 1
  fi

  # The rename is the commit point: an interrupted delete is never restored as the program.
  mv /opt/mealie-manager.previous /opt/mealie-manager.discard
  # The shared cleanup cannot see a deploy made in a subshell, so the marker is removed here.
  rm -f "$HOME/.mealie-manager.pending" "$HOME/.mealie-manager.previous"
  rm -rf /opt/mealie-manager.discard
  msg_ok "Updated successfully!"
  exit
}

start
build_container
description

msg_ok "Completed successfully!\n"
echo -e "${CREATING}${GN}Mealie Manager setup has been successfully initialized!${CL}"
echo -e "${INFO}${YW}Access it using the following URL:${CL}"
echo -e "${GATEWAY}${BGN}http://${IP}:6325${CL}"
