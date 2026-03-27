# thinking-divergent 升级为多版本生成引擎

## 背景与目标
- 用户目标从“给多个候选方案”升级为“生成多个可落地版本”，并支持多选落地、树形关系追溯、节点切换版本。
- 本次实现多版本生成引擎，覆盖“生成-选择-落地-切换-追溯”完整闭环。

## 约束与原则
- 不引入第三方依赖，仅用 Python 标准库实现。
- 保持命令行可直接集成到上层 AI 工作流。
- 所有变更使用 `diff` 留痕。

## 阶段与 TODO
- [x] 重构 `divergent_session.py` 为多版本引擎。
- [x] 新增能力：`tree`、`select`、`branch`、`apply`。
- [x] 支持版本产物 `artifacts` 入库与多选批量落地。
- [x] 支持树关系（`parent_id`、`edges`）导出。
- [x] 更新 skill 与 prompt 文档，使默认行为转向“多版本直接落地”。
- [x] 覆盖安装到 `~/.codex/skills` 并验证。

## 关键风险
- `save --replace-all` 为全量覆盖语义，调用方需确认版本全集输入完整。
- `active` 模式落地会清空 `workspace/.divergent_active/<session_id>` 后重建。

## 当前进展
- 引擎命令集：`new/list/show/tree/switch/select/refine/save/branch/apply`。
- 会话结构已支持：`active_version_id`、`selected_version_ids`、`versions`、`edges`。
- 支持落地目录：
- 多版本并行：`<workspace>/.divergent_versions/<session_id>/<version_id>/`
- 激活版本切换：`<workspace>/.divergent_active/<session_id>/`

## 代码变更
- AGENTS.md
```diff
--- /tmp/AGENTS.prev.turn6	2026-03-20 15:26:14
+++ AGENTS.md	2026-03-20 15:24:17
@@ -9,9 +9,9 @@
 - `prompt-skills/logical.md`：逻辑推理模式。
 - `prompt-skills/critic.md`：批判评估模式。
 - `scripts/use_skill.sh`：按模式输出组合 Prompt 的切换入口。
-- `scripts/divergent_session.sh`：发散模式会话管理包装脚本，统一入口支持 `new/list/show/switch/refine/save`。
+- `scripts/divergent_session.sh`：发散模式会话管理包装脚本，统一入口支持 `new/list/show/tree/switch/select/refine/save/branch/apply`。
 - `skills/thinking-divergent/SKILL.md`：Codex 可安装的发散创意技能。
-- `skills/thinking-divergent/scripts/divergent_session.py`：发散模式多方案会话持久化与切换工具。
+- `skills/thinking-divergent/scripts/divergent_session.py`：发散模式多版本生成引擎，支持分支生成、树结构、批量落地与切换。
 - `skills/thinking-logical/SKILL.md`：Codex 可安装的逻辑推理技能。
 - `skills/thinking-critic/SKILL.md`：Codex 可安装的批判评估技能。
 - `scripts/install_local_skills.sh`：将本地技能安装到 `~/.codex/skills` 的入口脚本。
@@ -20,3 +20,4 @@
 - `2026-03-13 13:09:07`：项目从空仓库扩展为“思维模型 Prompt Skill 工具包”，支持 `divergent`、`logical`、`critic` 三种可切换模式，并提供脚本化拼装入口。
 - `2026-03-13 13:23:09`：新增 3 个标准 Codex Skill（`thinking-divergent`、`thinking-logical`、`thinking-critic`），并完成本地安装与目录级验证。
 - `2026-03-20 14:43:18`：为 `thinking-divergent` 增加会话化能力，支持自动多方案保存、激活方案切换、单方案精修与批量落库。
+- `2026-03-20 15:22:23`：`thinking-divergent` 升级为多版本生成引擎，新增 `tree/select/branch/apply`，实现多选版本批量落地与树关系追溯。
```

- .agentdocs/index.md
```diff
--- /tmp/agentdocs_index.prev.turn6	2026-03-20 15:26:14
+++ .agentdocs/index.md	2026-03-20 15:24:42
@@ -1,6 +1,7 @@
 # Agent 文档索引
 
 ## 当前变更文档
+`workflow/20260320152423-divergent-multi-version-engine.md` - 将 thinking-divergent 升级为多版本生成引擎，支持树形关系、多选批量落地与版本切换。
 `workflow/20260320144318-divergent-session-persistence-and-switch.md` - 为 thinking-divergent 增加多方案会话持久化、方案切换与精修机制。
 `workflow/20260313132309-install-codex-thinking-skills.md` - 将三种思维模型封装为标准 Codex Skill，并完成本地安装验证。
 `workflow/20260313130907-thinking-model-skills.md` - 新增可切换思维模型 Prompt Skills（divergent/logical/critic）与脚本入口。
@@ -12,9 +13,12 @@
 ## 关键记忆
 - 仓库已内置三种思维模型：`divergent`、`logical`、`critic`。
 - 使用 `scripts/use_skill.sh <mode> [task]` 可以快速拼装可执行 Prompt。
-- `thinking-divergent` 已支持会话化管理：`new/list/show/switch/refine/save`。
+- `thinking-divergent` 已支持多版本引擎：`new/list/show/tree/switch/select/refine/save/branch/apply`。
 - 默认会话目录：`~/.codex/skills-data/thinking-divergent/sessions`。
 - 包装脚本：`scripts/divergent_session.sh`。
+- 落地产物目录：
+- 多版本并行：`<workspace>/.divergent_versions/<session_id>/<version_id>/`
+- 激活版本切换：`<workspace>/.divergent_active/<session_id>/`
 - 使用 `scripts/install_local_skills.sh` 可将本地 skill 安装到 `~/.codex/skills`。
 - 安装后可在对话中显式调用：`$thinking-divergent`、`$thinking-logical`、`$thinking-critic`。
 - 每次变更都必须同步更新本索引与 `AGENTS.md`。
```

- prompt-skills/divergent.md
```diff
--- /tmp/prompt_divergent.prev.turn6	2026-03-20 15:26:14
+++ prompt-skills/divergent.md	2026-03-20 15:23:14
@@ -8,11 +8,12 @@
 2. 强制跨象限：至少覆盖“低成本/高收益”“高成本/高壁垒”两种方向。
 3. 鼓励反直觉选项：至少包含一个逆常规方案。
 4. 每个方案包含价值、代价、验证方式。
-5. 会话化管理：每次输出后保存所有候选方案，并支持随时切换激活方案继续深化。
+5. 多版本落地：默认生成多个可执行版本（而非仅讨论），支持多选后批量落地。
+6. 树形追溯：版本必须带父子关系，可导出树结构并按节点切换版本。
 
 ## 输出模板
 1. 问题重述（1-2句）
-2. 方案清单（至少5项）
-3. 方案对比表（价值/成本/风险/验证）
-4. 当前会话标识（`session_id`）与激活方案（`active_solution_id`）
-5. 推荐优先级（Top 2）与试点步骤
+2. 多版本设计（至少3个，每个含 `id`、`parent_id`、产物说明）
+3. 已落地清单（默认落地全部选中版本）
+4. 树结构（`nodes`/`edges`）
+5. 当前会话标识（`session_id`）与激活版本（`active_version_id`）
```

- prompt-skills/README.md
```diff
--- /tmp/prompt_readme.prev.turn6	2026-03-20 15:26:41
+++ prompt-skills/README.md	2026-03-20 15:23:26
@@ -28,9 +28,11 @@
 `$thinking-divergent` 还支持会话管理（多方案保存与切换）：
 ```bash
 ./scripts/divergent_session.sh new --question "我要解决的核心问题" --count 5
-./scripts/divergent_session.sh list
-./scripts/divergent_session.sh switch --session-id dv_20260320110000 --solution-id D2
-./scripts/divergent_session.sh refine --session-id dv_20260320110000 --solution-id D2 --summary "补充方案摘要"
+./scripts/divergent_session.sh save --session-id dv_20260320110000 --versions-file /tmp/versions.json
+./scripts/divergent_session.sh select --session-id dv_20260320110000 --version-ids V1,V3
+./scripts/divergent_session.sh apply --session-id dv_20260320110000 --workspace-dir /path/to/work --mode multi
+./scripts/divergent_session.sh tree --session-id dv_20260320110000
+./scripts/divergent_session.sh switch --session-id dv_20260320110000 --version-id V3 --workspace-dir /path/to/work
 ```
 
 ## 手动拼装方式
```

- skills/thinking-divergent/SKILL.md
```diff
--- /Users/didi/.codex/skills/thinking-divergent/SKILL.md	2026-03-20 14:44:02
+++ skills/thinking-divergent/SKILL.md	2026-03-20 15:23:03
@@ -1,21 +1,20 @@
 ---
 name: thinking-divergent
-description: 发散创意思维模型技能。用于用户要求头脑风暴、创意探索、跨领域联想、生成多候选方案并保存切换时触发。关键词包括发散、脑暴、创意、多方案、备选方向、切换方案、保留方案。
+description: 发散创意思维模型技能。用于用户要求头脑风暴、创意探索、跨领域联想、直接生成多个落地版本并可切换追溯时触发。关键词包括发散、脑暴、多版本、批量落地、树形切换、版本追溯。
 ---
 
-# 发散创意执行规范
+# 多版本生成规范
 
-1. 先识别当前请求属于哪类操作：`new`、`list`、`show`、`switch`、`refine`。
-2. 对于新问题，必须自动生成不少于 5 个候选方案。
-3. 每个方案必须包含：
-- `id`（如 `D1`）
-- 核心想法
-- 价值收益
-- 实施成本
-- 主要风险
-- 最小验证实验
-4. 每次输出后都要保存会话状态，确保方案不会被覆盖丢失。
-5. 如果用户要求“切换到某方案”，先切换激活方案，再继续回答。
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
 
 # 会话工具
 
@@ -25,28 +24,30 @@
 仓库开发态可用包装脚本：
 `./scripts/divergent_session.sh`
 
-常用命令：
+核心命令：
 ```bash
 ./scripts/divergent_session.sh new --question "要解决的问题" --count 5
-./scripts/divergent_session.sh list
-./scripts/divergent_session.sh show --session-id dv_20260320110000
-./scripts/divergent_session.sh switch --session-id dv_20260320110000 --solution-id D3
-./scripts/divergent_session.sh refine --session-id dv_20260320110000 --solution-id D3 --summary "补充摘要"
+./scripts/divergent_session.sh save --session-id dv_20260320110000 --versions-file /tmp/versions.json
+./scripts/divergent_session.sh select --session-id dv_20260320110000 --version-ids V1,V3
+./scripts/divergent_session.sh apply --session-id dv_20260320110000 --workspace-dir /path/to/work --mode multi
+./scripts/divergent_session.sh tree --session-id dv_20260320110000
+./scripts/divergent_session.sh switch --session-id dv_20260320110000 --version-id V3 --workspace-dir /path/to/work
 ```
 
-批量保存自动生成方案：
+分支生成（从某版本继续发散）：
 ```bash
-./scripts/divergent_session.sh save \
+./scripts/divergent_session.sh branch \
   --session-id dv_20260320110000 \
-  --question "要解决的问题" \
-  --active-solution-id D1 \
-  --solutions-file /tmp/solutions.json
+  --from-version-id V2 \
+  --count 3 \
+  --title-prefix "V2-分支-" \
+  --copy-artifacts
 ```
 
 # 强制输出结构
 - `session_id`
-- `active_solution_id`
-- 目标与约束
-- 方案清单（>=5）
-- 对比结论
-- 推荐试点步骤
+- `active_version_id`
+- `selected_version_ids`
+- `tree.nodes`
+- `tree.edges`
+- 已落地版本路径（multi 或 active）
```

- skills/thinking-divergent/scripts/divergent_session.py
```diff
--- /Users/didi/.codex/skills/thinking-divergent/scripts/divergent_session.py	2026-03-20 14:44:02
+++ skills/thinking-divergent/scripts/divergent_session.py	2026-03-20 15:23:33
@@ -1,10 +1,11 @@
 #!/usr/bin/env python3
-"""Divergent 模式会话管理工具。
+"""Divergent 多版本生成引擎。
 
-功能：
-1. 创建新会话并初始化多方案占位。
-2. 保存方案内容并维护激活方案。
-3. 支持列出、查看、切换、精修方案。
+核心能力：
+1. 多版本会话管理：创建、查看、切换、精修。
+2. 多版本生成：批量分支生成（branch）与批量写入（save）。
+3. 多版本落地：支持多选后批量落地（apply multi）或激活版本落地（apply active）。
+4. 关系追溯：输出树结构（tree）用于前端节点展示与点击切换。
 """
 
 from __future__ import annotations
@@ -12,12 +13,17 @@
 import argparse
 import json
 import os
+import re
+import shutil
 import sys
 from datetime import datetime
 from pathlib import Path
-from typing import Any, Dict, List
+from typing import Any, Dict, List, Optional
 
 
+VERSION_ID_PATTERN = re.compile(r"^V(\d+)$")
+
+
 def now_iso() -> str:
     """返回本地时区 ISO 时间字符串。"""
     return datetime.now().astimezone().replace(microsecond=0).isoformat()
@@ -43,6 +49,14 @@
     return store_dir / f"{session_id}.json"
 
 
+def artifact_root_dir(store_dir: Path, session_id: str) -> Path:
+    return store_dir / f"{session_id}_artifacts"
+
+
+def version_artifact_dir(store_dir: Path, session_id: str, version_id: str) -> Path:
+    return artifact_root_dir(store_dir, session_id) / version_id
+
+
 def read_json_file(path: Path) -> Dict[str, Any]:
     try:
         with path.open("r", encoding="utf-8") as fp:
@@ -65,34 +79,113 @@
     return f"dv_{ts}"
 
 
-def normalize_solution(raw: Dict[str, Any], fallback_id: str = "") -> Dict[str, Any]:
-    solution_id = str(raw.get("id", fallback_id)).strip()
-    if not solution_id:
-        err_exit("方案缺少 id 字段")
+def safe_relpath(raw_path: str) -> str:
+    """校验并标准化相对路径，防止目录穿越。"""
+    path = raw_path.strip().replace("\\", "/")
+    if not path:
+        err_exit("artifact path 不能为空")
+    if path.startswith("/"):
+        err_exit(f"artifact path 必须是相对路径: {raw_path}")
+    norm = Path(path)
+    if any(part in ("..", "") for part in norm.parts):
+        err_exit(f"artifact path 非法: {raw_path}")
+    return "/".join(norm.parts)
 
-    normalized = {
-        "id": solution_id,
-        "title": str(raw.get("title", f"候选方案 {solution_id}")).strip(),
-        "summary": str(raw.get("summary", "待补充")).strip(),
-        "approach": str(raw.get("approach", "待补充")).strip(),
-        "cost": str(raw.get("cost", "待评估")).strip(),
-        "risk": str(raw.get("risk", "待评估")).strip(),
-        "validation": str(raw.get("validation", "待验证")).strip(),
-        "status": str(raw.get("status", "draft")).strip() or "draft",
-        "version": int(raw.get("version", 1)),
-        "updated_at": str(raw.get("updated_at", now_iso())).strip(),
+
+def snapshot_version(version: Dict[str, Any]) -> Dict[str, Any]:
+    """提取用于比较版本变更的核心字段快照。"""
+    return {
+        "parent_id": version.get("parent_id", "R0"),
+        "title": version.get("title", ""),
+        "summary": version.get("summary", ""),
+        "approach": version.get("approach", ""),
+        "cost": version.get("cost", ""),
+        "risk": version.get("risk", ""),
+        "validation": version.get("validation", ""),
+        "status": version.get("status", "draft"),
+        "artifact_files": version.get("artifact_files", []),
+        "tags": version.get("tags", []),
     }
 
-    if normalized["version"] < 1:
-        normalized["version"] = 1
+
+def normalize_artifacts(raw: Any) -> List[Dict[str, str]]:
+    """将 artifacts 输入标准化为 [{path, content}]。"""
+    if raw is None:
+        return []
+    if not isinstance(raw, list):
+        err_exit("artifacts 必须是数组")
+
+    normalized: List[Dict[str, str]] = []
+    seen = set()
+    for item in raw:
+        if not isinstance(item, dict):
+            err_exit("artifact 元素必须是对象")
+        path = safe_relpath(str(item.get("path", "")))
+        if path in seen:
+            err_exit(f"artifact path 重复: {path}")
+        seen.add(path)
+        normalized.append(
+            {
+                "path": path,
+                "content": str(item.get("content", "")),
+            }
+        )
     return normalized
 
 
-def build_placeholder_solution(index: int, now: str) -> Dict[str, Any]:
-    solution_id = f"D{index}"
+def write_version_artifacts(
+    store_dir: Path,
+    session_id: str,
+    version_id: str,
+    artifacts: List[Dict[str, str]],
+) -> List[str]:
+    """将版本产物写入磁盘，并返回产物路径清单。"""
+    target_dir = version_artifact_dir(store_dir, session_id, version_id)
+    if target_dir.exists():
+        shutil.rmtree(target_dir)
+    target_dir.mkdir(parents=True, exist_ok=True)
+
+    files: List[str] = []
+    for artifact in artifacts:
+        rel_path = artifact["path"]
+        file_path = target_dir / rel_path
+        file_path.parent.mkdir(parents=True, exist_ok=True)
+        file_path.write_text(artifact["content"], encoding="utf-8")
+        files.append(rel_path)
+
+    files.sort()
+    return files
+
+
+def copy_version_artifacts(store_dir: Path, session_id: str, from_version_id: str, to_version_id: str) -> List[str]:
+    """复制版本产物目录，返回复制后的文件列表。"""
+    src = version_artifact_dir(store_dir, session_id, from_version_id)
+    dst = version_artifact_dir(store_dir, session_id, to_version_id)
+
+    if dst.exists():
+        shutil.rmtree(dst)
+    dst.mkdir(parents=True, exist_ok=True)
+
+    if not src.exists():
+        return []
+
+    for path in src.rglob("*"):
+        if path.is_file():
+            rel_path = path.relative_to(src)
+            target = dst / rel_path
+            target.parent.mkdir(parents=True, exist_ok=True)
+            shutil.copy2(path, target)
+
+    files = [str(p.relative_to(dst)).replace("\\", "/") for p in dst.rglob("*") if p.is_file()]
+    files.sort()
+    return files
+
+
+def build_placeholder_version(version_id: str, parent_id: str, now: str) -> Dict[str, Any]:
     return {
-        "id": solution_id,
-        "title": f"候选方案 {solution_id}",
+        "id": version_id,
+        "parent_id": parent_id,
+        "title": f"候选版本 {version_id}",
         "summary": "待补充",
         "approach": "待补充",
         "cost": "待评估",
@@ -100,18 +193,298 @@
         "validation": "待验证",
         "status": "draft",
         "version": 1,
+        "tags": [],
+        "artifact_files": [],
+        "created_at": now,
         "updated_at": now,
     }
 
 
+def normalize_version(raw: Dict[str, Any], fallback_id: str, parent_default: str, now: str) -> Dict[str, Any]:
+    version_id = str(raw.get("id", fallback_id)).strip()
+    if not version_id:
+        err_exit("版本缺少 id 字段")
+
+    parent_id = str(raw.get("parent_id", parent_default)).strip() or parent_default
+    normalized: Dict[str, Any] = {
+        "id": version_id,
+        "parent_id": parent_id,
+        "title": str(raw.get("title", f"候选版本 {version_id}")).strip(),
+        "summary": str(raw.get("summary", "待补充")).strip(),
+        "approach": str(raw.get("approach", "待补充")).strip(),
+        "cost": str(raw.get("cost", "待评估")).strip(),
+        "risk": str(raw.get("risk", "待评估")).strip(),
+        "validation": str(raw.get("validation", "待验证")).strip(),
+        "status": str(raw.get("status", "draft")).strip() or "draft",
+        "tags": list(raw.get("tags", [])) if isinstance(raw.get("tags", []), list) else [],
+        "artifact_files": list(raw.get("artifact_files", [])) if isinstance(raw.get("artifact_files", []), list) else [],
+        "version": int(raw.get("version", 1)),
+        "created_at": str(raw.get("created_at", now)).strip() or now,
+        "updated_at": str(raw.get("updated_at", now)).strip() or now,
+    }
+
+    if normalized["version"] < 1:
+        normalized["version"] = 1
+
+    if "artifacts" in raw:
+        normalized["artifacts"] = normalize_artifacts(raw.get("artifacts"))
+
+    return normalized
+
+
+def build_edges(versions: List[Dict[str, Any]], root_version_id: str) -> List[Dict[str, str]]:
+    edges: List[Dict[str, str]] = []
+    for version in versions:
+        edges.append(
+            {
+                "from": version.get("parent_id", root_version_id) or root_version_id,
+                "to": version["id"],
+                "relation": "derive",
+            }
+        )
+    return edges
+
+
+def ensure_session_shape(session: Dict[str, Any]) -> Dict[str, Any]:
+    """兼容旧数据结构（solutions -> versions）。"""
+    now = now_iso()
+
+    if "versions" not in session:
+        legacy_solutions = session.get("solutions", [])
+        versions: List[Dict[str, Any]] = []
+        for idx, solution in enumerate(legacy_solutions, start=1):
+            if not isinstance(solution, dict):
+                continue
+            version_id = str(solution.get("id", f"V{idx}"))
+            versions.append(
+                {
+                    "id": version_id,
+                    "parent_id": "R0",
+                    "title": str(solution.get("title", f"候选版本 {version_id}")),
+                    "summary": str(solution.get("summary", "待补充")),
+                    "approach": str(solution.get("approach", "待补充")),
+                    "cost": str(solution.get("cost", "待评估")),
+                    "risk": str(solution.get("risk", "待评估")),
+                    "validation": str(solution.get("validation", "待验证")),
+                    "status": str(solution.get("status", "draft")),
+                    "tags": [],
+                    "artifact_files": [],
+                    "version": int(solution.get("version", 1)),
+                    "created_at": str(solution.get("updated_at", now)),
+                    "updated_at": str(solution.get("updated_at", now)),
+                }
+            )
+        session["versions"] = versions
+
+    session.setdefault("root_version_id", "R0")
+    root_version_id = session["root_version_id"]
+
+    versions = session.get("versions", [])
+    if not isinstance(versions, list):
+        err_exit("会话格式错误: versions 不是数组")
+
+    # 标准化版本字段
+    normalized_versions: List[Dict[str, Any]] = []
+    seen = set()
+    for idx, raw in enumerate(versions, start=1):
+        if not isinstance(raw, dict):
+            continue
+        item = normalize_version(raw, fallback_id=f"V{idx}", parent_default=root_version_id, now=now)
+        if item["id"] in seen:
+            err_exit(f"会话格式错误: 版本 ID 重复 {item['id']}")
+        seen.add(item["id"])
+        normalized_versions.append(item)
+    session["versions"] = normalized_versions
+
+    # 兼容 active_solution_id
+    if "active_version_id" not in session:
+        active_legacy = str(session.get("active_solution_id", "")).strip()
+        if active_legacy:
+            session["active_version_id"] = active_legacy
+        elif normalized_versions:
+            session["active_version_id"] = normalized_versions[0]["id"]
+        else:
+            session["active_version_id"] = ""
+
+    if session["active_version_id"] and not any(v["id"] == session["active_version_id"] for v in normalized_versions):
+        session["active_version_id"] = normalized_versions[0]["id"] if normalized_versions else ""
+
+    # selected_version_ids
+    if "selected_version_ids" not in session:
+        selected = [v["id"] for v in normalized_versions if v.get("status") == "selected"]
+        session["selected_version_ids"] = selected
+
+    selected_ids = []
+    for vid in session.get("selected_version_ids", []):
+        if any(v["id"] == vid for v in normalized_versions):
+            if vid not in selected_ids:
+                selected_ids.append(vid)
+    session["selected_version_ids"] = selected_ids
+
+    # edges
+    session["edges"] = build_edges(normalized_versions, root_version_id)
+
+    # 历史字段
+    session.setdefault("history", [])
+    session.setdefault("question", "")
+    session.setdefault("created_at", now)
+    session.setdefault("updated_at", now)
+
+    return session
+
+
 def load_session(store_dir: Path, session_id: str) -> Dict[str, Any]:
-    return read_json_file(session_file(store_dir, session_id))
+    session = read_json_file(session_file(store_dir, session_id))
+    session = ensure_session_shape(session)
+    return session
 
 
+def save_session(store_dir: Path, session: Dict[str, Any]) -> None:
+    session["updated_at"] = now_iso()
+    write_json_file(session_file(store_dir, session["session_id"]), session)
+
+
+def get_version(session: Dict[str, Any], version_id: str) -> Dict[str, Any]:
+    for version in session.get("versions", []):
+        if version.get("id") == version_id:
+            return version
+    err_exit(f"未找到版本: {version_id}")
+    return {}
+
+
+def parse_id_list(raw: str) -> List[str]:
+    ids = [part.strip() for part in raw.split(",") if part.strip()]
+    if not ids:
+        err_exit("版本 ID 列表不能为空")
+    dedup: List[str] = []
+    seen = set()
+    for item in ids:
+        if item not in seen:
+            seen.add(item)
+            dedup.append(item)
+    return dedup
+
+
+def next_version_ids(session: Dict[str, Any], count: int) -> List[str]:
+    max_num = 0
+    for version in session.get("versions", []):
+        vid = str(version.get("id", ""))
+        match = VERSION_ID_PATTERN.match(vid)
+        if match:
+            max_num = max(max_num, int(match.group(1)))
+
+    return [f"V{max_num + i}" for i in range(1, count + 1)]
+
+
 def dump_output(payload: Dict[str, Any]) -> None:
     print(json.dumps(payload, ensure_ascii=False, indent=2))
 
 
+def resolve_version_ids_for_apply(session: Dict[str, Any], raw_ids: Optional[str]) -> List[str]:
+    if raw_ids:
+        ids = parse_id_list(raw_ids)
+    else:
+        selected = session.get("selected_version_ids", [])
+        if selected:
+            ids = selected
+        else:
+            active = session.get("active_version_id", "")
+            ids = [active] if active else []
+
+    if not ids:
+        err_exit("没有可落地的版本，请先选择版本或指定 --version-ids")
+
+    for vid in ids:
+        _ = get_version(session, vid)
+    return ids
+
+
+def apply_versions_to_workspace(
+    store_dir: Path,
+    session: Dict[str, Any],
+    version_ids: List[str],
+    workspace_dir: Path,
+    mode: str,
+) -> List[Dict[str, str]]:
+    workspace_dir.mkdir(parents=True, exist_ok=True)
+    session_id = session["session_id"]
+    applied: List[Dict[str, str]] = []
+
+    if mode == "active" and len(version_ids) != 1:
+        err_exit("active 模式只允许落地 1 个版本")
+
+    if mode == "active":
+        version_id = version_ids[0]
+        src_dir = version_artifact_dir(store_dir, session_id, version_id)
+        target_dir = workspace_dir / ".divergent_active" / session_id
+        if target_dir.exists():
+            shutil.rmtree(target_dir)
+        target_dir.mkdir(parents=True, exist_ok=True)
+
+        if src_dir.exists():
+            for path in src_dir.rglob("*"):
+                if path.is_file():
+                    rel = path.relative_to(src_dir)
+                    dst = target_dir / rel
+                    dst.parent.mkdir(parents=True, exist_ok=True)
+                    shutil.copy2(path, dst)
+
+        applied.append({"version_id": version_id, "target": str(target_dir)})
+        return applied
+
+    # multi 模式：每个版本独立落地，便于多版本并行查看
+    for version_id in version_ids:
+        src_dir = version_artifact_dir(store_dir, session_id, version_id)
+        target_dir = workspace_dir / ".divergent_versions" / session_id / version_id
+        if target_dir.exists():
+            shutil.rmtree(target_dir)
+        target_dir.mkdir(parents=True, exist_ok=True)
+
+        if src_dir.exists():
+            for path in src_dir.rglob("*"):
+                if path.is_file():
+                    rel = path.relative_to(src_dir)
+                    dst = target_dir / rel
+                    dst.parent.mkdir(parents=True, exist_ok=True)
+                    shutil.copy2(path, dst)
+
+        applied.append({"version_id": version_id, "target": str(target_dir)})
+
+    return applied
+
+
+def parse_versions_input(args: argparse.Namespace) -> List[Dict[str, Any]]:
+    if args.versions_json:
+        raw = args.versions_json
+    elif args.versions_file:
+        raw = Path(args.versions_file).expanduser().read_text(encoding="utf-8")
+    else:
+        err_exit("save 需要传入 --versions-json 或 --versions-file")
+
+    try:
+        parsed = json.loads(raw)
+    except json.JSONDecodeError as exc:
+        err_exit(f"versions JSON 解析失败: {exc}")
+
+    if not isinstance(parsed, list) or not parsed:
+        err_exit("versions 必须是非空数组")
+
+    return parsed
+
+
+def update_edges_and_selected(session: Dict[str, Any]) -> None:
+    root_version_id = session["root_version_id"]
+    session["edges"] = build_edges(session["versions"], root_version_id)
+
+    valid_ids = {v["id"] for v in session["versions"]}
+    selected = [vid for vid in session.get("selected_version_ids", []) if vid in valid_ids]
+    session["selected_version_ids"] = selected
+
+    active = session.get("active_version_id", "")
+    if active and active not in valid_ids:
+        session["active_version_id"] = session["versions"][0]["id"] if session["versions"] else ""
+
+
 def cmd_new(args: argparse.Namespace) -> None:
     store_dir = Path(args.store_dir).expanduser()
     ensure_store_dir(store_dir)
@@ -119,38 +492,46 @@
     if args.count < 2:
         err_exit("count 不能小于 2")
 
-    now = now_iso()
     session_id = args.session_id or build_session_id()
     target = session_file(store_dir, session_id)
     if target.exists():
         err_exit(f"会话已存在: {session_id}")
 
-    solutions = [build_placeholder_solution(i, now) for i in range(1, args.count + 1)]
-    payload = {
+    now = now_iso()
+    root_version_id = "R0"
+    versions: List[Dict[str, Any]] = []
+    for idx in range(1, args.count + 1):
+        versions.append(build_placeholder_version(f"V{idx}", root_version_id, now))
+
+    session = {
         "session_id": session_id,
         "question": args.question,
         "created_at": now,
         "updated_at": now,
-        "active_solution_id": solutions[0]["id"],
-        "solutions": solutions,
+        "root_version_id": root_version_id,
+        "active_version_id": versions[0]["id"],
+        "selected_version_ids": [],
+        "versions": versions,
+        "edges": build_edges(versions, root_version_id),
         "history": [
             {
                 "op": "new",
                 "time": now,
                 "count": args.count,
-                "note": "初始化会话并创建占位方案",
+                "note": "初始化多版本会话",
             }
         ],
     }
-    write_json_file(target, payload)
+    save_session(store_dir, session)
+
     dump_output(
         {
             "ok": True,
             "op": "new",
             "session_id": session_id,
-            "active_solution_id": payload["active_solution_id"],
+            "active_version_id": session["active_version_id"],
+            "version_count": len(versions),
             "session_file": str(target),
-            "solution_count": len(solutions),
         }
     )
 
@@ -162,46 +543,40 @@
     sessions: List[Dict[str, Any]] = []
     for path in sorted(store_dir.glob("*.json")):
         try:
-            data = read_json_file(path)
-            sessions.append(
-                {
-                    "session_id": data.get("session_id", path.stem),
-                    "question": data.get("question", ""),
-                    "active_solution_id": data.get("active_solution_id", ""),
-                    "updated_at": data.get("updated_at", ""),
-                    "solution_count": len(data.get("solutions", [])),
-                    "session_file": str(path),
-                }
-            )
+            session = ensure_session_shape(read_json_file(path))
         except SystemExit:
             continue
+        sessions.append(
+            {
+                "session_id": session.get("session_id", path.stem),
+                "question": session.get("question", ""),
+                "active_version_id": session.get("active_version_id", ""),
+                "selected_version_ids": session.get("selected_version_ids", []),
+                "updated_at": session.get("updated_at", ""),
+                "version_count": len(session.get("versions", [])),
+                "session_file": str(path),
+            }
+        )
 
     sessions.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
     dump_output({"ok": True, "op": "list", "count": len(sessions), "sessions": sessions})
 
 
-def find_solution(session: Dict[str, Any], solution_id: str) -> Dict[str, Any]:
-    for solution in session.get("solutions", []):
-        if solution.get("id") == solution_id:
-            return solution
-    err_exit(f"未找到方案: {solution_id}")
-    return {}
-
-
 def cmd_show(args: argparse.Namespace) -> None:
     store_dir = Path(args.store_dir).expanduser()
     ensure_store_dir(store_dir)
     session = load_session(store_dir, args.session_id)
 
-    if args.solution_id:
-        solution = find_solution(session, args.solution_id)
+    if args.version_id:
+        version = get_version(session, args.version_id)
         dump_output(
             {
                 "ok": True,
                 "op": "show",
-                "session_id": session.get("session_id"),
-                "active_solution_id": session.get("active_solution_id"),
-                "solution": solution,
+                "session_id": session["session_id"],
+                "active_version_id": session.get("active_version_id", ""),
+                "selected_version_ids": session.get("selected_version_ids", []),
+                "version": version,
             }
         )
         return
@@ -209,48 +584,156 @@
     dump_output({"ok": True, "op": "show", "session": session})
 
 
-def cmd_switch(args: argparse.Namespace) -> None:
+def cmd_tree(args: argparse.Namespace) -> None:
     store_dir = Path(args.store_dir).expanduser()
     ensure_store_dir(store_dir)
+    session = load_session(store_dir, args.session_id)
 
-    target = session_file(store_dir, args.session_id)
-    session = read_json_file(target)
-    _ = find_solution(session, args.solution_id)
+    root_id = session["root_version_id"]
+    versions = session["versions"]
+    selected = set(session.get("selected_version_ids", []))
+    active = session.get("active_version_id", "")
 
-    previous = session.get("active_solution_id")
+    nodes: List[Dict[str, Any]] = [
+        {
+            "id": root_id,
+            "label": "ROOT",
+            "parent_id": "",
+            "is_root": True,
+            "is_active": False,
+            "is_selected": False,
+        }
+    ]
+
+    for version in versions:
+        nodes.append(
+            {
+                "id": version["id"],
+                "label": version.get("title", version["id"]),
+                "parent_id": version.get("parent_id", root_id) or root_id,
+                "status": version.get("status", "draft"),
+                "version": version.get("version", 1),
+                "is_root": False,
+                "is_active": version["id"] == active,
+                "is_selected": version["id"] in selected,
+            }
+        )
+
+    dump_output(
+        {
+            "ok": True,
+            "op": "tree",
+            "session_id": session["session_id"],
+            "active_version_id": active,
+            "selected_version_ids": session.get("selected_version_ids", []),
+            "nodes": nodes,
+            "edges": session.get("edges", []),
+        }
+    )
+
+
+def cmd_switch(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+    session = load_session(store_dir, args.session_id)
+
+    _ = get_version(session, args.version_id)
+    previous = session.get("active_version_id", "")
     now = now_iso()
-    session["active_solution_id"] = args.solution_id
-    session["updated_at"] = now
+    session["active_version_id"] = args.version_id
+
     session.setdefault("history", []).append(
         {
             "op": "switch",
             "time": now,
             "from": previous,
-            "to": args.solution_id,
+            "to": args.version_id,
         }
     )
 
-    write_json_file(target, session)
+    applied_paths: List[Dict[str, str]] = []
+    if args.workspace_dir:
+        workspace = Path(args.workspace_dir).expanduser()
+        applied_paths = apply_versions_to_workspace(
+            store_dir=store_dir,
+            session=session,
+            version_ids=[args.version_id],
+            workspace_dir=workspace,
+            mode="active",
+        )
+        session["history"].append(
+            {
+                "op": "apply",
+                "time": now_iso(),
+                "mode": "active",
+                "workspace_dir": str(workspace),
+                "version_ids": [args.version_id],
+                "note": "switch 后自动落地 active 版本",
+            }
+        )
+
+    save_session(store_dir, session)
+
     dump_output(
         {
             "ok": True,
             "op": "switch",
-            "session_id": args.session_id,
-            "active_solution_id": args.solution_id,
-            "previous_solution_id": previous,
+            "session_id": session["session_id"],
+            "active_version_id": args.version_id,
+            "previous_version_id": previous,
+            "applied": applied_paths,
         }
     )
 
 
+def cmd_select(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+    session = load_session(store_dir, args.session_id)
+
+    ids = parse_id_list(args.version_ids)
+    for vid in ids:
+        _ = get_version(session, vid)
+
+    session["selected_version_ids"] = ids
+
+    for version in session["versions"]:
+        if version["id"] in ids:
+            version["status"] = "selected"
+            version["updated_at"] = now_iso()
+        elif version.get("status") == "selected":
+            version["status"] = "draft"
+            version["updated_at"] = now_iso()
+
+    session.setdefault("history", []).append(
+        {
+            "op": "select",
+            "time": now_iso(),
+            "version_ids": ids,
+            "note": args.note or "更新多选版本集合",
+        }
+    )
+
+    save_session(store_dir, session)
+    dump_output(
+        {
+            "ok": True,
+            "op": "select",
+            "session_id": session["session_id"],
+            "selected_version_ids": ids,
+        }
+    )
+
+
 def cmd_refine(args: argparse.Namespace) -> None:
     store_dir = Path(args.store_dir).expanduser()
     ensure_store_dir(store_dir)
+    session = load_session(store_dir, args.session_id)
 
-    target = session_file(store_dir, args.session_id)
-    session = read_json_file(target)
-    solution = find_solution(session, args.solution_id)
+    version = get_version(session, args.version_id)
 
     update_fields = {
+        "parent_id": args.parent_id,
         "title": args.title,
         "summary": args.summary,
         "approach": args.approach,
@@ -259,157 +742,304 @@
         "validation": args.validation,
         "status": args.status,
     }
+
     changed = False
     for key, value in update_fields.items():
         if value is None:
             continue
-        solution[key] = value
+        version[key] = value
         changed = True
 
+    if args.tags is not None:
+        version["tags"] = [item.strip() for item in args.tags.split(",") if item.strip()]
+        changed = True
+
+    if args.artifacts_json or args.artifacts_file:
+        if args.artifacts_json:
+            artifact_raw = args.artifacts_json
+        else:
+            artifact_raw = Path(args.artifacts_file).expanduser().read_text(encoding="utf-8")
+        try:
+            artifacts = json.loads(artifact_raw)
+        except json.JSONDecodeError as exc:
+            err_exit(f"artifacts JSON 解析失败: {exc}")
+        normalized_artifacts = normalize_artifacts(artifacts)
+        version["artifact_files"] = write_version_artifacts(
+            store_dir=store_dir,
+            session_id=session["session_id"],
+            version_id=version["id"],
+            artifacts=normalized_artifacts,
+        )
+        changed = True
+
     if not changed:
         err_exit("refine 至少需要提供一个更新字段")
 
-    now = now_iso()
-    solution["version"] = int(solution.get("version", 1)) + 1
-    solution["updated_at"] = now
-    session["updated_at"] = now
+    # 父子关系校验
+    root_id = session["root_version_id"]
+    parent_id = version.get("parent_id", root_id)
+    if parent_id != root_id and not any(v["id"] == parent_id for v in session["versions"]):
+        err_exit(f"parent_id 不存在: {parent_id}")
+    if parent_id == version["id"]:
+        err_exit("parent_id 不能等于自身 id")
+
+    version["version"] = int(version.get("version", 1)) + 1
+    version["updated_at"] = now_iso()
+
+    update_edges_and_selected(session)
     session.setdefault("history", []).append(
         {
             "op": "refine",
-            "time": now,
-            "solution_id": args.solution_id,
-            "note": args.note or "更新方案细节",
+            "time": now_iso(),
+            "version_id": version["id"],
+            "note": args.note or "精修版本细节",
         }
     )
 
-    write_json_file(target, session)
+    save_session(store_dir, session)
     dump_output(
         {
             "ok": True,
             "op": "refine",
-            "session_id": args.session_id,
-            "active_solution_id": session.get("active_solution_id"),
-            "solution": solution,
+            "session_id": session["session_id"],
+            "active_version_id": session.get("active_version_id", ""),
+            "version": version,
         }
     )
 
 
-def parse_solutions_input(args: argparse.Namespace) -> List[Dict[str, Any]]:
-    if args.solutions_json:
-        raw = args.solutions_json
-    elif args.solutions_file:
-        raw = Path(args.solutions_file).expanduser().read_text(encoding="utf-8")
-    else:
-        err_exit("save 需要传入 --solutions-json 或 --solutions-file")
-
-    try:
-        parsed = json.loads(raw)
-    except json.JSONDecodeError as exc:
-        err_exit(f"solutions JSON 解析失败: {exc}")
-
-    if not isinstance(parsed, list) or not parsed:
-        err_exit("solutions 必须是非空数组")
-
-    normalized: List[Dict[str, Any]] = []
-    seen = set()
-    for idx, item in enumerate(parsed, start=1):
-        if not isinstance(item, dict):
-            err_exit("solutions 数组元素必须是对象")
-        fallback_id = f"D{idx}"
-        solution = normalize_solution(item, fallback_id=fallback_id)
-        if solution["id"] in seen:
-            err_exit(f"solutions 存在重复 id: {solution['id']}")
-        seen.add(solution["id"])
-        normalized.append(solution)
-    return normalized
-
-
 def cmd_save(args: argparse.Namespace) -> None:
     store_dir = Path(args.store_dir).expanduser()
     ensure_store_dir(store_dir)
 
-    target = session_file(store_dir, args.session_id)
-    solutions = parse_solutions_input(args)
+    raw_versions = parse_versions_input(args)
     now = now_iso()
 
+    target = session_file(store_dir, args.session_id)
     if target.exists():
-        session = read_json_file(target)
-        old_map = {item.get("id"): item for item in session.get("solutions", [])}
-        merged_solutions: List[Dict[str, Any]] = []
-        for solution in solutions:
-            old = old_map.get(solution["id"])
-            if old:
-                old_snapshot = {
-                    "title": old.get("title"),
-                    "summary": old.get("summary"),
-                    "approach": old.get("approach"),
-                    "cost": old.get("cost"),
-                    "risk": old.get("risk"),
-                    "validation": old.get("validation"),
-                    "status": old.get("status"),
-                }
-                new_snapshot = {
-                    "title": solution.get("title"),
-                    "summary": solution.get("summary"),
-                    "approach": solution.get("approach"),
-                    "cost": solution.get("cost"),
-                    "risk": solution.get("risk"),
-                    "validation": solution.get("validation"),
-                    "status": solution.get("status"),
-                }
-                if old_snapshot == new_snapshot:
-                    solution["version"] = int(old.get("version", 1))
-                    solution["updated_at"] = old.get("updated_at", now)
-                else:
-                    solution["version"] = int(old.get("version", 1)) + 1
-                    solution["updated_at"] = now
-            else:
-                solution["version"] = 1
-                solution["updated_at"] = now
-            merged_solutions.append(solution)
-        session["solutions"] = merged_solutions
-        session["question"] = args.question or session.get("question", "")
-        session["updated_at"] = now
+        session = load_session(store_dir, args.session_id)
     else:
         session = {
             "session_id": args.session_id,
             "question": args.question or "",
             "created_at": now,
             "updated_at": now,
-            "active_solution_id": "",
-            "solutions": solutions,
+            "root_version_id": "R0",
+            "active_version_id": "",
+            "selected_version_ids": [],
+            "versions": [],
+            "edges": [],
             "history": [],
         }
 
-    active_solution_id = args.active_solution_id or session.get("active_solution_id") or solutions[0]["id"]
-    if not any(item["id"] == active_solution_id for item in solutions):
-        err_exit(f"active_solution_id 不存在: {active_solution_id}")
-    session["active_solution_id"] = active_solution_id
+    root_id = session["root_version_id"]
+    old_map = {v["id"]: v for v in session["versions"]}
+    new_map: Dict[str, Dict[str, Any]] = {}
+
+    for idx, raw in enumerate(raw_versions, start=1):
+        if not isinstance(raw, dict):
+            err_exit("versions 数组元素必须是对象")
+
+        version = normalize_version(raw, fallback_id=f"V{idx}", parent_default=root_id, now=now)
+        version_id = version["id"]
+        if version_id in new_map:
+            err_exit(f"versions 存在重复 id: {version_id}")
+
+        old = old_map.get(version_id)
+
+        # artifacts 输入优先，否则沿用旧版本
+        if "artifacts" in version:
+            version["artifact_files"] = write_version_artifacts(
+                store_dir=store_dir,
+                session_id=session["session_id"],
+                version_id=version_id,
+                artifacts=version.pop("artifacts"),
+            )
+        elif old:
+            version["artifact_files"] = old.get("artifact_files", [])
+        else:
+            version["artifact_files"] = version.get("artifact_files", [])
 
+        # 基础时间字段
+        if old:
+            version["created_at"] = old.get("created_at", now)
+            if snapshot_version(version) == snapshot_version(old):
+                version["version"] = int(old.get("version", 1))
+                version["updated_at"] = old.get("updated_at", now)
+            else:
+                version["version"] = int(old.get("version", 1)) + 1
+                version["updated_at"] = now
+        else:
+            version["created_at"] = now
+            version["updated_at"] = now
+            version["version"] = max(1, int(version.get("version", 1)))
+
+        new_map[version_id] = version
+
+    # replace_all: 未传入的旧版本直接移除；默认 merge 保留
+    if args.replace_all:
+        merged_versions = list(new_map.values())
+    else:
+        merged_versions = []
+        for old_version in session["versions"]:
+            if old_version["id"] in new_map:
+                merged_versions.append(new_map.pop(old_version["id"]))
+            else:
+                merged_versions.append(old_version)
+        merged_versions.extend(new_map.values())
+
+    # parent 关系校验
+    valid_ids = {v["id"] for v in merged_versions}
+    for version in merged_versions:
+        parent_id = version.get("parent_id", root_id) or root_id
+        if parent_id == version["id"]:
+            err_exit(f"parent_id 不能等于自身: {version['id']}")
+        if parent_id != root_id and parent_id not in valid_ids:
+            err_exit(f"parent_id 不存在: {parent_id} (version={version['id']})")
+
+    session["versions"] = merged_versions
+    if args.question is not None:
+        session["question"] = args.question
+
+    active_version_id = args.active_version_id or session.get("active_version_id", "")
+    if not active_version_id and merged_versions:
+        active_version_id = merged_versions[0]["id"]
+    if active_version_id and not any(v["id"] == active_version_id for v in merged_versions):
+        err_exit(f"active_version_id 不存在: {active_version_id}")
+    session["active_version_id"] = active_version_id
+
+    if args.selected_version_ids:
+        selected = parse_id_list(args.selected_version_ids)
+        for vid in selected:
+            if vid not in valid_ids:
+                err_exit(f"selected_version_ids 存在非法 id: {vid}")
+        session["selected_version_ids"] = selected
+
+    update_edges_and_selected(session)
     session.setdefault("history", []).append(
         {
             "op": "save",
-            "time": now,
-            "count": len(solutions),
-            "note": args.note or "批量保存方案",
+            "time": now_iso(),
+            "count": len(raw_versions),
+            "replace_all": args.replace_all,
+            "note": args.note or "批量保存版本",
         }
     )
 
-    write_json_file(target, session)
+    save_session(store_dir, session)
     dump_output(
         {
             "ok": True,
             "op": "save",
             "session_id": session["session_id"],
-            "active_solution_id": session["active_solution_id"],
-            "solution_count": len(solutions),
+            "active_version_id": session.get("active_version_id", ""),
+            "selected_version_ids": session.get("selected_version_ids", []),
+            "version_count": len(session["versions"]),
             "session_file": str(target),
         }
     )
 
 
+def cmd_branch(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+    session = load_session(store_dir, args.session_id)
+
+    if args.count < 1:
+        err_exit("branch count 不能小于 1")
+
+    parent_id = args.from_version_id or session.get("active_version_id", "") or session["root_version_id"]
+    if parent_id != session["root_version_id"]:
+        parent_version = get_version(session, parent_id)
+    else:
+        parent_version = None
+
+    new_ids = next_version_ids(session, args.count)
+    now = now_iso()
+    new_versions: List[Dict[str, Any]] = []
+
+    for idx, version_id in enumerate(new_ids, start=1):
+        item = build_placeholder_version(version_id, parent_id, now)
+        item["title"] = f"{args.title_prefix}{idx}" if args.title_prefix else f"候选版本 {version_id}"
+        item["summary"] = args.summary_template or "待补充"
+
+        if args.copy_artifacts and parent_version is not None:
+            item["artifact_files"] = copy_version_artifacts(
+                store_dir=store_dir,
+                session_id=session["session_id"],
+                from_version_id=parent_version["id"],
+                to_version_id=version_id,
+            )
+
+        new_versions.append(item)
+
+    session["versions"].extend(new_versions)
+    update_edges_and_selected(session)
+    session.setdefault("history", []).append(
+        {
+            "op": "branch",
+            "time": now_iso(),
+            "from_version_id": parent_id,
+            "new_version_ids": [v["id"] for v in new_versions],
+            "copy_artifacts": args.copy_artifacts,
+            "note": args.note or "批量生成分支版本",
+        }
+    )
+
+    save_session(store_dir, session)
+    dump_output(
+        {
+            "ok": True,
+            "op": "branch",
+            "session_id": session["session_id"],
+            "from_version_id": parent_id,
+            "new_version_ids": [v["id"] for v in new_versions],
+            "version_count": len(session["versions"]),
+        }
+    )
+
+
+def cmd_apply(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+
+    session = load_session(store_dir, args.session_id)
+    version_ids = resolve_version_ids_for_apply(session, args.version_ids)
+
+    workspace = Path(args.workspace_dir).expanduser()
+    applied = apply_versions_to_workspace(
+        store_dir=store_dir,
+        session=session,
+        version_ids=version_ids,
+        workspace_dir=workspace,
+        mode=args.mode,
+    )
+
+    session.setdefault("history", []).append(
+        {
+            "op": "apply",
+            "time": now_iso(),
+            "mode": args.mode,
+            "workspace_dir": str(workspace),
+            "version_ids": version_ids,
+            "note": args.note or "版本落地",
+        }
+    )
+
+    save_session(store_dir, session)
+    dump_output(
+        {
+            "ok": True,
+            "op": "apply",
+            "session_id": session["session_id"],
+            "mode": args.mode,
+            "applied": applied,
+        }
+    )
+
+
 def build_parser() -> argparse.ArgumentParser:
-    parser = argparse.ArgumentParser(description="Divergent 模式会话管理工具")
+    parser = argparse.ArgumentParser(description="Divergent 多版本生成引擎")
     parser.add_argument(
         "--store-dir",
         default=str(default_store_dir()),
@@ -417,47 +1047,97 @@
     )
     subparsers = parser.add_subparsers(dest="command", required=True)
 
-    new_parser = subparsers.add_parser("new", help="创建新会话并初始化占位方案")
+    # new
+    new_parser = subparsers.add_parser("new", help="创建新会话并初始化多个候选版本")
     new_parser.add_argument("--session-id", help="会话 ID，不传则自动生成")
     new_parser.add_argument("--question", required=True, help="原始问题")
-    new_parser.add_argument("--count", type=int, default=5, help="初始化方案数量，默认 5")
+    new_parser.add_argument("--count", type=int, default=5, help="初始化版本数量，默认 5")
     new_parser.set_defaults(func=cmd_new)
 
+    # list
     list_parser = subparsers.add_parser("list", help="列出会话")
     list_parser.set_defaults(func=cmd_list)
 
-    show_parser = subparsers.add_parser("show", help="查看会话或单个方案")
+    # show
+    show_parser = subparsers.add_parser("show", help="查看会话或单个版本")
     show_parser.add_argument("--session-id", required=True, help="会话 ID")
-    show_parser.add_argument("--solution-id", help="方案 ID，不传则返回整会话")
+    show_parser.add_argument("--version-id", help="版本 ID，不传则返回整会话")
     show_parser.set_defaults(func=cmd_show)
 
-    switch_parser = subparsers.add_parser("switch", help="切换激活方案")
+    # tree
+    tree_parser = subparsers.add_parser("tree", help="导出树形结构数据（节点+边）")
+    tree_parser.add_argument("--session-id", required=True, help="会话 ID")
+    tree_parser.set_defaults(func=cmd_tree)
+
+    # switch
+    switch_parser = subparsers.add_parser("switch", help="切换激活版本")
     switch_parser.add_argument("--session-id", required=True, help="会话 ID")
-    switch_parser.add_argument("--solution-id", required=True, help="目标方案 ID")
+    switch_parser.add_argument("--version-id", required=True, help="目标版本 ID")
+    switch_parser.add_argument("--workspace-dir", help="可选：切换后自动落地到该目录 (.divergent_active)")
     switch_parser.set_defaults(func=cmd_switch)
 
-    refine_parser = subparsers.add_parser("refine", help="精修指定方案")
+    # select
+    select_parser = subparsers.add_parser("select", help="设置多选版本集合")
+    select_parser.add_argument("--session-id", required=True, help="会话 ID")
+    select_parser.add_argument("--version-ids", required=True, help="逗号分隔版本 ID，如 V1,V3")
+    select_parser.add_argument("--note", help="变更备注")
+    select_parser.set_defaults(func=cmd_select)
+
+    # refine
+    refine_parser = subparsers.add_parser("refine", help="精修单个版本")
     refine_parser.add_argument("--session-id", required=True, help="会话 ID")
-    refine_parser.add_argument("--solution-id", required=True, help="方案 ID")
-    refine_parser.add_argument("--title", help="方案标题")
-    refine_parser.add_argument("--summary", help="方案摘要")
+    refine_parser.add_argument("--version-id", required=True, help="版本 ID")
+    refine_parser.add_argument("--parent-id", help="父版本 ID，可用于调整树关系")
+    refine_parser.add_argument("--title", help="版本标题")
+    refine_parser.add_argument("--summary", help="版本摘要")
     refine_parser.add_argument("--approach", help="实施路径")
     refine_parser.add_argument("--cost", help="成本评估")
     refine_parser.add_argument("--risk", help="风险评估")
     refine_parser.add_argument("--validation", help="验证方法")
-    refine_parser.add_argument("--status", help="状态，例如 draft/selected/archived")
+    refine_parser.add_argument("--status", help="状态，例如 draft/selected/applied/archived")
+    refine_parser.add_argument("--tags", help="标签，逗号分隔")
+    refine_parser.add_argument("--artifacts-json", help="产物数组 JSON 字符串")
+    refine_parser.add_argument("--artifacts-file", help="产物数组 JSON 文件路径")
     refine_parser.add_argument("--note", help="变更备注")
     refine_parser.set_defaults(func=cmd_refine)
 
-    save_parser = subparsers.add_parser("save", help="批量保存方案（用于自动生成后落库）")
+    # save
+    save_parser = subparsers.add_parser("save", help="批量保存多版本（支持产物入库）")
     save_parser.add_argument("--session-id", required=True, help="会话 ID")
     save_parser.add_argument("--question", help="原问题（不传则保持原值）")
-    save_parser.add_argument("--active-solution-id", help="激活方案 ID")
-    save_parser.add_argument("--solutions-json", help="方案数组 JSON 字符串")
-    save_parser.add_argument("--solutions-file", help="方案数组 JSON 文件路径")
+    save_parser.add_argument("--active-version-id", help="激活版本 ID")
+    save_parser.add_argument("--selected-version-ids", help="多选版本 ID，逗号分隔")
+    save_parser.add_argument("--versions-json", help="版本数组 JSON 字符串")
+    save_parser.add_argument("--versions-file", help="版本数组 JSON 文件路径")
+    save_parser.add_argument("--replace-all", action="store_true", help="覆盖会话中的全部版本")
     save_parser.add_argument("--note", help="保存备注")
     save_parser.set_defaults(func=cmd_save)
 
+    # branch
+    branch_parser = subparsers.add_parser("branch", help="从指定版本批量生成分支版本")
+    branch_parser.add_argument("--session-id", required=True, help="会话 ID")
+    branch_parser.add_argument("--from-version-id", help="父版本 ID，不传默认当前 active")
+    branch_parser.add_argument("--count", type=int, default=3, help="生成分支数量，默认 3")
+    branch_parser.add_argument("--title-prefix", default="分支版本-", help="分支标题前缀")
+    branch_parser.add_argument("--summary-template", help="分支摘要模板")
+    branch_parser.add_argument("--copy-artifacts", action="store_true", help="复制父版本产物作为初始落地内容")
+    branch_parser.add_argument("--note", help="分支备注")
+    branch_parser.set_defaults(func=cmd_branch)
+
+    # apply
+    apply_parser = subparsers.add_parser("apply", help="将版本产物落地到工作目录")
+    apply_parser.add_argument("--session-id", required=True, help="会话 ID")
+    apply_parser.add_argument("--workspace-dir", required=True, help="工作目录")
+    apply_parser.add_argument("--version-ids", help="逗号分隔版本 ID；不传则优先 selected，再回退 active")
+    apply_parser.add_argument(
+        "--mode",
+        choices=["multi", "active"],
+        default="multi",
+        help="multi: 每个版本独立落地到 .divergent_versions；active: 单版本落地到 .divergent_active",
+    )
+    apply_parser.add_argument("--note", help="落地备注")
+    apply_parser.set_defaults(func=cmd_apply)
+
     return parser
 
 
```

## 安装执行记录
1. 执行 `./scripts/install_local_skills.sh --force`。
2. 输出为三项 `已覆盖安装`，目标目录：`/Users/didi/.codex/skills`。
3. 安装后验证命令：
- `python3 ~/.codex/skills/thinking-divergent/scripts/divergent_session.py --help`
- 已显示新命令集（包含 `tree/select/branch/apply`）。

## 测试用例
### TC-001 多版本会话创建
- 类型：功能测试
- 优先级：高
- 关联模块：`new`
- 操作步骤：
1. `new --session-id dv_engine_001 --question "ai-ppt 生成多版本大纲" --count 3`
- 预期结果：
- 返回 `active_version_id=V1`，`version_count=3`。
- 是否通过：通过

### TC-002 批量写入真实版本与产物
- 类型：功能测试
- 优先级：高
- 关联模块：`save`
- 操作步骤：
1. 准备包含 `artifacts` 的 `/tmp/dv_engine_versions.json`。
2. `save --session-id dv_engine_001 --active-version-id V2 --versions-file /tmp/dv_engine_versions.json`
- 预期结果：
- 会话版本更新为真实数据。
- 每个版本产物写入 `store_dir/<session_id>_artifacts/<version_id>/`。
- 是否通过：通过

### TC-003 分支生成与多选
- 类型：功能测试
- 优先级：高
- 关联模块：`branch`、`select`
- 操作步骤：
1. `branch --session-id dv_engine_001 --from-version-id V2 --count 2 --copy-artifacts`
2. `select --session-id dv_engine_001 --version-ids V1,V3,V4`
- 预期结果：
- 生成 `V4`、`V5`，父节点为 `V2`。
- `selected_version_ids` 更新为 `V1,V3,V4`。
- 是否通过：通过

### TC-004 树结构导出
- 类型：功能测试
- 优先级：高
- 关联模块：`tree`
- 操作步骤：
1. `tree --session-id dv_engine_001`
- 预期结果：
- 返回 `nodes` 与 `edges`。
- 节点包含 `is_active`、`is_selected` 标记，可用于前端点击切换。
- 是否通过：通过

### TC-005 多选批量落地与激活切换落地
- 类型：功能测试
- 优先级：高
- 关联模块：`apply`、`switch`
- 操作步骤：
1. `apply --session-id dv_engine_001 --workspace-dir /tmp/dv-engine-workspace --mode multi`
2. `switch --session-id dv_engine_001 --version-id V3 --workspace-dir /tmp/dv-engine-workspace`
- 预期结果：
- 多选版本落地到 `.divergent_versions/dv_engine_001/<version_id>/`。
- 激活版本落地到 `.divergent_active/dv_engine_001/`。
- 是否通过：通过

### TC-006 安装目录引擎可用
- 类型：安装验证
- 优先级：中
- 关联模块：`~/.codex/skills/thinking-divergent/scripts/divergent_session.py`
- 操作步骤：
1. `python3 ~/.codex/skills/thinking-divergent/scripts/divergent_session.py --store-dir /tmp/dv-engine-install-check new --session-id dv_install_engine --question "安装后多版本引擎验证" --count 3`
2. `python3 ~/.codex/skills/thinking-divergent/scripts/divergent_session.py --store-dir /tmp/dv-engine-install-check tree --session-id dv_install_engine`
- 预期结果：
- 可创建会话并输出树结构。
- 是否通过：通过
