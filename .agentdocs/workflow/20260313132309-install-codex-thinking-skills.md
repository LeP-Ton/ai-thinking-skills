# 安装并启用 Codex 思维模型 Skills

## 背景与目标
- 用户希望“让 Codex 可以安装并使用”当前三种思维模型。
- 将现有 prompt 模板进一步封装为标准 Codex Skill 目录，使其可被 Codex 直接加载与触发。

## 约束与原则
- 遵循 Codex Skill 标准结构：每个技能目录必须包含 `SKILL.md`（含 `name`/`description` frontmatter）。
- 保持最小改动，不引入额外依赖。
- 保留完整变更留痕，所有变更均以 `diff` 记录。

## 阶段与 TODO
- [x] 新增三种可安装技能：`thinking-divergent`、`thinking-logical`、`thinking-critic`。
- [x] 新增本地安装脚本：`scripts/install_local_skills.sh`。
- [x] 更新使用说明：`prompt-skills/README.md`。
- [x] 执行安装并验证目标目录存在技能文件。
- [x] 更新项目认知文档与索引。

## 关键风险
- Codex 进程通常需要重启后才会重新加载新增技能目录。
- `quick_validate.py` 依赖 `PyYAML`，当前环境缺少 `yaml` 模块，无法使用该脚本完成自动校验。

## 当前进展
- 已将技能安装到：`/Users/didi/.codex/skills`。
- 已验证存在目录：
- `thinking-divergent`
- `thinking-logical`
- `thinking-critic`

## 代码变更
- skills/thinking-divergent/SKILL.md
```diff
diff --git a/skills/thinking-divergent/SKILL.md b/skills/thinking-divergent/SKILL.md
new file mode 100644
index 0000000..130ad35
--- /dev/null
+++ b/skills/thinking-divergent/SKILL.md
@@ -0,0 +1,25 @@
+---
+name: thinking-divergent
+description: 发散创意思维模型技能。用于用户要求头脑风暴、创意探索、跨领域联想、生成多候选方案时触发。关键词包括发散、脑暴、创意、多方案、备选方向。
+---
+
+# 发散创意执行规范
+
+1. 先重述问题与约束，避免偏题。
+2. 至少提出 5 个候选方案，先发散后收敛。
+3. 强制覆盖不同成本象限：
+- 至少 2 个低成本快速试点方案。
+- 至少 2 个高壁垒中长期方案。
+4. 每个方案必须包含：
+- 核心想法
+- 价值收益
+- 实施成本
+- 主要风险
+- 最小验证实验
+5. 最后给出 Top 2 推荐，并说明取舍理由。
+
+# 输出结构
+- 目标与约束
+- 方案清单（>=5）
+- 对比结论
+- 推荐试点步骤
```

- skills/thinking-logical/SKILL.md
```diff
diff --git a/skills/thinking-logical/SKILL.md b/skills/thinking-logical/SKILL.md
new file mode 100644
index 0000000..bb3ff5b
--- /dev/null
+++ b/skills/thinking-logical/SKILL.md
@@ -0,0 +1,18 @@
+---
+name: thinking-logical
+description: 逻辑推理思维模型技能。用于用户要求严谨分析、根因定位、架构权衡、推理链展开时触发。关键词包括逻辑推理、根因分析、论证、决策比较。
+---
+
+# 逻辑推理执行规范
+
+1. 先列出已知事实、假设条件、未知项。
+2. 使用分层推理链：事实 -> 推断 -> 结论，不跳步。
+3. 至少提供 2 个备选解释或方案，并写明排除理由。
+4. 对关键结论给出可证伪检查点，避免单一路径偏差。
+5. 结论必须对应可执行计划（步骤、优先级、验证标准）。
+
+# 输出结构
+- 已知事实与约束
+- 推理链（编号）
+- 备选方案与排除依据
+- 最终结论与执行计划
```

- skills/thinking-critic/SKILL.md
```diff
diff --git a/skills/thinking-critic/SKILL.md b/skills/thinking-critic/SKILL.md
new file mode 100644
index 0000000..48690b0
--- /dev/null
+++ b/skills/thinking-critic/SKILL.md
@@ -0,0 +1,25 @@
+---
+name: thinking-critic
+description: 批判评估思维模型技能。用于用户要求评审方案、审查代码、识别风险、上线把关、复盘改进时触发。关键词包括批判、评估、审查、风险、review。
+---
+
+# 批判评估执行规范
+
+1. 明确评审范围、目标与边界条件。
+2. 优先识别高影响失败路径，按严重级别排序：
+- 阻断级（必须先修复）
+- 重要级（建议本轮修复）
+- 观察级（可跟踪处理）
+3. 每个问题都要给出证据或可复现依据。
+4. 每个问题都要给出修复闭环：
+- 问题描述
+- 影响范围
+- 修复建议
+- 回归验证方法
+5. 结尾输出可执行的上线/不建议上线判断。
+
+# 输出结构
+- 评审范围与假设
+- 问题清单（按严重级别）
+- 修复建议与验证清单
+- 最终发布建议
```

- scripts/install_local_skills.sh
```diff
diff --git a/scripts/install_local_skills.sh b/scripts/install_local_skills.sh
new file mode 100755
index 0000000..37aeec8
--- /dev/null
+++ b/scripts/install_local_skills.sh
@@ -0,0 +1,49 @@
+#!/usr/bin/env bash
+set -euo pipefail
+
+ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
+SRC_DIR="${ROOT_DIR}/skills"
+DEST_DIR="${CODEX_HOME:-$HOME/.codex}/skills"
+
+FORCE=0
+if [[ "${1:-}" == "--force" ]]; then
+  FORCE=1
+fi
+
+if [[ ! -d "${SRC_DIR}" ]]; then
+  echo "错误: 未找到 skills 目录: ${SRC_DIR}" >&2
+  exit 1
+fi
+
+mkdir -p "${DEST_DIR}"
+
+install_one() {
+  local skill_name="$1"
+  local src_path="${SRC_DIR}/${skill_name}"
+  local dest_path="${DEST_DIR}/${skill_name}"
+
+  if [[ ! -d "${src_path}" ]]; then
+    echo "错误: 未找到技能目录: ${src_path}" >&2
+    exit 1
+  fi
+
+  if [[ -d "${dest_path}" ]]; then
+    if [[ "${FORCE}" -eq 1 ]]; then
+      rm -rf "${dest_path}"
+      cp -R "${src_path}" "${dest_path}"
+      echo "已覆盖安装: ${skill_name}"
+    else
+      echo "已跳过(已存在): ${skill_name}，如需覆盖请加 --force"
+    fi
+  else
+    cp -R "${src_path}" "${dest_path}"
+    echo "已安装: ${skill_name}"
+  fi
+}
+
+install_one "thinking-divergent"
+install_one "thinking-logical"
+install_one "thinking-critic"
+
+echo "安装完成，目标目录: ${DEST_DIR}"
+echo "请重启 Codex 以加载新技能。"
```

- prompt-skills/README.md
```diff
diff --git a/prompt-skills/README.md b/prompt-skills/README.md
--- a/prompt-skills/README.md
+++ b/prompt-skills/README.md
@@ -14,6 +14,17 @@
 ./scripts/use_skill.sh critic "评审这次重构方案是否可上线"
 ```
 
+## 在 Codex 中安装并使用
+```bash
+chmod +x ./scripts/install_local_skills.sh
+./scripts/install_local_skills.sh
+```
+
+安装后（重启 Codex 生效）可在对话中显式调用：
+- `$thinking-divergent`：例如“用发散模式给我 8 个增长点子”。
+- `$thinking-logical`：例如“用逻辑推理模式定位慢查询根因”。
+- `$thinking-critic`：例如“用批判评估模式审查这次发布方案”。
+
 ## 手动拼装方式
 1. 固定加载 `base.md` 作为通用行为约束。
 2. 按任务类型追加一个模式文件。
```

- AGENTS.md
```diff
diff --git a/AGENTS.md b/AGENTS.md
--- a/AGENTS.md
+++ b/AGENTS.md
@@ -9,6 +9,11 @@
 - `prompt-skills/logical.md`：逻辑推理模式。
 - `prompt-skills/critic.md`：批判评估模式。
 - `scripts/use_skill.sh`：按模式输出组合 Prompt 的切换入口。
+- `skills/thinking-divergent/SKILL.md`：Codex 可安装的发散创意技能。
+- `skills/thinking-logical/SKILL.md`：Codex 可安装的逻辑推理技能。
+- `skills/thinking-critic/SKILL.md`：Codex 可安装的批判评估技能。
+- `scripts/install_local_skills.sh`：将本地技能安装到 `~/.codex/skills` 的入口脚本。
 
 ## 项目新认知记录
 - `2026-03-13 13:09:07`：项目从空仓库扩展为“思维模型 Prompt Skill 工具包”，支持 `divergent`、`logical`、`critic` 三种可切换模式，并提供脚本化拼装入口。
+- `2026-03-13 13:23:09`：新增 3 个标准 Codex Skill（`thinking-divergent`、`thinking-logical`、`thinking-critic`），并完成本地安装与目录级验证。
```

- .agentdocs/index.md
```diff
diff --git a/.agentdocs/index.md b/.agentdocs/index.md
--- a/.agentdocs/index.md
+++ b/.agentdocs/index.md
@@ -1,6 +1,7 @@
 # Agent 文档索引
 
 ## 当前变更文档
+`workflow/20260313132309-install-codex-thinking-skills.md` - 将三种思维模型封装为标准 Codex Skill，并完成本地安装验证。
 `workflow/20260313130907-thinking-model-skills.md` - 新增可切换思维模型 Prompt Skills（divergent/logical/critic）与脚本入口。
 
 ## 读取场景
@@ -10,4 +11,6 @@
 ## 关键记忆
 - 仓库已内置三种思维模型：`divergent`、`logical`、`critic`。
 - 使用 `scripts/use_skill.sh <mode> [task]` 可以快速拼装可执行 Prompt。
+- 使用 `scripts/install_local_skills.sh` 可将本地 skill 安装到 `~/.codex/skills`。
+- 安装后可在对话中显式调用：`$thinking-divergent`、`$thinking-logical`、`$thinking-critic`。
 - 每次变更都必须同步更新本索引与 `AGENTS.md`。
```

## 安装执行记录
1. 执行 `./scripts/install_local_skills.sh`（目标目录：`/Users/didi/.codex/skills`）。
2. 安装结果：
- `thinking-divergent` 已安装
- `thinking-logical` 已安装
- `thinking-critic` 已安装
3. 提示：需要重启 Codex 才会加载新技能。

## 测试用例
### TC-001 本地安装脚本可用
- 类型：功能测试
- 优先级：高
- 关联模块：`scripts/install_local_skills.sh`
- 前置条件：`skills/` 目录下存在 3 个技能目录
- 操作步骤：
1. 执行 `./scripts/install_local_skills.sh`。
2. 查看 `/Users/didi/.codex/skills` 目录内容。
- 预期结果：
- 输出包含 3 条“已安装”或“已跳过(已存在)”日志。
- 目标目录存在 `thinking-divergent`、`thinking-logical`、`thinking-critic`。
- 是否通过：通过

### TC-002 技能 frontmatter 基础检查
- 类型：结构测试
- 优先级：中
- 关联模块：`skills/*/SKILL.md`
- 前置条件：技能文件存在
- 操作步骤：
1. 打开 3 个 `SKILL.md` 文件。
2. 检查 frontmatter 是否包含 `name` 与 `description`。
- 预期结果：
- 3 个技能文件都符合最小结构要求，可被 Codex 识别为技能。
- 是否通过：通过

### TC-003 quick_validate 脚本执行
- 类型：工具测试
- 优先级：低
- 关联模块：`skill-creator/scripts/quick_validate.py`
- 前置条件：Python 环境可执行
- 操作步骤：
1. 执行 `python3 .../quick_validate.py <skill-path>`。
- 预期结果：
- 当前环境缺少 `yaml` 模块，脚本报错 `ModuleNotFoundError: No module named 'yaml'`。
- 是否通过：阻塞（环境依赖缺失）
