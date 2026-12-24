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

function update_script() {
  header_info
  msg_error "Updating Mealie Manager is not supported yet. Nothing was changed."
  exit 1
}

start
build_container
description

msg_ok "Completed successfully!\n"
echo -e "${CREATING}${GN}Mealie Manager setup has been successfully initialized!${CL}"
echo -e "${INFO}${YW}Access it using the following URL:${CL}"
echo -e "${GATEWAY}${BGN}http://${IP}:6325${CL}"
