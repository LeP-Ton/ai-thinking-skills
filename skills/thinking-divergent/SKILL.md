---
name: thinking-divergent
description: 发散创意思维模型技能。用于用户要求头脑风暴、创意探索、跨领域联想、直接生成多个落地版本并可切换追溯时触发。关键词包括发散、脑暴、多版本、批量落地、树形切换、版本追溯。
---

# 多版本生成规范

1. 对新问题，不只输出候选思路，必须生成多个“可落地版本”（默认 >= 3）。
2. 每个版本必须具备：
- `id`（如 `V1`）
- `parent_id`（用于树关系）
- 标题与摘要
- 实施路径
- 产物文件（artifacts，至少 1 个）
3. 版本生成后，必须保存到会话，并允许多选批量落地。
4. 用户指定“切换到某版本”时，先切换 `active_version_id`，再落地该版本。
5. 分支命名必须可追溯：父为 `V1` 时，子版本按 `V1-1`、`V1-2` 递增；再分支则为 `V1-1-1`。
6. 输出始终包含可追溯信息：`session_id`、`active_version_id`、`selected_version_ids`。

# 会话工具

工具脚本路径（安装后）：
`$CODEX_HOME/skills/thinking-divergent/scripts/divergent_session.py`

仓库开发态可用包装脚本：
`./scripts/divergent_session.sh`

核心命令：
```bash
./scripts/divergent_session.sh new --question "要解决的问题" --count 5
./scripts/divergent_session.sh save --session-id dv_20260320110000 --versions-file /tmp/versions.json
./scripts/divergent_session.sh select --session-id dv_20260320110000 --version-ids V1,V3
./scripts/divergent_session.sh select --session-id dv_20260320110000 --clear
./scripts/divergent_session.sh apply --session-id dv_20260320110000 --workspace-dir /path/to/work --mode multi
./scripts/divergent_session.sh tree --session-id dv_20260320110000
./scripts/divergent_session.sh switch --session-id dv_20260320110000 --version-id V3 --workspace-dir /path/to/work
```

分支生成（从某版本继续发散）：
```bash
./scripts/divergent_session.sh branch \
  --session-id dv_20260320110000 \
  --from-version-id V2 \
  --count 3 \
  --title-prefix "V2-分支-" \
  --copy-artifacts
```

# 可视化 UI（MVP）

自动启动（推荐）：
```bash
bash "$CODEX_HOME/skills/thinking-divergent/scripts/ensure_divergent_ui.sh" ensure \
  --host "${DV_UI_HOST:-127.0.0.1}" \
  --port "${DV_UI_PORT:-8765}" \
  --store-dir "${DV_UI_STORE_DIR:-$HOME/.codex/skills-data/thinking-divergent/sessions}" \
  --workspace-dir "${DV_UI_WORKSPACE_DIR:-$PWD}"
```

说明：
1. 每次触发 `thinking-divergent` 时，先执行一次 `ensure`。
2. 若 UI 未运行，会自动后台启动。
3. 若引擎脚本或前端资源有变更，会自动重启并加载最新版本（热更新）。
4. 可用 `status/stop/restart` 管理服务生命周期。
5. 从本版本开始，直接调用 `divergent_session.py` 也会自动尝试 `ensure`，不必手工先起 UI。

仓库开发态启动：
```bash
./scripts/start_divergent_ui.sh --host 127.0.0.1 --port 8765 --workspace-dir /path/to/work
```

安装后启动：
```bash
python3 "$CODEX_HOME/skills/thinking-divergent/scripts/divergent_ui_server.py" \
  --host 127.0.0.1 \
  --port 8765 \
  --workspace-dir /path/to/work
```

浏览器访问：`http://127.0.0.1:8765`

交互约定：
1. 普通点击树节点：切换 `active_version_id`（可选自动落地 active）。
2. 开启“选择模式”后点击节点：加入/移出 `selected_version_ids`。
3. 点击“落地已选版本”：触发 `apply --mode multi`。
4. 点击“落地激活版本”：触发 `apply --mode active`。
5. 点击“从激活版本继续发散”：触发 `branch` 并挂到当前激活节点下。

API 路由（MVP）：
- `GET /api/health`：服务健康检查
- `GET /api/config`：默认目录配置
- `GET /api/list`：会话列表
- `GET /api/tree`：版本树数据
- `GET /api/show`：版本详情
- `POST /api/new`：新建会话
- `POST /api/switch`：切换激活版本（可带工作目录自动落地）
- `POST /api/select`：更新多选版本集合（支持清空）
- `POST /api/refine`：保存版本详情
- `POST /api/branch`：从父版本继续发散
- `POST /api/apply`：落地（multi/active）

# 强制输出结构
- `session_id`
- `active_version_id`
- `selected_version_ids`
- `tree.nodes`
- `tree.edges`
- 已落地版本路径（multi 或 active）
