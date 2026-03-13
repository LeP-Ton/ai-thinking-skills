# Agent 文档索引

## 当前变更文档
`workflow/20260313132309-install-codex-thinking-skills.md` - 将三种思维模型封装为标准 Codex Skill，并完成本地安装验证。
`workflow/20260313130907-thinking-model-skills.md` - 新增可切换思维模型 Prompt Skills（divergent/logical/critic）与脚本入口。

## 读取场景
- 需要快速了解最近一次代码改动与设计取舍时，优先读取“当前变更文档”。
- 需要追溯历史变更时，按 `workflow` 目录时间前缀倒序查阅。

## 关键记忆
- 仓库已内置三种思维模型：`divergent`、`logical`、`critic`。
- 使用 `scripts/use_skill.sh <mode> [task]` 可以快速拼装可执行 Prompt。
- 使用 `scripts/install_local_skills.sh` 可将本地 skill 安装到 `~/.codex/skills`。
- 安装后可在对话中显式调用：`$thinking-divergent`、`$thinking-logical`、`$thinking-critic`。
- 每次变更都必须同步更新本索引与 `AGENTS.md`。
