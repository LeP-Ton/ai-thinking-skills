# Thinking Skills（思维技能）使用说明

本目录提供可切换的 Prompt Skill（提示技能）模板，用于让 Codex 在不同任务中偏向不同思维方式。

## 可用模式
- `divergent`：发散创意，强调多方案探索与创新。
- `logical`：逻辑推理，强调严密推理链与最小充分解。
- `critic`：批判评估，强调风险识别与证据驱动评审。

## 快速切换
```bash
./scripts/use_skill.sh divergent "为知识库产品设计 3 个增长实验"
./scripts/use_skill.sh logical "分析接口响应变慢的根因并给出修复路径"
./scripts/use_skill.sh critic "评审这次重构方案是否可上线"
```

## 在 Codex 中安装并使用
```bash
chmod +x ./scripts/install_local_skills.sh
./scripts/install_local_skills.sh
```

开发态建议使用软链接安装（改动自动生效）：
```bash
./scripts/install_local_skills.sh --force --link
```

安装后（重启 Codex 生效）可在对话中显式调用：
- `$thinking-divergent`：例如“用发散模式给我 8 个增长点子”。
- `$thinking-logical`：例如“用逻辑推理模式定位慢查询根因”。
- `$thinking-critic`：例如“用批判评估模式审查这次发布方案”。

`$thinking-divergent` 还支持会话管理（多方案保存与切换）：
```bash
./scripts/divergent_session.sh new --question "我要解决的核心问题" --count 5
./scripts/divergent_session.sh save --session-id dv_20260320110000 --versions-file /tmp/versions.json
./scripts/divergent_session.sh select --session-id dv_20260320110000 --version-ids V1,V3
./scripts/divergent_session.sh select --session-id dv_20260320110000 --clear
./scripts/divergent_session.sh apply --session-id dv_20260320110000 --workspace-dir /path/to/work --mode multi
./scripts/divergent_session.sh tree --session-id dv_20260320110000
./scripts/divergent_session.sh switch --session-id dv_20260320110000 --version-id V3 --workspace-dir /path/to/work
```

可视化 MVP（树图界面 + 节点切换 + 多选落地）：
```bash
./scripts/start_divergent_ui.sh --host 127.0.0.1 --port 8765 --workspace-dir /path/to/work
```
浏览器访问 `http://127.0.0.1:8765`，默认点击节点切换激活版本，开启“选择模式”后可多选并批量落地。

自动启动 + 自动热更新（推荐）：
```bash
./scripts/ensure_divergent_ui.sh ensure --workspace-dir "$(pwd)"
```
- 若 UI 未启动：自动后台启动。
- 若你修改了引擎或前端文件：再次执行 `ensure` 会自动重启到最新版本。
- 从当前版本起，执行 `divergent_session.py` 相关命令时也会自动尝试拉起 UI。

## 手动拼装方式
1. 固定加载 `base.md` 作为通用行为约束。
2. 按任务类型追加一个模式文件。
3. 将你的任务描述追加到末尾，作为当前上下文输入。

## 选择建议
- 需求不明确或要探索新方向时，用 `divergent`。
- 需要做工程决策或定位问题时，用 `logical`。
- 需要评审质量、控制风险时，用 `critic`。
