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
