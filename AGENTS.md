# AGENTS

## 项目定位
- 本仓库用于沉淀可复用的 Prompt Skill（提示技能）模板，重点是不同思维模型在 Codex 协作中的可切换实践。

## 当前结构认知
- `prompt-skills/base.md`：通用执行约束。
- `prompt-skills/divergent.md`：发散创意模式。
- `prompt-skills/logical.md`：逻辑推理模式。
- `prompt-skills/critic.md`：批判评估模式。
- `scripts/use_skill.sh`：按模式输出组合 Prompt 的切换入口。
- `scripts/divergent_session.sh`：发散模式会话管理包装脚本，统一入口支持 `new/list/show/tree/switch/select/refine/save/branch/apply`。
- `scripts/start_divergent_ui.sh`：发散模式可视化 UI 启动脚本（本地源码优先，安装目录回退）。
- `scripts/ensure_divergent_ui.sh`：发散模式 UI 自动保活脚本，支持自动启动、状态检查、热更新重启。
- `skills/thinking-divergent/SKILL.md`：Codex 可安装的发散创意技能。
- `skills/thinking-divergent/scripts/divergent_session.py`：发散模式多版本生成引擎，支持分支生成、树结构、批量落地与切换。
- `skills/thinking-divergent/scripts/divergent_ui_server.py`：发散模式 UI 服务端，提供 API 与静态资源托管。
- `skills/thinking-divergent/scripts/ensure_divergent_ui.sh`：安装目录可直接调用的 UI 自动守护脚本。
- `skills/thinking-divergent/assets/divergent-ui/*`：树图界面前端资源（`index.html`、`styles.css`、`app.js`）。
- `skills/thinking-logical/SKILL.md`：Codex 可安装的逻辑推理技能。
- `skills/thinking-critic/SKILL.md`：Codex 可安装的批判评估技能。
- `scripts/install_local_skills.sh`：将本地技能安装到 `~/.codex/skills` 的入口脚本。

## 项目新认知记录
- `2026-03-13 13:09:07`：项目从空仓库扩展为“思维模型 Prompt Skill 工具包”，支持 `divergent`、`logical`、`critic` 三种可切换模式，并提供脚本化拼装入口。
- `2026-03-13 13:23:09`：新增 3 个标准 Codex Skill（`thinking-divergent`、`thinking-logical`、`thinking-critic`），并完成本地安装与目录级验证。
- `2026-03-20 14:43:18`：为 `thinking-divergent` 增加会话化能力，支持自动多方案保存、激活方案切换、单方案精修与批量落库。
- `2026-03-20 15:22:23`：`thinking-divergent` 升级为多版本生成引擎，新增 `tree/select/branch/apply`，实现多选版本批量落地与树关系追溯。
- `2026-03-20 16:19:00`：新增 Divergent 可视化 MVP（`divergent_ui_server.py` + 树图前端），支持节点切换、多选落地、分支扩展与会话可视化操作。
- `2026-03-20 21:30:16`：新增 UI 自动保活与热更新机制（`ensure_divergent_ui.sh`），并在 `use_skill.sh` 的 `divergent` 模式默认自动触发；安装脚本新增 `--link` 软链模式支持变更自动生效。
- `2026-03-20 22:11:08`：修复发散分支追溯问题，分支 ID 改为层级命名（如 `V1-1`、`V1-1-1`），并在 `branch` 时自动写入 `BRANCH_PLAN.md` 防止“仅复制无新内容”；`divergent_session.py` 调用时默认自动尝试拉起 UI。
