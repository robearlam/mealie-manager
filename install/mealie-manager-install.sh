#!/usr/bin/env bash

# Copyright (c) 2021-2026 community-scripts ORG
# Author: robearlam
# License: MIT | https://github.com/community-scripts/ProxmoxVE/raw/main/LICENSE
# Source: https://github.com/robearlam/mealie-manager

# shellcheck disable=SC1091  # the shared functions arrive in FUNCTIONS_FILE_PATH at run time
source /dev/stdin <<<"$FUNCTIONS_FILE_PATH"
color
verb_ip6
catch_errors
setting_up_container
network_check
update_os

msg_info "Creating Service User"
useradd --system --user-group --no-create-home --shell /usr/sbin/nologin mealie-manager
msg_ok "Created Service User"

fetch_and_deploy_gh_release "mealie-manager" "robearlam/mealie-manager" "tarball"

# The release's Dockerfile is the one source for the uv version.
uv_version="$(sed -n -E 's|.*ghcr\.io/astral-sh/uv:([0-9]+\.[0-9]+\.[0-9]+).*|\1|p' /opt/mealie-manager/Dockerfile | head -n 1)"
if [[ -z "$uv_version" ]]; then
  msg_error "No uv version found in /opt/mealie-manager/Dockerfile."
  exit 1
fi

export UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python
UV_VERSION="$uv_version" PYTHON_VERSION="3.12" setup_uv

msg_info "Installing Mealie Manager"
cd /opt/mealie-manager || exit 1
UV_PYTHON_PREFERENCE=only-managed UV_COMPILE_BYTECODE=1 \
  SETUPTOOLS_SCM_PRETEND_VERSION="$(<"$HOME/.mealie-manager")" \
  $STD uv sync --locked --no-dev
chown -R root:root /opt/mealie-manager
chmod -R u=rwX,go=rX /opt/mealie-manager
msg_ok "Installed Mealie Manager"

msg_info "Writing Environment File"
install -d -m 0750 -o mealie-manager -g mealie-manager /var/lib/mealie-manager
install -d -m 0755 /etc/mealie-manager
# The key goes straight from /dev/urandom into the file: no variable or argument holds it.
(
  umask 077
  {
    printf 'MEALIE_MANAGER_SECRET_KEY='
    od -An -N32 -tx1 /dev/urandom | tr -d ' \n'
    printf '\nMEALIE_MANAGER_DATA_DIR=/var/lib/mealie-manager\n'
    printf 'TZ=%s\n' "$(cat /etc/timezone)"
  } >/etc/mealie-manager/env
)
chown root:mealie-manager /etc/mealie-manager/env
chmod 0640 /etc/mealie-manager/env
msg_ok "Wrote Environment File"

msg_info "Creating Service"
cat <<'EOF' >/etc/systemd/system/mealie-manager.service
[Unit]
Description=Mealie Manager
After=network-online.target
Wants=network-online.target

[Service]
User=mealie-manager
EnvironmentFile=/etc/mealie-manager/env
WorkingDirectory=/opt/mealie-manager
ExecStart=/opt/mealie-manager/.venv/bin/uvicorn --factory mealie_manager.main:create_app --host 0.0.0.0 --port 6325
Restart=on-failure
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/var/lib/mealie-manager
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF
systemctl enable -q --now mealie-manager
msg_ok "Created Service"

msg_info "Waiting for Mealie Manager"
deadline=$((SECONDS + 60))
until curl -fsS --max-time 2 http://127.0.0.1:6325/healthz >/dev/null 2>&1; do
  if ((SECONDS >= deadline)); then
    msg_error "Mealie Manager did not answer on /healthz within 60 seconds. See: journalctl -u mealie-manager"
    exit 1
  fi
  sleep 2
done
msg_ok "Mealie Manager is running"

motd_ssh
customize
cleanup_lxc
