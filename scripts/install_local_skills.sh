#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR="${ROOT_DIR}/skills"
DEST_DIR="${CODEX_HOME:-$HOME/.codex}/skills"

FORCE=0
LINK=0

print_usage() {
  cat <<'EOF'
用法:
  ./scripts/install_local_skills.sh [--force] [--link]

参数:
  --force  如果目标已存在则先删除再安装
  --link   使用软链接安装（推荐开发态），改动可实时生效
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --force)
      FORCE=1
      shift
      ;;
    --link)
      LINK=1
      shift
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

  if [[ -e "${dest_path}" || -L "${dest_path}" ]]; then
    if [[ "${FORCE}" -eq 1 ]]; then
      rm -rf "${dest_path}"
    else
      echo "已跳过(已存在): ${skill_name}，如需覆盖请加 --force"
      if [[ "${LINK}" -eq 1 ]]; then
        echo "提示: 当前目标已存在，若要切换为软链接安装请使用 --force --link"
      fi
      return 0
    fi
  fi

  if [[ "${LINK}" -eq 1 ]]; then
    ln -s "${src_path}" "${dest_path}"
    if [[ "${FORCE}" -eq 1 ]]; then
      echo "已覆盖软链安装: ${skill_name} -> ${src_path}"
    else
      echo "已软链安装: ${skill_name} -> ${src_path}"
    fi
  else
    cp -R "${src_path}" "${dest_path}"
    if [[ "${FORCE}" -eq 1 ]]; then
      echo "已覆盖安装: ${skill_name}"
    else
      echo "已安装: ${skill_name}"
    fi
  fi
}

install_one "thinking-divergent"
install_one "thinking-logical"
install_one "thinking-critic"

echo "安装完成，目标目录: ${DEST_DIR}"
if [[ "${LINK}" -eq 1 ]]; then
  echo "当前为软链接安装模式，仓库内代码变更会自动生效。"
fi
echo "请重启 Codex 以加载新技能。"
