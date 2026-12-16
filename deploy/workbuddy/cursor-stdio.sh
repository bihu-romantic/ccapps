#!/usr/bin/env bash
# Cursor stdio MCP launcher — avoids remote HTTP OAuth prompts.
# Usage: cursor-stdio.sh <overview|quote|forecast|inventory|supply|schedule|full>
set -euo pipefail
service_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
profile="${1:-}"
case "$profile" in
  overview|quote|forecast|inventory|supply|schedule|full) ;;
  *)
    echo "用法：$0 overview|quote|forecast|inventory|supply|schedule|full" >&2
    exit 2
    ;;
esac
config_file="${CCAPPS_MCP_ENV_FILE:-${service_dir}/remote.env}"
if [[ ! -f "$config_file" ]]; then
  echo "缺少配置文件：$config_file" >&2
  exit 1
fi
set -a
# shellcheck disable=SC1090
source "$config_file"
set +a
export MCP_TRANSPORT=stdio
export MCP_AGENT_PROFILE="$profile"
exec "${MCP_PYTHON:-${service_dir}/../../venv/bin/python}" "$service_dir/server.py"
