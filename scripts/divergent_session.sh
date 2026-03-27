#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCAL_TOOL="${ROOT_DIR}/skills/thinking-divergent/scripts/divergent_session.py"
INSTALLED_TOOL="${CODEX_HOME:-$HOME/.codex}/skills/thinking-divergent/scripts/divergent_session.py"

if [[ -f "${LOCAL_TOOL}" ]]; then
  python3 "${LOCAL_TOOL}" "$@"
  exit 0
fi

if [[ -f "${INSTALLED_TOOL}" ]]; then
  python3 "${INSTALLED_TOOL}" "$@"
  exit 0
fi

echo "错误: 未找到 divergent_session.py，请先安装 thinking-divergent skill" >&2
exit 1
