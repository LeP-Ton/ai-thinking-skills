# Agent 文档索引

## 当前变更文档
`workflow/20260320221108-divergent-branch-id-and-auto-ui.md` - 修复分支命名与续写内容问题（`V1-1` 层级 ID + 分支计划文件），并让引擎命令默认自动尝试拉起 UI。
`workflow/20260320213016-divergent-ui-autostart-hotreload.md` - 增加发散模式 UI 自动启动与热更新机制，并新增软链安装模式实现变更自动生效。
`workflow/20260320161847-divergent-ui-mvp.md` - 新增 Divergent 可视化 MVP（API + 树图界面 + 节点切换 + 多选落地），并补齐安装验证与交互回归。
`workflow/20260320152423-divergent-multi-version-engine.md` - 将 thinking-divergent 升级为多版本生成引擎，支持树形关系、多选批量落地与版本切换。
`workflow/20260320144318-divergent-session-persistence-and-switch.md` - 为 thinking-divergent 增加多方案会话持久化、方案切换与精修机制。
`workflow/20260313132309-install-codex-thinking-skills.md` - 将三种思维模型封装为标准 Codex Skill，并完成本地安装验证。
`workflow/20260313130907-thinking-model-skills.md` - 新增可切换思维模型 Prompt Skills（divergent/logical/critic）与脚本入口。

## 读取场景
- 需要快速了解最近一次代码改动与设计取舍时，优先读取“当前变更文档”。
- 需要追溯历史变更时，按 `workflow` 目录时间前缀倒序查阅。

## 关键记忆
- 仓库已内置三种思维模型：`divergent`、`logical`、`critic`。
- 使用 `scripts/use_skill.sh <mode> [task]` 可以快速拼装可执行 Prompt。
- `thinking-divergent` 已支持多版本引擎：`new/list/show/tree/switch/select/refine/save/branch/apply`。
- 默认会话目录：`~/.codex/skills-data/thinking-divergent/sessions`。
- 包装脚本：`scripts/divergent_session.sh`。
- 可视化 MVP 启动脚本：`scripts/start_divergent_ui.sh`。
- 自动保活脚本：`scripts/ensure_divergent_ui.sh`（支持 ensure/status/stop/restart）。
- UI 服务入口：`skills/thinking-divergent/scripts/divergent_ui_server.py`。
- 分支 ID 采用层级命名：如 `V1-1`、`V1-1-1`（不再默认续写为全局 `V4/V5`）。
- `branch` 会自动写入 `_branch/BRANCH_PLAN.md`，确保续写版本有新增内容锚点。
- 直接执行 `divergent_session.py` 也会默认尝试自动拉起 UI。
- 安装脚本支持 `--link` 软链模式，便于技能代码改动后自动生效。
- 落地产物目录：
- 多版本并行：`<workspace>/.divergent_versions/<session_id>/<version_id>/`
- 激活版本切换：`<workspace>/.divergent_active/<session_id>/`
- 使用 `scripts/install_local_skills.sh` 可将本地 skill 安装到 `~/.codex/skills`。
- 安装后可在对话中显式调用：`$thinking-divergent`、`$thinking-logical`、`$thinking-critic`。
- 每次变更都必须同步更新本索引与 `AGENTS.md`。
