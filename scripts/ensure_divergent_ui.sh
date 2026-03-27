#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCAL_TOOL="${ROOT_DIR}/skills/thinking-divergent/scripts/ensure_divergent_ui.sh"
INSTALLED_TOOL="${CODEX_HOME:-$HOME/.codex}/skills/thinking-divergent/scripts/ensure_divergent_ui.sh"

if [[ -f "${LOCAL_TOOL}" ]]; then
  bash "${LOCAL_TOOL}" "$@"
  exit 0
fi

if [[ -f "${INSTALLED_TOOL}" ]]; then
  bash "${INSTALLED_TOOL}" "$@"
  exit 0
fi

echo "错误: 未找到 ensure_divergent_ui.sh，请先安装 thinking-divergent skill" >&2
exit 1
