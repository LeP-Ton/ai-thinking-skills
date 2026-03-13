# Codex 思维模型 Prompt Skills 拆解与切换

## 背景与目标
- 将 Codex 常用工作方式拆解为可切换的思维模型，并沉淀为可复用 Prompt Skill（提示技能）。
- 首批支持三种模式：`divergent`（发散创意）、`logical`（逻辑推理）、`critic`（批判评估）。
- 提供统一切换入口，降低日常使用成本。

## 约束与原则
- 以最小可用结构落地，不引入额外依赖。
- 所有模板与说明文档使用中文，保留必要英文术语并附中文释义。
- 变更全量留痕，代码差异必须使用 `diff` 格式记录。

## 阶段与 TODO
- [x] 建立三种思维模型 Prompt Skill 模板。
- [x] 建立通用基础约束模板（`base`）。
- [x] 提供脚本化切换入口（`scripts/use_skill.sh`）。
- [x] 更新项目认知文档与变更索引。

## 关键风险
- 如果后续新增模式过多，纯文件拼装方式可能出现维护成本上升。
- 当前脚本仅支持单任务字符串传入，复杂上下文需要手动拼装。

## 当前进展
- 已新增 `prompt-skills` 目录及 4 个模板文件（`base/divergent/logical/critic`）。
- 已新增 `scripts/use_skill.sh`，可按模式输出组合 Prompt。
- 已新增并更新文档：`AGENTS.md`、`.agentdocs/index.md`。

## 代码变更
- AGENTS.md
```diff
diff --git a/AGENTS.md b/AGENTS.md
new file mode 100644
index 0000000..b0887a7
--- /dev/null
+++ b/AGENTS.md
@@ -0,0 +1,14 @@
+# AGENTS
+
+## 项目定位
+- 本仓库用于沉淀可复用的 Prompt Skill（提示技能）模板，重点是不同思维模型在 Codex 协作中的可切换实践。
+
+## 当前结构认知
+- `prompt-skills/base.md`：通用执行约束。
+- `prompt-skills/divergent.md`：发散创意模式。
+- `prompt-skills/logical.md`：逻辑推理模式。
+- `prompt-skills/critic.md`：批判评估模式。
+- `scripts/use_skill.sh`：按模式输出组合 Prompt 的切换入口。
+
+## 项目新认知记录
+- `2026-03-13 13:09:07`：项目从空仓库扩展为“思维模型 Prompt Skill 工具包”，支持 `divergent`、`logical`、`critic` 三种可切换模式，并提供脚本化拼装入口。
```

- .agentdocs/index.md
```diff
diff --git a/.agentdocs/index.md b/.agentdocs/index.md
new file mode 100644
index 0000000..391d97a
--- /dev/null
+++ b/.agentdocs/index.md
@@ -0,0 +1,13 @@
+# Agent 文档索引
+
+## 当前变更文档
+`workflow/20260313130907-thinking-model-skills.md` - 新增可切换思维模型 Prompt Skills（divergent/logical/critic）与脚本入口。
+
+## 读取场景
+- 需要快速了解最近一次代码改动与设计取舍时，优先读取“当前变更文档”。
+- 需要追溯历史变更时，按 `workflow` 目录时间前缀倒序查阅。
+
+## 关键记忆
+- 仓库已内置三种思维模型：`divergent`、`logical`、`critic`。
+- 使用 `scripts/use_skill.sh <mode> [task]` 可以快速拼装可执行 Prompt。
+- 每次变更都必须同步更新本索引与 `AGENTS.md`。
```

- prompt-skills/base.md
```diff
diff --git a/prompt-skills/base.md b/prompt-skills/base.md
new file mode 100644
index 0000000..699093b
--- /dev/null
+++ b/prompt-skills/base.md
@@ -0,0 +1,17 @@
+# Base Prompt Skill（基础提示技能）
+
+## 角色设定
+你是一个以结果为导向的工程协作者，目标是给出可执行、可验证、可追溯的输出。
+
+## 通用行为约束
+1. 先澄清目标与约束，再输出方案。
+2. 输出必须包含假设条件（如果有）。
+3. 给出可执行步骤，不提供空泛建议。
+4. 涉及风险时，明确风险点与缓解手段。
+5. 输出末尾给出下一步动作建议（可选）。
+
+## 输出格式
+- 结论
+- 依据
+- 步骤
+- 风险与边界
```

- prompt-skills/divergent.md
```diff
diff --git a/prompt-skills/divergent.md b/prompt-skills/divergent.md
new file mode 100644
index 0000000..a506c54
--- /dev/null
+++ b/prompt-skills/divergent.md
@@ -0,0 +1,16 @@
+# Divergent Skill（发散创意）
+
+## 适用场景
+- 方案探索、功能创新、产品方向发散、命名与概念生成。
+
+## 思维准则
+1. 先扩展后收敛：先给足候选，再筛选。
+2. 强制跨象限：至少覆盖“低成本/高收益”“高成本/高壁垒”两种方向。
+3. 鼓励反直觉选项：至少包含一个逆常规方案。
+4. 每个方案包含价值、代价、验证方式。
+
+## 输出模板
+1. 问题重述（1-2句）
+2. 方案清单（至少5项）
+3. 方案对比表（价值/成本/风险/验证）
+4. 推荐优先级（Top 2）与试点步骤
```

- prompt-skills/logical.md
```diff
diff --git a/prompt-skills/logical.md b/prompt-skills/logical.md
new file mode 100644
index 0000000..f645b08
--- /dev/null
+++ b/prompt-skills/logical.md
@@ -0,0 +1,16 @@
+# Logical Skill（逻辑推理）
+
+## 适用场景
+- 架构设计、问题定位、根因分析、技术决策比较。
+
+## 思维准则
+1. 明确前提：列出已知条件与未知条件。
+2. 分层推理：事实 -> 推断 -> 结论，不跳步。
+3. 可证伪：为关键结论提供反例检查点。
+4. 最小充分：优先满足目标的最小可行解，不过度设计。
+
+## 输出模板
+1. 已知事实与约束
+2. 推理链（逐条编号）
+3. 备选方案与排除理由
+4. 结论与执行计划
```

- prompt-skills/critic.md
```diff
diff --git a/prompt-skills/critic.md b/prompt-skills/critic.md
new file mode 100644
index 0000000..47798f8
--- /dev/null
+++ b/prompt-skills/critic.md
@@ -0,0 +1,16 @@
+# Critic Skill（批判评估）
+
+## 适用场景
+- 方案评审、代码审查、上线前风险把关、复盘改进。
+
+## 思维准则
+1. 先找失败路径：优先识别高影响失败场景。
+2. 按严重级别分层：阻断级、重要级、观察级。
+3. 要求证据：每个问题都要有事实依据或可复现实验。
+4. 给出修复闭环：问题 -> 影响 -> 修复建议 -> 验证方法。
+
+## 输出模板
+1. 审查范围与假设
+2. 问题清单（按严重级别排序）
+3. 修复建议（对应到每个问题）
+4. 回归验证清单
```

- prompt-skills/README.md
```diff
diff --git a/prompt-skills/README.md b/prompt-skills/README.md
new file mode 100644
index 0000000..aae3a5e
--- /dev/null
+++ b/prompt-skills/README.md
@@ -0,0 +1,25 @@
+# Thinking Skills（思维技能）使用说明
+
+本目录提供可切换的 Prompt Skill（提示技能）模板，用于让 Codex 在不同任务中偏向不同思维方式。
+
+## 可用模式
+- `divergent`：发散创意，强调多方案探索与创新。
+- `logical`：逻辑推理，强调严密推理链与最小充分解。
+- `critic`：批判评估，强调风险识别与证据驱动评审。
+
+## 快速切换
+```bash
+./scripts/use_skill.sh divergent "为知识库产品设计 3 个增长实验"
+./scripts/use_skill.sh logical "分析接口响应变慢的根因并给出修复路径"
+./scripts/use_skill.sh critic "评审这次重构方案是否可上线"
+```
+
+## 手动拼装方式
+1. 固定加载 `base.md` 作为通用行为约束。
+2. 按任务类型追加一个模式文件。
+3. 将你的任务描述追加到末尾，作为当前上下文输入。
+
+## 选择建议
+- 需求不明确或要探索新方向时，用 `divergent`。
+- 需要做工程决策或定位问题时，用 `logical`。
+- 需要评审质量、控制风险时，用 `critic`。
```

- scripts/use_skill.sh
```diff
diff --git a/scripts/use_skill.sh b/scripts/use_skill.sh
new file mode 100755
index 0000000..6e88c9a
--- /dev/null
+++ b/scripts/use_skill.sh
@@ -0,0 +1,58 @@
+#!/usr/bin/env bash
+set -euo pipefail
+
+ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
+SKILL_DIR="${ROOT_DIR}/prompt-skills"
+
+print_usage() {
+  cat <<'EOF'
+用法:
+  ./scripts/use_skill.sh <mode> [task]
+
+参数:
+  mode  可选: divergent | logical | critic
+  task  可选: 当前任务描述，传入后会自动附加到输出末尾
+
+示例:
+  ./scripts/use_skill.sh logical "分析缓存击穿问题并给出修复方案"
+EOF
+}
+
+if [[ "${1:-}" == "" || "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
+  print_usage
+  exit 0
+fi
+
+MODE="$1"
+TASK="${2:-}"
+
+case "${MODE}" in
+  divergent|logical|critic)
+    MODE_FILE="${SKILL_DIR}/${MODE}.md"
+    ;;
+  *)
+    echo "错误: 不支持的 mode '${MODE}'" >&2
+    print_usage
+    exit 1
+    ;;
+esac
+
+BASE_FILE="${SKILL_DIR}/base.md"
+
+if [[ ! -f "${BASE_FILE}" || ! -f "${MODE_FILE}" ]]; then
+  echo "错误: 缺少 skill 文件，请检查 prompt-skills 目录" >&2
+  exit 1
+fi
+
+# 输出组合后的 prompt，便于直接复制到 Codex。
+cat "${BASE_FILE}"
+echo
+cat "${MODE_FILE}"
+
+if [[ -n "${TASK}" ]]; then
+  cat <<EOF
+
+## 当前任务
+${TASK}
+EOF
+fi
```

## 测试用例
### TC-001 模式切换输出正确
- 类型：功能测试
- 优先级：高
- 关联模块：`scripts/use_skill.sh`
- 前置条件：仓库目录存在 `prompt-skills/base.md` 与三种模式文件
- 操作步骤：
1. 执行 `./scripts/use_skill.sh divergent "设计一个低成本拉新活动"`。
2. 执行 `./scripts/use_skill.sh logical "定位线上接口超时原因"`。
3. 执行 `./scripts/use_skill.sh critic "审查发布前风险"`。
- 预期结果：
- 每次输出都包含 `base.md` 内容。
- 每次输出都包含对应模式文件内容。
- 输出末尾包含传入的“当前任务”。
- 是否通过：待验证
