#!/usr/bin/env bash
set -euo pipefail
service_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
config_file="${CCAPPS_MCP_ENV_FILE:-${service_dir}/remote.env}"
if [[ ! -f "$config_file" ]]; then
  echo "缺少配置文件：$config_file；从 remote.env.example 复制后填写。" >&2
  exit 1
fi
set -a
source "$config_file"
set +a
entrypoint="server.py"
if [[ "${1:-}" == "check" ]]; then entrypoint="check.py"; shift; fi
while [[ $# -gt 0 ]]; do
  case "$1" in
    --port)
      [[ "${2:-}" =~ ^[0-9]+$ ]] || { echo '端口无效' >&2; exit 2; }
      export MCP_PORT="$2"
      export MCP_REMOTE_URL="http://127.0.0.1:${MCP_PORT}/mcp"
      shift 2 ;;
    --profile)
      case "${2:-}" in overview|quote|forecast|inventory|distribution|supply|schedule|full) export MCP_AGENT_PROFILE="$2" ;; *) echo '智能体配置无效' >&2; exit 2 ;; esac
      shift 2 ;;
    *) echo '用法：run.sh [check] [--port 9011] [--profile overview]' >&2; exit 2 ;;
  esac
done
if [[ "${MCP_TRANSPORT:-stdio}" == http ]]; then
  case "${MCP_PORT:-9011}" in
    9011) export MCP_AGENT_PROFILE=overview ;;
    9017) export MCP_AGENT_PROFILE=full ;;
  esac
fi
exec "${MCP_PYTHON:-${service_dir}/../../venv/bin/python}" "$service_dir/$entrypoint"
