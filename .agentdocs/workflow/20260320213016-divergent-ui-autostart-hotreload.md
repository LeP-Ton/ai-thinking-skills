# thinking-divergent 自动启动 UI 与热更新能力

## 背景与目标
- 用户在 `light` 项目测试时，反馈每次都要手动执行 `python3 ... divergent_ui_server.py` 启动 UI，流程过重。
- 本次目标：
1. 使用发散模式时尽量自动启动 UI。
2. 技能代码改动后尽量自动跟随更新，减少重复安装与手动重启。

## 约束与原则
- 保持兼容现有 CLI 工作流，不破坏已有 `start_divergent_ui.sh`。
- 不引入第三方依赖，尽量用 Bash + 现有 Python 环境。
- 所有变更使用 `diff` 留痕。

## 阶段与 TODO
- [x] 新增 UI 守护脚本，支持 `ensure/status/stop/restart`。
- [x] 支持自动热更新：检测引擎与前端资源变化后自动重启。
- [x] 在 `use_skill.sh` 的 `divergent` 模式默认触发自动启动。
- [x] 安装脚本新增 `--link`，支持软链接安装实现变更自动生效。
- [x] 更新 SKILL 与 README 文档。
- [x] 补齐索引与项目认知。

## 关键风险
- 自动启动依赖端口可用；若端口被外部进程占用，会提示而不强杀。
- `use_skill.sh` 自动启动仅覆盖脚本切换入口；在对话触发技能时需遵循 `SKILL.md` 的 ensure 规范。

## 当前进展
- 已新增自动守护脚本：`scripts/ensure_divergent_ui.sh` 与安装目录同名脚本。
- 已验证 `ensure` 可自动启动，且在资源变更后会自动重启加载新版本。
- 已验证 `install_local_skills.sh --force --link` 可把 `~/.codex/skills/*` 切换为软链接，支持改动自动生效。

## 代码变更
- skills/thinking-divergent/scripts/ensure_divergent_ui.sh
```diff
diff --git a/skills/thinking-divergent/scripts/ensure_divergent_ui.sh b/skills/thinking-divergent/scripts/ensure_divergent_ui.sh
new file mode 100755
index 0000000..cde5eb4
--- /dev/null
+++ b/skills/thinking-divergent/scripts/ensure_divergent_ui.sh
@@ -0,0 +1,283 @@
+#!/usr/bin/env bash
+set -euo pipefail
+
+# Divergent UI 自动守护脚本。
+# 能力：
+# 1. ensure: 服务不存在则后台启动。
+# 2. 热更新：检测 UI/引擎文件变更后自动重启加载最新版本。
+# 3. status/stop/restart: 便于在任意项目里管理服务生命周期。
+
+CODEX_HOME_DIR="${CODEX_HOME:-$HOME/.codex}"
+DEFAULT_STORE_DIR="${CODEX_HOME_DIR}/skills-data/thinking-divergent/sessions"
+DEFAULT_WORKSPACE_DIR="${PWD}"
+DEFAULT_HOST="127.0.0.1"
+DEFAULT_PORT="8765"
+
+ACTION="ensure"
+HOST="${DEFAULT_HOST}"
+PORT="${DEFAULT_PORT}"
+STORE_DIR="${DEFAULT_STORE_DIR}"
+WORKSPACE_DIR="${DEFAULT_WORKSPACE_DIR}"
+PYTHON_BIN="${PYTHON_BIN:-python3}"
+
+SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
+SERVER_SCRIPT="${SCRIPT_DIR}/divergent_ui_server.py"
+ENGINE_SCRIPT="${SCRIPT_DIR}/divergent_session.py"
+ASSET_DIR="$(cd "${SCRIPT_DIR}/../assets/divergent-ui" && pwd)"
+
+if [[ ! -f "${SERVER_SCRIPT}" ]]; then
+  echo "错误: 未找到 UI 服务脚本: ${SERVER_SCRIPT}" >&2
+  exit 1
+fi
+
+RUNTIME_ROOT_CANDIDATE="${CODEX_HOME_DIR}/skills-data/thinking-divergent/ui-runtime"
+if mkdir -p "${RUNTIME_ROOT_CANDIDATE}" >/dev/null 2>&1; then
+  RUNTIME_ROOT="${RUNTIME_ROOT_CANDIDATE}"
+else
+  RUNTIME_ROOT="/tmp/dv-ui-runtime-${USER:-user}"
+  mkdir -p "${RUNTIME_ROOT}"
+fi
+
+HOST_TAG=""
+STATE_PREFIX=""
+PID_FILE=""
+HASH_FILE=""
+CFG_FILE=""
+LOG_FILE=""
+
+print_usage() {
+  cat <<'EOF'
+用法:
+  ensure_divergent_ui.sh [ensure|restart|stop|status] [options]
+
+动作:
+  ensure   确保服务可用（默认）
+  restart  强制重启服务
+  stop     停止服务
+  status   查看服务状态
+
+选项:
+  --host <host>                 监听地址，默认 127.0.0.1
+  --port <port>                 监听端口，默认 8765
+  --store-dir <dir>             会话目录，默认 ~/.codex/skills-data/thinking-divergent/sessions
+  --workspace-dir <dir>         工作目录，默认当前目录
+  --python-bin <python>         Python 命令，默认 python3
+EOF
+}
+
+read_pid() {
+  if [[ -f "${PID_FILE}" ]]; then
+    tr -d '[:space:]' < "${PID_FILE}"
+  fi
+}
+
+is_pid_alive() {
+  local pid="$1"
+  if [[ -z "${pid}" ]]; then
+    return 1
+  fi
+  kill -0 "${pid}" >/dev/null 2>&1
+}
+
+is_healthy() {
+  curl -fsS --max-time 1 "http://${HOST}:${PORT}/api/health" >/dev/null 2>&1
+}
+
+compute_runtime_hash() {
+  "${PYTHON_BIN}" - "${SERVER_SCRIPT}" "${ENGINE_SCRIPT}" "${ASSET_DIR}" <<'PY'
+import hashlib
+import pathlib
+import sys
+
+server = pathlib.Path(sys.argv[1])
+engine = pathlib.Path(sys.argv[2])
+asset_dir = pathlib.Path(sys.argv[3])
+
+files = [server, engine]
+if asset_dir.exists():
+    files.extend(sorted([p for p in asset_dir.rglob("*") if p.is_file()], key=lambda x: str(x)))
+
+h = hashlib.sha256()
+for path in files:
+    h.update(str(path).encode("utf-8"))
+    h.update(b"\0")
+    h.update(path.read_bytes())
+    h.update(b"\0")
+
+print(h.hexdigest())
+PY
+}
+
+write_state() {
+  local hash="$1"
+  cat > "${CFG_FILE}" <<EOF
+HOST=${HOST}
+PORT=${PORT}
+STORE_DIR=${STORE_DIR}
+WORKSPACE_DIR=${WORKSPACE_DIR}
+SERVER_SCRIPT=${SERVER_SCRIPT}
+EOF
+  echo "${hash}" > "${HASH_FILE}"
+}
+
+cleanup_state() {
+  rm -f "${PID_FILE}" "${HASH_FILE}" "${CFG_FILE}"
+}
+
+refresh_state_paths() {
+  HOST_TAG="$(echo "${HOST}" | tr '.:' '__')"
+  STATE_PREFIX="${RUNTIME_ROOT}/${HOST_TAG}_${PORT}"
+  PID_FILE="${STATE_PREFIX}.pid"
+  HASH_FILE="${STATE_PREFIX}.hash"
+  CFG_FILE="${STATE_PREFIX}.cfg"
+  LOG_FILE="${STATE_PREFIX}.log"
+}
+
+stop_server() {
+  local pid
+  pid="$(read_pid || true)"
+  if ! is_pid_alive "${pid}"; then
+    cleanup_state
+    echo "Divergent UI 未运行，无需停止" >&2
+    return 0
+  fi
+
+  kill "${pid}" >/dev/null 2>&1 || true
+  sleep 0.4
+  if is_pid_alive "${pid}"; then
+    kill -9 "${pid}" >/dev/null 2>&1 || true
+  fi
+  cleanup_state
+  echo "Divergent UI 已停止 (pid=${pid})" >&2
+}
+
+start_server() {
+  local hash="$1"
+  mkdir -p "${STORE_DIR}" "${WORKSPACE_DIR}"
+
+  nohup "${PYTHON_BIN}" "${SERVER_SCRIPT}" \
+    --host "${HOST}" \
+    --port "${PORT}" \
+    --store-dir "${STORE_DIR}" \
+    --workspace-dir "${WORKSPACE_DIR}" \
+    >> "${LOG_FILE}" 2>&1 &
+
+  local pid="$!"
+  echo "${pid}" > "${PID_FILE}"
+  sleep 0.8
+
+  if ! is_healthy; then
+    echo "错误: Divergent UI 启动失败，请查看日志 ${LOG_FILE}" >&2
+    tail -n 20 "${LOG_FILE}" >&2 || true
+    cleanup_state
+    return 1
+  fi
+
+  write_state "${hash}"
+  echo "Divergent UI 已启动: http://${HOST}:${PORT} (pid=${pid})" >&2
+}
+
+ensure_server() {
+  local current_hash cached_hash cached_cfg pid
+  current_hash="$(compute_runtime_hash)"
+  cached_hash="$(cat "${HASH_FILE}" 2>/dev/null || true)"
+  cached_cfg="$(cat "${CFG_FILE}" 2>/dev/null || true)"
+  pid="$(read_pid || true)"
+
+  local target_cfg
+  target_cfg="$(cat <<EOF
+HOST=${HOST}
+PORT=${PORT}
+STORE_DIR=${STORE_DIR}
+WORKSPACE_DIR=${WORKSPACE_DIR}
+SERVER_SCRIPT=${SERVER_SCRIPT}
+EOF
+)"
+
+  if is_healthy; then
+    if [[ "${current_hash}" != "${cached_hash}" || "${target_cfg}" != "${cached_cfg}" ]]; then
+      # 已启动但配置或代码有变化，自动重启热更新。
+      if is_pid_alive "${pid}"; then
+        stop_server
+        start_server "${current_hash}"
+      else
+        # 端口上存在外部服务（非本脚本托管），仅提示不强杀。
+        echo "Divergent UI 已运行，但不受当前脚本管理；如需热更新请先手动释放端口 ${PORT}" >&2
+      fi
+    else
+      echo "Divergent UI 已在运行: http://${HOST}:${PORT}" >&2
+    fi
+    return 0
+  fi
+
+  if is_pid_alive "${pid}"; then
+    stop_server
+  fi
+  start_server "${current_hash}"
+}
+
+while [[ $# -gt 0 ]]; do
+  case "$1" in
+    ensure|restart|stop|status)
+      ACTION="$1"
+      shift
+      ;;
+    --host)
+      HOST="${2:-}"
+      shift 2
+      ;;
+    --port)
+      PORT="${2:-}"
+      shift 2
+      ;;
+    --store-dir)
+      STORE_DIR="${2:-}"
+      shift 2
+      ;;
+    --workspace-dir)
+      WORKSPACE_DIR="${2:-}"
+      shift 2
+      ;;
+    --python-bin)
+      PYTHON_BIN="${2:-}"
+      shift 2
+      ;;
+    -h|--help)
+      print_usage
+      exit 0
+      ;;
+    *)
+      echo "错误: 不支持的参数 $1" >&2
+      print_usage
+      exit 1
+      ;;
+  esac
+done
+
+refresh_state_paths
+
+case "${ACTION}" in
+  ensure)
+    ensure_server
+    ;;
+  restart)
+    stop_server || true
+    start_server "$(compute_runtime_hash)"
+    ;;
+  stop)
+    stop_server
+    ;;
+  status)
+    if is_healthy; then
+      echo "Divergent UI 运行中: http://${HOST}:${PORT}" >&2
+      echo "日志: ${LOG_FILE}" >&2
+      exit 0
+    fi
+    echo "Divergent UI 未运行 (host=${HOST}, port=${PORT})" >&2
+    exit 1
+    ;;
+  *)
+    echo "错误: 未知动作 ${ACTION}" >&2
+    exit 1
+    ;;
+esac
```

- scripts/ensure_divergent_ui.sh
```diff
diff --git a/scripts/ensure_divergent_ui.sh b/scripts/ensure_divergent_ui.sh
new file mode 100755
index 0000000..17fac6d
--- /dev/null
+++ b/scripts/ensure_divergent_ui.sh
@@ -0,0 +1,19 @@
+#!/usr/bin/env bash
+set -euo pipefail
+
+ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
+LOCAL_TOOL="${ROOT_DIR}/skills/thinking-divergent/scripts/ensure_divergent_ui.sh"
+INSTALLED_TOOL="${CODEX_HOME:-$HOME/.codex}/skills/thinking-divergent/scripts/ensure_divergent_ui.sh"
+
+if [[ -f "${LOCAL_TOOL}" ]]; then
+  bash "${LOCAL_TOOL}" "$@"
+  exit 0
+fi
+
+if [[ -f "${INSTALLED_TOOL}" ]]; then
+  bash "${INSTALLED_TOOL}" "$@"
+  exit 0
+fi
+
+echo "错误: 未找到 ensure_divergent_ui.sh，请先安装 thinking-divergent skill" >&2
+exit 1
```

- scripts/use_skill.sh
```diff
diff --git a/scripts/use_skill.sh b/scripts/use_skill.sh
index 6e88c9a..c188d21 100755
--- a/scripts/use_skill.sh
+++ b/scripts/use_skill.sh
@@ -44,6 +44,22 @@ if [[ ! -f "${BASE_FILE}" || ! -f "${MODE_FILE}" ]]; then
   exit 1
 fi
 
+# 发散模式默认自动拉起 UI（可通过 AUTO_DIVERGENT_UI=0 关闭）。
+if [[ "${MODE}" == "divergent" && "${AUTO_DIVERGENT_UI:-1}" != "0" ]]; then
+  UI_HOST="${DV_UI_HOST:-127.0.0.1}"
+  UI_PORT="${DV_UI_PORT:-8765}"
+  UI_STORE_DIR="${DV_UI_STORE_DIR:-${HOME}/.codex/skills-data/thinking-divergent/sessions}"
+  UI_WORKSPACE_DIR="${DV_UI_WORKSPACE_DIR:-${PWD}}"
+
+  if ! "${ROOT_DIR}/scripts/ensure_divergent_ui.sh" ensure \
+      --host "${UI_HOST}" \
+      --port "${UI_PORT}" \
+      --store-dir "${UI_STORE_DIR}" \
+      --workspace-dir "${UI_WORKSPACE_DIR}" >/dev/null; then
+    echo "警告: 发散 UI 自动启动失败，可手动执行 scripts/ensure_divergent_ui.sh" >&2
+  fi
+fi
+
 # 输出组合后的 prompt，便于直接复制到 Codex。
 cat "${BASE_FILE}"
 echo
```

- scripts/install_local_skills.sh
```diff
diff --git a/scripts/install_local_skills.sh b/scripts/install_local_skills.sh
index 37aeec8..ee6e38d 100755
--- a/scripts/install_local_skills.sh
+++ b/scripts/install_local_skills.sh
@@ -6,9 +6,40 @@ SRC_DIR="${ROOT_DIR}/skills"
 DEST_DIR="${CODEX_HOME:-$HOME/.codex}/skills"
 
 FORCE=0
-if [[ "${1:-}" == "--force" ]]; then
-  FORCE=1
-fi
+LINK=0
+
+print_usage() {
+  cat <<'EOF'
+用法:
+  ./scripts/install_local_skills.sh [--force] [--link]
+
+参数:
+  --force  如果目标已存在则先删除再安装
+  --link   使用软链接安装（推荐开发态），改动可实时生效
+EOF
+}
+
+while [[ $# -gt 0 ]]; do
+  case "$1" in
+    --force)
+      FORCE=1
+      shift
+      ;;
+    --link)
+      LINK=1
+      shift
+      ;;
+    -h|--help)
+      print_usage
+      exit 0
+      ;;
+    *)
+      echo "错误: 不支持的参数 $1" >&2
+      print_usage
+      exit 1
+      ;;
+  esac
+done
 
 if [[ ! -d "${SRC_DIR}" ]]; then
   echo "错误: 未找到 skills 目录: ${SRC_DIR}" >&2
@@ -27,17 +58,32 @@ install_one() {
     exit 1
   fi
 
-  if [[ -d "${dest_path}" ]]; then
+  if [[ -e "${dest_path}" || -L "${dest_path}" ]]; then
     if [[ "${FORCE}" -eq 1 ]]; then
       rm -rf "${dest_path}"
-      cp -R "${src_path}" "${dest_path}"
-      echo "已覆盖安装: ${skill_name}"
     else
       echo "已跳过(已存在): ${skill_name}，如需覆盖请加 --force"
+      if [[ "${LINK}" -eq 1 ]]; then
+        echo "提示: 当前目标已存在，若要切换为软链接安装请使用 --force --link"
+      fi
+      return 0
+    fi
+  fi
+
+  if [[ "${LINK}" -eq 1 ]]; then
+    ln -s "${src_path}" "${dest_path}"
+    if [[ "${FORCE}" -eq 1 ]]; then
+      echo "已覆盖软链安装: ${skill_name} -> ${src_path}"
+    else
+      echo "已软链安装: ${skill_name} -> ${src_path}"
     fi
   else
     cp -R "${src_path}" "${dest_path}"
-    echo "已安装: ${skill_name}"
+    if [[ "${FORCE}" -eq 1 ]]; then
+      echo "已覆盖安装: ${skill_name}"
+    else
+      echo "已安装: ${skill_name}"
+    fi
   fi
 }
 
@@ -46,4 +92,7 @@ install_one "thinking-logical"
 install_one "thinking-critic"
 
 echo "安装完成，目标目录: ${DEST_DIR}"
+if [[ "${LINK}" -eq 1 ]]; then
+  echo "当前为软链接安装模式，仓库内代码变更会自动生效。"
+fi
 echo "请重启 Codex 以加载新技能。"
```

- skills/thinking-divergent/SKILL.md
```diff
diff --git a/skills/thinking-divergent/SKILL.md b/skills/thinking-divergent/SKILL.md
index 130ad35..34d22d1 100644
--- a/skills/thinking-divergent/SKILL.md
+++ b/skills/thinking-divergent/SKILL.md
@@ -1,25 +1,106 @@
 ---
 name: thinking-divergent
-description: 发散创意思维模型技能。用于用户要求头脑风暴、创意探索、跨领域联想、生成多候选方案时触发。关键词包括发散、脑暴、创意、多方案、备选方向。
+description: 发散创意思维模型技能。用于用户要求头脑风暴、创意探索、跨领域联想、直接生成多个落地版本并可切换追溯时触发。关键词包括发散、脑暴、多版本、批量落地、树形切换、版本追溯。
 ---
 
-# 发散创意执行规范
-
-1. 先重述问题与约束，避免偏题。
-2. 至少提出 5 个候选方案，先发散后收敛。
-3. 强制覆盖不同成本象限：
-- 至少 2 个低成本快速试点方案。
-- 至少 2 个高壁垒中长期方案。
-4. 每个方案必须包含：
-- 核心想法
-- 价值收益
-- 实施成本
-- 主要风险
-- 最小验证实验
-5. 最后给出 Top 2 推荐，并说明取舍理由。
-
-# 输出结构
-- 目标与约束
-- 方案清单（>=5）
-- 对比结论
-- 推荐试点步骤
+# 多版本生成规范
+
+1. 对新问题，不只输出候选思路，必须生成多个“可落地版本”（默认 >= 3）。
+2. 每个版本必须具备：
+- `id`（如 `V1`）
+- `parent_id`（用于树关系）
+- 标题与摘要
+- 实施路径
+- 产物文件（artifacts，至少 1 个）
+3. 版本生成后，必须保存到会话，并允许多选批量落地。
+4. 用户指定“切换到某版本”时，先切换 `active_version_id`，再落地该版本。
+5. 输出始终包含可追溯信息：`session_id`、`active_version_id`、`selected_version_ids`。
+
+# 会话工具
+
+工具脚本路径（安装后）：
+`$CODEX_HOME/skills/thinking-divergent/scripts/divergent_session.py`
+
+仓库开发态可用包装脚本：
+`./scripts/divergent_session.sh`
+
+核心命令：
+```bash
+./scripts/divergent_session.sh new --question "要解决的问题" --count 5
+./scripts/divergent_session.sh save --session-id dv_20260320110000 --versions-file /tmp/versions.json
+./scripts/divergent_session.sh select --session-id dv_20260320110000 --version-ids V1,V3
+./scripts/divergent_session.sh select --session-id dv_20260320110000 --clear
+./scripts/divergent_session.sh apply --session-id dv_20260320110000 --workspace-dir /path/to/work --mode multi
+./scripts/divergent_session.sh tree --session-id dv_20260320110000
+./scripts/divergent_session.sh switch --session-id dv_20260320110000 --version-id V3 --workspace-dir /path/to/work
+```
+
+分支生成（从某版本继续发散）：
+```bash
+./scripts/divergent_session.sh branch \
+  --session-id dv_20260320110000 \
+  --from-version-id V2 \
+  --count 3 \
+  --title-prefix "V2-分支-" \
+  --copy-artifacts
+```
+
+# 可视化 UI（MVP）
+
+自动启动（推荐）：
+```bash
+bash "$CODEX_HOME/skills/thinking-divergent/scripts/ensure_divergent_ui.sh" ensure \
+  --host "${DV_UI_HOST:-127.0.0.1}" \
+  --port "${DV_UI_PORT:-8765}" \
+  --store-dir "${DV_UI_STORE_DIR:-$HOME/.codex/skills-data/thinking-divergent/sessions}" \
+  --workspace-dir "${DV_UI_WORKSPACE_DIR:-$PWD}"
+```
+
+说明：
+1. 每次触发 `thinking-divergent` 时，先执行一次 `ensure`。
+2. 若 UI 未运行，会自动后台启动。
+3. 若引擎脚本或前端资源有变更，会自动重启并加载最新版本（热更新）。
+4. 可用 `status/stop/restart` 管理服务生命周期。
+
+仓库开发态启动：
+```bash
+./scripts/start_divergent_ui.sh --host 127.0.0.1 --port 8765 --workspace-dir /path/to/work
+```
+
+安装后启动：
+```bash
+python3 "$CODEX_HOME/skills/thinking-divergent/scripts/divergent_ui_server.py" \
+  --host 127.0.0.1 \
+  --port 8765 \
+  --workspace-dir /path/to/work
+```
+
+浏览器访问：`http://127.0.0.1:8765`
+
+交互约定：
+1. 普通点击树节点：切换 `active_version_id`（可选自动落地 active）。
+2. 开启“选择模式”后点击节点：加入/移出 `selected_version_ids`。
+3. 点击“落地已选版本”：触发 `apply --mode multi`。
+4. 点击“落地激活版本”：触发 `apply --mode active`。
+5. 点击“从激活版本继续发散”：触发 `branch` 并挂到当前激活节点下。
+
+API 路由（MVP）：
+- `GET /api/health`：服务健康检查
+- `GET /api/config`：默认目录配置
+- `GET /api/list`：会话列表
+- `GET /api/tree`：版本树数据
+- `GET /api/show`：版本详情
+- `POST /api/new`：新建会话
+- `POST /api/switch`：切换激活版本（可带工作目录自动落地）
+- `POST /api/select`：更新多选版本集合（支持清空）
+- `POST /api/refine`：保存版本详情
+- `POST /api/branch`：从父版本继续发散
+- `POST /api/apply`：落地（multi/active）
+
+# 强制输出结构
+- `session_id`
+- `active_version_id`
+- `selected_version_ids`
+- `tree.nodes`
+- `tree.edges`
+- 已落地版本路径（multi 或 active）
```

- prompt-skills/README.md
```diff
diff --git a/prompt-skills/README.md b/prompt-skills/README.md
index 28278e2..9ff3083 100644
--- a/prompt-skills/README.md
+++ b/prompt-skills/README.md
@@ -20,11 +20,40 @@ chmod +x ./scripts/install_local_skills.sh
 ./scripts/install_local_skills.sh
 ```
 
+开发态建议使用软链接安装（改动自动生效）：
+```bash
+./scripts/install_local_skills.sh --force --link
+```
+
 安装后（重启 Codex 生效）可在对话中显式调用：
 - `$thinking-divergent`：例如“用发散模式给我 8 个增长点子”。
 - `$thinking-logical`：例如“用逻辑推理模式定位慢查询根因”。
 - `$thinking-critic`：例如“用批判评估模式审查这次发布方案”。
 
+`$thinking-divergent` 还支持会话管理（多方案保存与切换）：
+```bash
+./scripts/divergent_session.sh new --question "我要解决的核心问题" --count 5
+./scripts/divergent_session.sh save --session-id dv_20260320110000 --versions-file /tmp/versions.json
+./scripts/divergent_session.sh select --session-id dv_20260320110000 --version-ids V1,V3
+./scripts/divergent_session.sh select --session-id dv_20260320110000 --clear
+./scripts/divergent_session.sh apply --session-id dv_20260320110000 --workspace-dir /path/to/work --mode multi
+./scripts/divergent_session.sh tree --session-id dv_20260320110000
+./scripts/divergent_session.sh switch --session-id dv_20260320110000 --version-id V3 --workspace-dir /path/to/work
+```
+
+可视化 MVP（树图界面 + 节点切换 + 多选落地）：
+```bash
+./scripts/start_divergent_ui.sh --host 127.0.0.1 --port 8765 --workspace-dir /path/to/work
+```
+浏览器访问 `http://127.0.0.1:8765`，默认点击节点切换激活版本，开启“选择模式”后可多选并批量落地。
+
+自动启动 + 自动热更新（推荐）：
+```bash
+./scripts/ensure_divergent_ui.sh ensure --workspace-dir "$(pwd)"
+```
+- 若 UI 未启动：自动后台启动。
+- 若你修改了引擎或前端文件：再次执行 `ensure` 会自动重启到最新版本。
+
 ## 手动拼装方式
 1. 固定加载 `base.md` 作为通用行为约束。
 2. 按任务类型追加一个模式文件。
```

- prompt-skills/divergent.md
```diff
diff --git a/prompt-skills/divergent.md b/prompt-skills/divergent.md
index a506c54..d099306 100644
--- a/prompt-skills/divergent.md
+++ b/prompt-skills/divergent.md
@@ -8,9 +8,14 @@
 2. 强制跨象限：至少覆盖“低成本/高收益”“高成本/高壁垒”两种方向。
 3. 鼓励反直觉选项：至少包含一个逆常规方案。
 4. 每个方案包含价值、代价、验证方式。
+5. 多版本落地：默认生成多个可执行版本（而非仅讨论），支持多选后批量落地。
+6. 树形追溯：版本必须带父子关系，可导出树结构并按节点切换版本。
+7. 可视化优先：在可用时优先通过树图界面执行“节点切换 + 多选落地”。
+8. 自动化优先：进入该模式时先执行 `ensure_divergent_ui.sh ensure`，确保 UI 自动启动并跟随代码变更热更新。
 
 ## 输出模板
 1. 问题重述（1-2句）
-2. 方案清单（至少5项）
-3. 方案对比表（价值/成本/风险/验证）
-4. 推荐优先级（Top 2）与试点步骤
+2. 多版本设计（至少3个，每个含 `id`、`parent_id`、产物说明）
+3. 已落地清单（默认落地全部选中版本）
+4. 树结构（`nodes`/`edges`）
+5. 当前会话标识（`session_id`）与激活版本（`active_version_id`）
```

- AGENTS.md
```diff
diff --git a/AGENTS.md b/AGENTS.md
index d25005f..da24e5e 100644
--- a/AGENTS.md
+++ b/AGENTS.md
@@ -9,7 +9,14 @@
 - `prompt-skills/logical.md`：逻辑推理模式。
 - `prompt-skills/critic.md`：批判评估模式。
 - `scripts/use_skill.sh`：按模式输出组合 Prompt 的切换入口。
+- `scripts/divergent_session.sh`：发散模式会话管理包装脚本，统一入口支持 `new/list/show/tree/switch/select/refine/save/branch/apply`。
+- `scripts/start_divergent_ui.sh`：发散模式可视化 UI 启动脚本（本地源码优先，安装目录回退）。
+- `scripts/ensure_divergent_ui.sh`：发散模式 UI 自动保活脚本，支持自动启动、状态检查、热更新重启。
 - `skills/thinking-divergent/SKILL.md`：Codex 可安装的发散创意技能。
+- `skills/thinking-divergent/scripts/divergent_session.py`：发散模式多版本生成引擎，支持分支生成、树结构、批量落地与切换。
+- `skills/thinking-divergent/scripts/divergent_ui_server.py`：发散模式 UI 服务端，提供 API 与静态资源托管。
+- `skills/thinking-divergent/scripts/ensure_divergent_ui.sh`：安装目录可直接调用的 UI 自动守护脚本。
+- `skills/thinking-divergent/assets/divergent-ui/*`：树图界面前端资源（`index.html`、`styles.css`、`app.js`）。
 - `skills/thinking-logical/SKILL.md`：Codex 可安装的逻辑推理技能。
 - `skills/thinking-critic/SKILL.md`：Codex 可安装的批判评估技能。
 - `scripts/install_local_skills.sh`：将本地技能安装到 `~/.codex/skills` 的入口脚本。
@@ -17,3 +24,7 @@
 ## 项目新认知记录
 - `2026-03-13 13:09:07`：项目从空仓库扩展为“思维模型 Prompt Skill 工具包”，支持 `divergent`、`logical`、`critic` 三种可切换模式，并提供脚本化拼装入口。
 - `2026-03-13 13:23:09`：新增 3 个标准 Codex Skill（`thinking-divergent`、`thinking-logical`、`thinking-critic`），并完成本地安装与目录级验证。
+- `2026-03-20 14:43:18`：为 `thinking-divergent` 增加会话化能力，支持自动多方案保存、激活方案切换、单方案精修与批量落库。
+- `2026-03-20 15:22:23`：`thinking-divergent` 升级为多版本生成引擎，新增 `tree/select/branch/apply`，实现多选版本批量落地与树关系追溯。
+- `2026-03-20 16:19:00`：新增 Divergent 可视化 MVP（`divergent_ui_server.py` + 树图前端），支持节点切换、多选落地、分支扩展与会话可视化操作。
+- `2026-03-20 21:30:16`：新增 UI 自动保活与热更新机制（`ensure_divergent_ui.sh`），并在 `use_skill.sh` 的 `divergent` 模式默认自动触发；安装脚本新增 `--link` 软链模式支持变更自动生效。
```

- .agentdocs/index.md
```diff
diff --git a/.agentdocs/index.md b/.agentdocs/index.md
index 178eb41..1139308 100644
--- a/.agentdocs/index.md
+++ b/.agentdocs/index.md
@@ -1,6 +1,10 @@
 # Agent 文档索引
 
 ## 当前变更文档
+`workflow/20260320213016-divergent-ui-autostart-hotreload.md` - 增加发散模式 UI 自动启动与热更新机制，并新增软链安装模式实现变更自动生效。
+`workflow/20260320161847-divergent-ui-mvp.md` - 新增 Divergent 可视化 MVP（API + 树图界面 + 节点切换 + 多选落地），并补齐安装验证与交互回归。
+`workflow/20260320152423-divergent-multi-version-engine.md` - 将 thinking-divergent 升级为多版本生成引擎，支持树形关系、多选批量落地与版本切换。
+`workflow/20260320144318-divergent-session-persistence-and-switch.md` - 为 thinking-divergent 增加多方案会话持久化、方案切换与精修机制。
 `workflow/20260313132309-install-codex-thinking-skills.md` - 将三种思维模型封装为标准 Codex Skill，并完成本地安装验证。
 `workflow/20260313130907-thinking-model-skills.md` - 新增可切换思维模型 Prompt Skills（divergent/logical/critic）与脚本入口。
 
@@ -11,6 +15,16 @@
 ## 关键记忆
 - 仓库已内置三种思维模型：`divergent`、`logical`、`critic`。
 - 使用 `scripts/use_skill.sh <mode> [task]` 可以快速拼装可执行 Prompt。
+- `thinking-divergent` 已支持多版本引擎：`new/list/show/tree/switch/select/refine/save/branch/apply`。
+- 默认会话目录：`~/.codex/skills-data/thinking-divergent/sessions`。
+- 包装脚本：`scripts/divergent_session.sh`。
+- 可视化 MVP 启动脚本：`scripts/start_divergent_ui.sh`。
+- 自动保活脚本：`scripts/ensure_divergent_ui.sh`（支持 ensure/status/stop/restart）。
+- UI 服务入口：`skills/thinking-divergent/scripts/divergent_ui_server.py`。
+- 安装脚本支持 `--link` 软链模式，便于技能代码改动后自动生效。
+- 落地产物目录：
+- 多版本并行：`<workspace>/.divergent_versions/<session_id>/<version_id>/`
+- 激活版本切换：`<workspace>/.divergent_active/<session_id>/`
 - 使用 `scripts/install_local_skills.sh` 可将本地 skill 安装到 `~/.codex/skills`。
 - 安装后可在对话中显式调用：`$thinking-divergent`、`$thinking-logical`、`$thinking-critic`。
 - 每次变更都必须同步更新本索引与 `AGENTS.md`。
```

## 测试用例
### TC-001 ensure 自动启动
- 类型：功能测试
- 优先级：高
- 步骤：执行 `./scripts/ensure_divergent_ui.sh ensure --host 127.0.0.1 --port 8772 --store-dir /tmp/dv_sessions_auto --workspace-dir /tmp/dv_workspace_auto`
- 预期：输出 `Divergent UI 已启动`，`/api/health` 返回 `ok: true`
- 结果：通过

### TC-002 热更新自动重启
- 类型：回归测试
- 优先级：高
- 步骤：
1. 启动后记录 PID
2. 临时新增 `assets/divergent-ui/.hotreload_probe.tmp`
3. 再次执行 `ensure`
- 预期：PID 变化，表示自动重启加载新版本
- 结果：通过

### TC-003 use_skill 发散模式自动拉起 UI
- 类型：功能测试
- 优先级：中
- 步骤：执行 `DV_UI_PORT=8773 AUTO_DIVERGENT_UI=1 ./scripts/use_skill.sh divergent "自动启动验证"`
- 预期：脚本输出 prompt 的同时，UI 服务自动启动，可访问 `http://127.0.0.1:8773/api/health`
- 结果：通过

### TC-004 软链接安装自动生效
- 类型：安装验证
- 优先级：高
- 步骤：执行 `./scripts/install_local_skills.sh --force --link`，检查 `~/.codex/skills/thinking-divergent`
- 预期：目标为符号链接，指向仓库 `skills/thinking-divergent`
- 结果：通过
