#!/usr/bin/env bash
set -euo pipefail

# Divergent UI 自动守护脚本。
# 能力：
# 1. ensure: 服务不存在则后台启动。
# 2. 热更新：检测 UI/引擎文件变更后自动重启加载最新版本。
# 3. status/stop/restart: 便于在任意项目里管理服务生命周期。

CODEX_HOME_DIR="${CODEX_HOME:-$HOME/.codex}"
DEFAULT_STORE_DIR="${CODEX_HOME_DIR}/skills-data/thinking-divergent/sessions"
DEFAULT_WORKSPACE_DIR="${PWD}"
DEFAULT_HOST="127.0.0.1"
DEFAULT_PORT="8765"

ACTION="ensure"
HOST="${DEFAULT_HOST}"
PORT="${DEFAULT_PORT}"
STORE_DIR="${DEFAULT_STORE_DIR}"
WORKSPACE_DIR="${DEFAULT_WORKSPACE_DIR}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVER_SCRIPT="${SCRIPT_DIR}/divergent_ui_server.py"
ENGINE_SCRIPT="${SCRIPT_DIR}/divergent_session.py"
ASSET_DIR="$(cd "${SCRIPT_DIR}/../assets/divergent-ui" && pwd)"

if [[ ! -f "${SERVER_SCRIPT}" ]]; then
  echo "错误: 未找到 UI 服务脚本: ${SERVER_SCRIPT}" >&2
  exit 1
fi

RUNTIME_ROOT_CANDIDATE="${CODEX_HOME_DIR}/skills-data/thinking-divergent/ui-runtime"
if mkdir -p "${RUNTIME_ROOT_CANDIDATE}" >/dev/null 2>&1; then
  RUNTIME_ROOT="${RUNTIME_ROOT_CANDIDATE}"
else
  RUNTIME_ROOT="/tmp/dv-ui-runtime-${USER:-user}"
  mkdir -p "${RUNTIME_ROOT}"
fi

HOST_TAG=""
STATE_PREFIX=""
PID_FILE=""
HASH_FILE=""
CFG_FILE=""
LOG_FILE=""

print_usage() {
  cat <<'EOF'
用法:
  ensure_divergent_ui.sh [ensure|restart|stop|status] [options]

动作:
  ensure   确保服务可用（默认）
  restart  强制重启服务
  stop     停止服务
  status   查看服务状态

选项:
  --host <host>                 监听地址，默认 127.0.0.1
  --port <port>                 监听端口，默认 8765
  --store-dir <dir>             会话目录，默认 ~/.codex/skills-data/thinking-divergent/sessions
  --workspace-dir <dir>         工作目录，默认当前目录
  --python-bin <python>         Python 命令，默认 python3
EOF
}

read_pid() {
  if [[ -f "${PID_FILE}" ]]; then
    tr -d '[:space:]' < "${PID_FILE}"
  fi
}

is_pid_alive() {
  local pid="$1"
  if [[ -z "${pid}" ]]; then
    return 1
  fi
  kill -0 "${pid}" >/dev/null 2>&1
}

is_healthy() {
  curl -fsS --max-time 1 "http://${HOST}:${PORT}/api/health" >/dev/null 2>&1
}

compute_runtime_hash() {
  "${PYTHON_BIN}" - "${SERVER_SCRIPT}" "${ENGINE_SCRIPT}" "${ASSET_DIR}" <<'PY'
import hashlib
import pathlib
import sys

server = pathlib.Path(sys.argv[1])
engine = pathlib.Path(sys.argv[2])
asset_dir = pathlib.Path(sys.argv[3])

files = [server, engine]
if asset_dir.exists():
    files.extend(sorted([p for p in asset_dir.rglob("*") if p.is_file()], key=lambda x: str(x)))

h = hashlib.sha256()
for path in files:
    h.update(str(path).encode("utf-8"))
    h.update(b"\0")
    h.update(path.read_bytes())
    h.update(b"\0")

print(h.hexdigest())
PY
}

write_state() {
  local hash="$1"
  cat > "${CFG_FILE}" <<EOF
HOST=${HOST}
PORT=${PORT}
STORE_DIR=${STORE_DIR}
WORKSPACE_DIR=${WORKSPACE_DIR}
SERVER_SCRIPT=${SERVER_SCRIPT}
EOF
  echo "${hash}" > "${HASH_FILE}"
}

cleanup_state() {
  rm -f "${PID_FILE}" "${HASH_FILE}" "${CFG_FILE}"
}

refresh_state_paths() {
  HOST_TAG="$(echo "${HOST}" | tr '.:' '__')"
  STATE_PREFIX="${RUNTIME_ROOT}/${HOST_TAG}_${PORT}"
  PID_FILE="${STATE_PREFIX}.pid"
  HASH_FILE="${STATE_PREFIX}.hash"
  CFG_FILE="${STATE_PREFIX}.cfg"
  LOG_FILE="${STATE_PREFIX}.log"
}

stop_server() {
  local pid
  pid="$(read_pid || true)"
  if ! is_pid_alive "${pid}"; then
    cleanup_state
    echo "Divergent UI 未运行，无需停止" >&2
    return 0
  fi

  kill "${pid}" >/dev/null 2>&1 || true
  sleep 0.4
  if is_pid_alive "${pid}"; then
    kill -9 "${pid}" >/dev/null 2>&1 || true
  fi
  cleanup_state
  echo "Divergent UI 已停止 (pid=${pid})" >&2
}

start_server() {
  local hash="$1"
  mkdir -p "${STORE_DIR}" "${WORKSPACE_DIR}"

  nohup "${PYTHON_BIN}" "${SERVER_SCRIPT}" \
    --host "${HOST}" \
    --port "${PORT}" \
    --store-dir "${STORE_DIR}" \
    --workspace-dir "${WORKSPACE_DIR}" \
    >> "${LOG_FILE}" 2>&1 &

  local pid="$!"
  echo "${pid}" > "${PID_FILE}"
  sleep 0.8

  if ! is_healthy; then
    echo "错误: Divergent UI 启动失败，请查看日志 ${LOG_FILE}" >&2
    tail -n 20 "${LOG_FILE}" >&2 || true
    cleanup_state
    return 1
  fi

  write_state "${hash}"
  echo "Divergent UI 已启动: http://${HOST}:${PORT} (pid=${pid})" >&2
}

ensure_server() {
  local current_hash cached_hash cached_cfg pid
  current_hash="$(compute_runtime_hash)"
  cached_hash="$(cat "${HASH_FILE}" 2>/dev/null || true)"
  cached_cfg="$(cat "${CFG_FILE}" 2>/dev/null || true)"
  pid="$(read_pid || true)"

  local target_cfg
  target_cfg="$(cat <<EOF
HOST=${HOST}
PORT=${PORT}
STORE_DIR=${STORE_DIR}
WORKSPACE_DIR=${WORKSPACE_DIR}
SERVER_SCRIPT=${SERVER_SCRIPT}
EOF
)"

  if is_healthy; then
    if [[ "${current_hash}" != "${cached_hash}" || "${target_cfg}" != "${cached_cfg}" ]]; then
      # 已启动但配置或代码有变化，自动重启热更新。
      if is_pid_alive "${pid}"; then
        stop_server
        start_server "${current_hash}"
      else
        # 端口上存在外部服务（非本脚本托管），仅提示不强杀。
        echo "Divergent UI 已运行，但不受当前脚本管理；如需热更新请先手动释放端口 ${PORT}" >&2
      fi
    else
      echo "Divergent UI 已在运行: http://${HOST}:${PORT}" >&2
    fi
    return 0
  fi

  if is_pid_alive "${pid}"; then
    stop_server
  fi
  start_server "${current_hash}"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    ensure|restart|stop|status)
      ACTION="$1"
      shift
      ;;
    --host)
      HOST="${2:-}"
      shift 2
      ;;
    --port)
      PORT="${2:-}"
      shift 2
      ;;
    --store-dir)
      STORE_DIR="${2:-}"
      shift 2
      ;;
    --workspace-dir)
      WORKSPACE_DIR="${2:-}"
      shift 2
      ;;
    --python-bin)
      PYTHON_BIN="${2:-}"
      shift 2
      ;;
    -h|--help)
      print_usage
      exit 0
      ;;
    *)
      echo "错误: 不支持的参数 $1" >&2
      print_usage
      exit 1
      ;;
  esac
done

refresh_state_paths

case "${ACTION}" in
  ensure)
    ensure_server
    ;;
  restart)
    stop_server || true
    start_server "$(compute_runtime_hash)"
    ;;
  stop)
    stop_server
    ;;
  status)
    if is_healthy; then
      echo "Divergent UI 运行中: http://${HOST}:${PORT}" >&2
      echo "日志: ${LOG_FILE}" >&2
      exit 0
    fi
    echo "Divergent UI 未运行 (host=${HOST}, port=${PORT})" >&2
    exit 1
    ;;
  *)
    echo "错误: 未知动作 ${ACTION}" >&2
    exit 1
    ;;
esac
