# AGENTS

## 项目定位
- 本仓库用于沉淀可复用的 Prompt Skill（提示技能）模板，重点是不同思维模型在 Codex 协作中的可切换实践。

## 当前结构认知
- `prompt-skills/base.md`：通用执行约束。
- `prompt-skills/divergent.md`：发散创意模式。
- `prompt-skills/logical.md`：逻辑推理模式。
- `prompt-skills/critic.md`：批判评估模式。
- `scripts/use_skill.sh`：按模式输出组合 Prompt 的切换入口。
- `skills/thinking-divergent/SKILL.md`：Codex 可安装的发散创意技能。
- `skills/thinking-logical/SKILL.md`：Codex 可安装的逻辑推理技能。
- `skills/thinking-critic/SKILL.md`：Codex 可安装的批判评估技能。
- `scripts/install_local_skills.sh`：将本地技能安装到 `~/.codex/skills` 的入口脚本。

## 项目新认知记录
- `2026-03-13 13:09:07`：项目从空仓库扩展为“思维模型 Prompt Skill 工具包”，支持 `divergent`、`logical`、`critic` 三种可切换模式，并提供脚本化拼装入口。
- `2026-03-13 13:23:09`：新增 3 个标准 Codex Skill（`thinking-divergent`、`thinking-logical`、`thinking-critic`），并完成本地安装与目录级验证。
