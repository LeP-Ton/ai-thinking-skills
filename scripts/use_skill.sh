#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILL_DIR="${ROOT_DIR}/prompt-skills"

print_usage() {
  cat <<'EOF'
用法:
  ./scripts/use_skill.sh <mode> [task]

参数:
  mode  可选: divergent | logical | critic
  task  可选: 当前任务描述，传入后会自动附加到输出末尾

示例:
  ./scripts/use_skill.sh logical "分析缓存击穿问题并给出修复方案"
EOF
}

if [[ "${1:-}" == "" || "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  print_usage
  exit 0
fi

MODE="$1"
TASK="${2:-}"

case "${MODE}" in
  divergent|logical|critic)
    MODE_FILE="${SKILL_DIR}/${MODE}.md"
    ;;
  *)
    echo "错误: 不支持的 mode '${MODE}'" >&2
    print_usage
    exit 1
    ;;
esac

BASE_FILE="${SKILL_DIR}/base.md"

if [[ ! -f "${BASE_FILE}" || ! -f "${MODE_FILE}" ]]; then
  echo "错误: 缺少 skill 文件，请检查 prompt-skills 目录" >&2
  exit 1
fi

# 发散模式默认自动拉起 UI（可通过 AUTO_DIVERGENT_UI=0 关闭）。
if [[ "${MODE}" == "divergent" && "${AUTO_DIVERGENT_UI:-1}" != "0" ]]; then
  UI_HOST="${DV_UI_HOST:-127.0.0.1}"
  UI_PORT="${DV_UI_PORT:-8765}"
  UI_STORE_DIR="${DV_UI_STORE_DIR:-${HOME}/.codex/skills-data/thinking-divergent/sessions}"
  UI_WORKSPACE_DIR="${DV_UI_WORKSPACE_DIR:-${PWD}}"

  if ! "${ROOT_DIR}/scripts/ensure_divergent_ui.sh" ensure \
      --host "${UI_HOST}" \
      --port "${UI_PORT}" \
      --store-dir "${UI_STORE_DIR}" \
      --workspace-dir "${UI_WORKSPACE_DIR}" >/dev/null; then
    echo "警告: 发散 UI 自动启动失败，可手动执行 scripts/ensure_divergent_ui.sh" >&2
  fi
fi

# 输出组合后的 prompt，便于直接复制到 Codex。
cat "${BASE_FILE}"
echo
cat "${MODE_FILE}"

if [[ -n "${TASK}" ]]; then
  cat <<EOF

## 当前任务
${TASK}
EOF
fi
