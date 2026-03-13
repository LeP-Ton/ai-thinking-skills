#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR="${ROOT_DIR}/skills"
DEST_DIR="${CODEX_HOME:-$HOME/.codex}/skills"

FORCE=0
if [[ "${1:-}" == "--force" ]]; then
  FORCE=1
fi

if [[ ! -d "${SRC_DIR}" ]]; then
  echo "错误: 未找到 skills 目录: ${SRC_DIR}" >&2
  exit 1
fi

mkdir -p "${DEST_DIR}"

install_one() {
  local skill_name="$1"
  local src_path="${SRC_DIR}/${skill_name}"
  local dest_path="${DEST_DIR}/${skill_name}"

  if [[ ! -d "${src_path}" ]]; then
    echo "错误: 未找到技能目录: ${src_path}" >&2
    exit 1
  fi

  if [[ -d "${dest_path}" ]]; then
    if [[ "${FORCE}" -eq 1 ]]; then
      rm -rf "${dest_path}"
      cp -R "${src_path}" "${dest_path}"
      echo "已覆盖安装: ${skill_name}"
    else
      echo "已跳过(已存在): ${skill_name}，如需覆盖请加 --force"
    fi
  else
    cp -R "${src_path}" "${dest_path}"
    echo "已安装: ${skill_name}"
  fi
}

install_one "thinking-divergent"
install_one "thinking-logical"
install_one "thinking-critic"

echo "安装完成，目标目录: ${DEST_DIR}"
echo "请重启 Codex 以加载新技能。"
