#!/usr/bin/env bash
# 本地统一服务入口：./services.sh start|stop|restart|status
set -euo pipefail
APP_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MCP_CONFIG="${CCAPPS_MCP_ENV_FILE:-${APP_ROOT}/deploy/workbuddy/remote.env}"
MCP_PORTS=(9011 9012 9013 9014 9015 9016 9017)
set_mcp_target() {
  MCP_PORT_NUMBER="$1"
  case "$1" in
    9011) MCP_PROFILE=overview ;; 9012) MCP_PROFILE=quote ;;
    9013) MCP_PROFILE=forecast ;; 9014) MCP_PROFILE=inventory ;;
    9015) MCP_PROFILE=supply ;; 9016) MCP_PROFILE=schedule ;;
    9017) MCP_PROFILE=full ;;
    *) return 2 ;;
  esac
  MCP_PID_FILE="/tmp/ccapps-workbuddy-${MCP_PORT_NUMBER}.pid"
  MCP_LOG_FILE="/tmp/ccapps-workbuddy-${MCP_PORT_NUMBER}.log"
}
exec 9>/tmp/ccapps-local-services.lock
flock -w 20 9 || { echo '另一个服务操作正在进行，请稍后重试。' >&2; exit 1; }

listening() { ss -H -ltn "sport = :$1" | rg -q .; }
web_health() { [[ "$(curl --noproxy '*' --max-time 5 -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$1/data/login/" || true)" == 200 ]]; }
mcp_health() (
  [[ -f "$MCP_CONFIG" ]] || exit 1
  set -a; source "$MCP_CONFIG"; set +a
  export MCP_PORT="$MCP_PORT_NUMBER"
  "$APP_ROOT/venv/bin/python" - <<'PY'
import os,sys,urllib.request,json
try:
    request=urllib.request.Request('http://127.0.0.1:'+os.environ.get('MCP_PORT','9011')+'/health',headers={'Authorization':'Bearer '+os.environ.get('MCP_TOKEN','')})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=4) as response:
        assert response.status==200 and json.load(response).get('status')=='ok'
except Exception:
    sys.exit(1)
PY
)
managed_mcp() {
  [[ -f "$MCP_PID_FILE" ]] || return 1
  local service_pid; service_pid="$(cat "$MCP_PID_FILE")"
  [[ "$service_pid" =~ ^[0-9]+$ && -r "/proc/$service_pid/cmdline" ]] || return 1
  tr '\0' ' ' < "/proc/$service_pid/cmdline" | rg -F "$APP_ROOT/deploy/workbuddy/server.py" >/dev/null || return 1
  tr '\0' '\n' < "/proc/$service_pid/environ" | rg -x "MCP_PORT=${MCP_PORT_NUMBER}" >/dev/null
}
web_command() {
  local port_number="$1" action="$2" workspace_flag=0
  [[ "$port_number" == 8011 ]] && workspace_flag=1
  if ! CCAPPS_DEV_PORT="$port_number" CCAPPS_AGENT_WORKSPACE="$workspace_flag" bash "$APP_ROOT/scripts/devserver_8001.sh" "$action" >"/tmp/ccapps-service-${port_number}.log" 2>&1 9>&-; then
    tail -n 35 "/tmp/ccapps-service-${port_number}.log"; return 1
  fi
}
start_mcp() {
  if listening "$MCP_PORT_NUMBER"; then
    mcp_health && { echo "MCP ${MCP_PORT_NUMBER} 已在运行"; return; }
    echo "MCP端口 ${MCP_PORT_NUMBER} 已被其他或异常服务占用，未强制停止。" >&2; return 1
  fi
  [[ -f "$MCP_CONFIG" ]] || { echo "缺少MCP配置：$MCP_CONFIG" >&2; return 1; }
  nohup setsid bash "$APP_ROOT/deploy/workbuddy/run.sh" --port "$MCP_PORT_NUMBER" --profile "$MCP_PROFILE" >"$MCP_LOG_FILE" 2>&1 < /dev/null 9>&- &
  echo $! > "$MCP_PID_FILE"
  for attempt in {1..30}; do
    if mcp_health; then return 0; fi
    kill -0 "$(cat "$MCP_PID_FILE")" 2>/dev/null || break
    sleep 0.5
  done
  echo "MCP启动失败，日志：$MCP_LOG_FILE" >&2
  tail -n 25 "$MCP_LOG_FILE" >&2
  return 1
}
stop_mcp() {
  if managed_mcp; then
    local service_pid; service_pid="$(cat "$MCP_PID_FILE")"
    kill "$service_pid"
    for attempt in {1..30}; do kill -0 "$service_pid" 2>/dev/null || break; sleep 0.2; done
    if kill -0 "$service_pid" 2>/dev/null; then echo 'MCP仍在退出，请稍后重试。' >&2; return 1; fi
    rm -f "$MCP_PID_FILE"
  elif listening "$MCP_PORT_NUMBER"; then
    echo "MCP ${MCP_PORT_NUMBER} 不是本脚本管理的进程，未停止。" >&2; return 1
  else
    rm -f "$MCP_PID_FILE"
  fi
}
status_all() {
  local failed=0
  if pg_isready -h "${POSTGRES_HOST:-127.0.0.1}" -p "${POSTGRES_PORT:-5432}" >/dev/null 2>&1; then echo '数据库 5432：可用'; else echo '数据库：不可用'; failed=1; fi
  for port_number in 8001 8011; do
    if web_health "$port_number"; then echo "网页服务 ${port_number}：正常"; else echo "网页服务 ${port_number}：未启动或异常"; failed=1; fi
  done
  for port_number in "${MCP_PORTS[@]}"; do
    set_mcp_target "$port_number"
    if mcp_health; then echo "MCP ${MCP_PORT_NUMBER}（${MCP_PROFILE}）：正常"; else echo "MCP ${MCP_PORT_NUMBER}（${MCP_PROFILE}）：未启动或异常"; failed=1; fi
  done
  return "$failed"
}
start_all() {
  pg_isready -h "${POSTGRES_HOST:-127.0.0.1}" -p "${POSTGRES_PORT:-5432}" >/dev/null 2>&1 || { echo '请先启动本地数据库。' >&2; return 1; }
  web_command 8001 start
  web_command 8011 start
  for port_number in "${MCP_PORTS[@]}"; do
    set_mcp_target "$port_number"
    start_mcp
  done
  status_all
}
stop_all() {
  local failed=0
  for port_number in "${MCP_PORTS[@]}"; do
    set_mcp_target "$port_number"
    stop_mcp || failed=1
  done
  web_command 8011 stop || failed=1
  web_command 8001 stop || failed=1
  return "$failed"
}
case "${1:-status}" in
  start) start_all ;;
  stop) stop_all ;;
  restart) stop_all; start_all ;;
  status) status_all ;;
  -h|--help|help) echo '用法：./services.sh start|stop|restart|status'; echo '管理8001业务页、8011工作台和9011—9017七个MCP；检查数据库，不停止数据库。'; echo '日志：/tmp/ccapps-runserver-8001.log、/tmp/ccapps-runserver-8011.log、/tmp/ccapps-workbuddy-9011.log 至 ccapps-workbuddy-9017.log' ;;
  *) echo '用法：./services.sh start|stop|restart|status' >&2; exit 2 ;;
esac
