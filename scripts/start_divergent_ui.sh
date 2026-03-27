#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCAL_SERVER="${ROOT_DIR}/skills/thinking-divergent/scripts/divergent_ui_server.py"
INSTALLED_SERVER="${CODEX_HOME:-$HOME/.codex}/skills/thinking-divergent/scripts/divergent_ui_server.py"

if [[ -f "${LOCAL_SERVER}" ]]; then
  python3 "${LOCAL_SERVER}" "$@"
  exit 0
fi

if [[ -f "${INSTALLED_SERVER}" ]]; then
  python3 "${INSTALLED_SERVER}" "$@"
  exit 0
fi

echo "错误: 未找到 divergent_ui_server.py，请先安装 thinking-divergent skill" >&2
exit 1
