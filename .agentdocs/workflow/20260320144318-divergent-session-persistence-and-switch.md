# thinking-divergent 多方案会话持久化与切换实现

## 背景与目标
- 用户希望 `thinking-divergent` 在每次处理问题时自动提出多个方案，并且方案可保存与随时切换。
- 本次实现“生成-保存-切换-精修-批量落库”的完整闭环，避免方案在多轮对话中丢失。

## 约束与原则
- 保持当前仓库轻量，不引入第三方依赖。
- 使用标准 Codex Skill 结构，确保安装后可直接运行。
- 所有变更记录使用 `diff` 格式完整留痕。

## 阶段与 TODO
- [x] 新增 `divergent_session.py` 会话管理脚本。
- [x] 新增仓库包装脚本 `scripts/divergent_session.sh`。
- [x] 更新 `thinking-divergent` 的 SKILL 规则，强制会话化流程。
- [x] 更新 prompt 文档，补充会话管理说明。
- [x] 覆盖安装到 `~/.codex/skills` 并验证脚本可执行。
- [x] 完成端到端命令测试（new/list/show/switch/refine/save）。

## 关键风险
- `session_id` 默认按秒生成，若同秒内重复创建且未显式指定会话 ID，可能冲突。
- `save` 为批量覆盖型更新，调用方需保证 `solutions` 数组完整性。

## 当前进展
- `thinking-divergent` 已支持：`new/list/show/switch/refine/save`。
- 默认会话目录为：`~/.codex/skills-data/thinking-divergent/sessions`。
- 已覆盖安装并验证安装目录脚本：`~/.codex/skills/thinking-divergent/scripts/divergent_session.py`。

## 代码变更
- AGENTS.md
```diff
--- /tmp/AGENTS.prev	2026-03-20 14:45:26
+++ AGENTS.md	2026-03-20 14:43:31
@@ -9,7 +9,9 @@
 - `prompt-skills/logical.md`：逻辑推理模式。
 - `prompt-skills/critic.md`：批判评估模式。
 - `scripts/use_skill.sh`：按模式输出组合 Prompt 的切换入口。
+- `scripts/divergent_session.sh`：发散模式会话管理包装脚本，统一入口支持 `new/list/show/switch/refine/save`。
 - `skills/thinking-divergent/SKILL.md`：Codex 可安装的发散创意技能。
+- `skills/thinking-divergent/scripts/divergent_session.py`：发散模式多方案会话持久化与切换工具。
 - `skills/thinking-logical/SKILL.md`：Codex 可安装的逻辑推理技能。
 - `skills/thinking-critic/SKILL.md`：Codex 可安装的批判评估技能。
 - `scripts/install_local_skills.sh`：将本地技能安装到 `~/.codex/skills` 的入口脚本。
@@ -17,3 +19,4 @@
 ## 项目新认知记录
 - `2026-03-13 13:09:07`：项目从空仓库扩展为“思维模型 Prompt Skill 工具包”，支持 `divergent`、`logical`、`critic` 三种可切换模式，并提供脚本化拼装入口。
 - `2026-03-13 13:23:09`：新增 3 个标准 Codex Skill（`thinking-divergent`、`thinking-logical`、`thinking-critic`），并完成本地安装与目录级验证。
+- `2026-03-20 14:43:18`：为 `thinking-divergent` 增加会话化能力，支持自动多方案保存、激活方案切换、单方案精修与批量落库。
```

- .agentdocs/index.md
```diff
--- /tmp/agentdocs_index.prev	2026-03-20 14:45:26
+++ .agentdocs/index.md	2026-03-20 14:43:41
@@ -1,6 +1,7 @@
 # Agent 文档索引
 
 ## 当前变更文档
+`workflow/20260320144318-divergent-session-persistence-and-switch.md` - 为 thinking-divergent 增加多方案会话持久化、方案切换与精修机制。
 `workflow/20260313132309-install-codex-thinking-skills.md` - 将三种思维模型封装为标准 Codex Skill，并完成本地安装验证。
 `workflow/20260313130907-thinking-model-skills.md` - 新增可切换思维模型 Prompt Skills（divergent/logical/critic）与脚本入口。
 
@@ -11,6 +12,9 @@
 ## 关键记忆
 - 仓库已内置三种思维模型：`divergent`、`logical`、`critic`。
 - 使用 `scripts/use_skill.sh <mode> [task]` 可以快速拼装可执行 Prompt。
+- `thinking-divergent` 已支持会话化管理：`new/list/show/switch/refine/save`。
+- 默认会话目录：`~/.codex/skills-data/thinking-divergent/sessions`。
+- 包装脚本：`scripts/divergent_session.sh`。
 - 使用 `scripts/install_local_skills.sh` 可将本地 skill 安装到 `~/.codex/skills`。
 - 安装后可在对话中显式调用：`$thinking-divergent`、`$thinking-logical`、`$thinking-critic`。
 - 每次变更都必须同步更新本索引与 `AGENTS.md`。
```

- prompt-skills/divergent.md
```diff
--- /tmp/prompt_skills_divergent.prev	2026-03-20 14:45:26
+++ prompt-skills/divergent.md	2026-03-20 14:42:30
@@ -8,9 +8,11 @@
 2. 强制跨象限：至少覆盖“低成本/高收益”“高成本/高壁垒”两种方向。
 3. 鼓励反直觉选项：至少包含一个逆常规方案。
 4. 每个方案包含价值、代价、验证方式。
+5. 会话化管理：每次输出后保存所有候选方案，并支持随时切换激活方案继续深化。
 
 ## 输出模板
 1. 问题重述（1-2句）
 2. 方案清单（至少5项）
 3. 方案对比表（价值/成本/风险/验证）
-4. 推荐优先级（Top 2）与试点步骤
+4. 当前会话标识（`session_id`）与激活方案（`active_solution_id`）
+5. 推荐优先级（Top 2）与试点步骤
```

- prompt-skills/README.md
```diff
--- /tmp/prompt_skills_README.prev	2026-03-20 14:45:26
+++ prompt-skills/README.md	2026-03-20 14:42:38
@@ -25,6 +25,14 @@
 - `$thinking-logical`：例如“用逻辑推理模式定位慢查询根因”。
 - `$thinking-critic`：例如“用批判评估模式审查这次发布方案”。
 
+`$thinking-divergent` 还支持会话管理（多方案保存与切换）：
+```bash
+./scripts/divergent_session.sh new --question "我要解决的核心问题" --count 5
+./scripts/divergent_session.sh list
+./scripts/divergent_session.sh switch --session-id dv_20260320110000 --solution-id D2
+./scripts/divergent_session.sh refine --session-id dv_20260320110000 --solution-id D2 --summary "补充方案摘要"
+```
+
 ## 手动拼装方式
 1. 固定加载 `base.md` 作为通用行为约束。
 2. 按任务类型追加一个模式文件。
```

- skills/thinking-divergent/SKILL.md
```diff
--- /tmp/thinking_divergent_SKILL.prev	2026-03-20 14:45:26
+++ skills/thinking-divergent/SKILL.md	2026-03-20 14:41:35
@@ -1,24 +1,51 @@
 ---
 name: thinking-divergent
-description: 发散创意思维模型技能。用于用户要求头脑风暴、创意探索、跨领域联想、生成多候选方案时触发。关键词包括发散、脑暴、创意、多方案、备选方向。
+description: 发散创意思维模型技能。用于用户要求头脑风暴、创意探索、跨领域联想、生成多候选方案并保存切换时触发。关键词包括发散、脑暴、创意、多方案、备选方向、切换方案、保留方案。
 ---
 
 # 发散创意执行规范
 
-1. 先重述问题与约束，避免偏题。
-2. 至少提出 5 个候选方案，先发散后收敛。
-3. 强制覆盖不同成本象限：
-- 至少 2 个低成本快速试点方案。
-- 至少 2 个高壁垒中长期方案。
-4. 每个方案必须包含：
+1. 先识别当前请求属于哪类操作：`new`、`list`、`show`、`switch`、`refine`。
+2. 对于新问题，必须自动生成不少于 5 个候选方案。
+3. 每个方案必须包含：
+- `id`（如 `D1`）
 - 核心想法
 - 价值收益
 - 实施成本
 - 主要风险
 - 最小验证实验
-5. 最后给出 Top 2 推荐，并说明取舍理由。
+4. 每次输出后都要保存会话状态，确保方案不会被覆盖丢失。
+5. 如果用户要求“切换到某方案”，先切换激活方案，再继续回答。
 
-# 输出结构
+# 会话工具
+
+工具脚本路径（安装后）：
+`$CODEX_HOME/skills/thinking-divergent/scripts/divergent_session.py`
+
+仓库开发态可用包装脚本：
+`./scripts/divergent_session.sh`
+
+常用命令：
+```bash
+./scripts/divergent_session.sh new --question "要解决的问题" --count 5
+./scripts/divergent_session.sh list
+./scripts/divergent_session.sh show --session-id dv_20260320110000
+./scripts/divergent_session.sh switch --session-id dv_20260320110000 --solution-id D3
+./scripts/divergent_session.sh refine --session-id dv_20260320110000 --solution-id D3 --summary "补充摘要"
+```
+
+批量保存自动生成方案：
+```bash
+./scripts/divergent_session.sh save \
+  --session-id dv_20260320110000 \
+  --question "要解决的问题" \
+  --active-solution-id D1 \
+  --solutions-file /tmp/solutions.json
+```
+
+# 强制输出结构
+- `session_id`
+- `active_solution_id`
 - 目标与约束
 - 方案清单（>=5）
 - 对比结论
```

- scripts/divergent_session.sh
```diff
diff --git a/scripts/divergent_session.sh b/scripts/divergent_session.sh
new file mode 100755
index 0000000..422e13e
--- /dev/null
+++ b/scripts/divergent_session.sh
@@ -0,0 +1,19 @@
+#!/usr/bin/env bash
+set -euo pipefail
+
+ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
+LOCAL_TOOL="${ROOT_DIR}/skills/thinking-divergent/scripts/divergent_session.py"
+INSTALLED_TOOL="${CODEX_HOME:-$HOME/.codex}/skills/thinking-divergent/scripts/divergent_session.py"
+
+if [[ -f "${LOCAL_TOOL}" ]]; then
+  python3 "${LOCAL_TOOL}" "$@"
+  exit 0
+fi
+
+if [[ -f "${INSTALLED_TOOL}" ]]; then
+  python3 "${INSTALLED_TOOL}" "$@"
+  exit 0
+fi
+
+echo "错误: 未找到 divergent_session.py，请先安装 thinking-divergent skill" >&2
+exit 1
```

- skills/thinking-divergent/scripts/divergent_session.py
```diff
diff --git a/skills/thinking-divergent/scripts/divergent_session.py b/skills/thinking-divergent/scripts/divergent_session.py
new file mode 100755
index 0000000..59f79fd
--- /dev/null
+++ b/skills/thinking-divergent/scripts/divergent_session.py
@@ -0,0 +1,471 @@
+#!/usr/bin/env python3
+"""Divergent 模式会话管理工具。
+
+功能：
+1. 创建新会话并初始化多方案占位。
+2. 保存方案内容并维护激活方案。
+3. 支持列出、查看、切换、精修方案。
+"""
+
+from __future__ import annotations
+
+import argparse
+import json
+import os
+import sys
+from datetime import datetime
+from pathlib import Path
+from typing import Any, Dict, List
+
+
+def now_iso() -> str:
+    """返回本地时区 ISO 时间字符串。"""
+    return datetime.now().astimezone().replace(microsecond=0).isoformat()
+
+
+def default_store_dir() -> Path:
+    """返回默认存储目录。"""
+    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser()
+    return codex_home / "skills-data" / "thinking-divergent" / "sessions"
+
+
+def err_exit(message: str) -> None:
+    """统一错误输出并退出。"""
+    print(f"错误: {message}", file=sys.stderr)
+    raise SystemExit(1)
+
+
+def ensure_store_dir(store_dir: Path) -> None:
+    store_dir.mkdir(parents=True, exist_ok=True)
+
+
+def session_file(store_dir: Path, session_id: str) -> Path:
+    return store_dir / f"{session_id}.json"
+
+
+def read_json_file(path: Path) -> Dict[str, Any]:
+    try:
+        with path.open("r", encoding="utf-8") as fp:
+            return json.load(fp)
+    except FileNotFoundError:
+        err_exit(f"会话不存在: {path}")
+    except json.JSONDecodeError as exc:
+        err_exit(f"会话文件格式错误: {path} ({exc})")
+    return {}
+
+
+def write_json_file(path: Path, payload: Dict[str, Any]) -> None:
+    with path.open("w", encoding="utf-8") as fp:
+        json.dump(payload, fp, ensure_ascii=False, indent=2)
+        fp.write("\n")
+
+
+def build_session_id() -> str:
+    ts = datetime.now().strftime("%Y%m%d%H%M%S")
+    return f"dv_{ts}"
+
+
+def normalize_solution(raw: Dict[str, Any], fallback_id: str = "") -> Dict[str, Any]:
+    solution_id = str(raw.get("id", fallback_id)).strip()
+    if not solution_id:
+        err_exit("方案缺少 id 字段")
+
+    normalized = {
+        "id": solution_id,
+        "title": str(raw.get("title", f"候选方案 {solution_id}")).strip(),
+        "summary": str(raw.get("summary", "待补充")).strip(),
+        "approach": str(raw.get("approach", "待补充")).strip(),
+        "cost": str(raw.get("cost", "待评估")).strip(),
+        "risk": str(raw.get("risk", "待评估")).strip(),
+        "validation": str(raw.get("validation", "待验证")).strip(),
+        "status": str(raw.get("status", "draft")).strip() or "draft",
+        "version": int(raw.get("version", 1)),
+        "updated_at": str(raw.get("updated_at", now_iso())).strip(),
+    }
+
+    if normalized["version"] < 1:
+        normalized["version"] = 1
+    return normalized
+
+
+def build_placeholder_solution(index: int, now: str) -> Dict[str, Any]:
+    solution_id = f"D{index}"
+    return {
+        "id": solution_id,
+        "title": f"候选方案 {solution_id}",
+        "summary": "待补充",
+        "approach": "待补充",
+        "cost": "待评估",
+        "risk": "待评估",
+        "validation": "待验证",
+        "status": "draft",
+        "version": 1,
+        "updated_at": now,
+    }
+
+
+def load_session(store_dir: Path, session_id: str) -> Dict[str, Any]:
+    return read_json_file(session_file(store_dir, session_id))
+
+
+def dump_output(payload: Dict[str, Any]) -> None:
+    print(json.dumps(payload, ensure_ascii=False, indent=2))
+
+
+def cmd_new(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+
+    if args.count < 2:
+        err_exit("count 不能小于 2")
+
+    now = now_iso()
+    session_id = args.session_id or build_session_id()
+    target = session_file(store_dir, session_id)
+    if target.exists():
+        err_exit(f"会话已存在: {session_id}")
+
+    solutions = [build_placeholder_solution(i, now) for i in range(1, args.count + 1)]
+    payload = {
+        "session_id": session_id,
+        "question": args.question,
+        "created_at": now,
+        "updated_at": now,
+        "active_solution_id": solutions[0]["id"],
+        "solutions": solutions,
+        "history": [
+            {
+                "op": "new",
+                "time": now,
+                "count": args.count,
+                "note": "初始化会话并创建占位方案",
+            }
+        ],
+    }
+    write_json_file(target, payload)
+    dump_output(
+        {
+            "ok": True,
+            "op": "new",
+            "session_id": session_id,
+            "active_solution_id": payload["active_solution_id"],
+            "session_file": str(target),
+            "solution_count": len(solutions),
+        }
+    )
+
+
+def cmd_list(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+
+    sessions: List[Dict[str, Any]] = []
+    for path in sorted(store_dir.glob("*.json")):
+        try:
+            data = read_json_file(path)
+            sessions.append(
+                {
+                    "session_id": data.get("session_id", path.stem),
+                    "question": data.get("question", ""),
+                    "active_solution_id": data.get("active_solution_id", ""),
+                    "updated_at": data.get("updated_at", ""),
+                    "solution_count": len(data.get("solutions", [])),
+                    "session_file": str(path),
+                }
+            )
+        except SystemExit:
+            continue
+
+    sessions.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
+    dump_output({"ok": True, "op": "list", "count": len(sessions), "sessions": sessions})
+
+
+def find_solution(session: Dict[str, Any], solution_id: str) -> Dict[str, Any]:
+    for solution in session.get("solutions", []):
+        if solution.get("id") == solution_id:
+            return solution
+    err_exit(f"未找到方案: {solution_id}")
+    return {}
+
+
+def cmd_show(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+    session = load_session(store_dir, args.session_id)
+
+    if args.solution_id:
+        solution = find_solution(session, args.solution_id)
+        dump_output(
+            {
+                "ok": True,
+                "op": "show",
+                "session_id": session.get("session_id"),
+                "active_solution_id": session.get("active_solution_id"),
+                "solution": solution,
+            }
+        )
+        return
+
+    dump_output({"ok": True, "op": "show", "session": session})
+
+
+def cmd_switch(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+
+    target = session_file(store_dir, args.session_id)
+    session = read_json_file(target)
+    _ = find_solution(session, args.solution_id)
+
+    previous = session.get("active_solution_id")
+    now = now_iso()
+    session["active_solution_id"] = args.solution_id
+    session["updated_at"] = now
+    session.setdefault("history", []).append(
+        {
+            "op": "switch",
+            "time": now,
+            "from": previous,
+            "to": args.solution_id,
+        }
+    )
+
+    write_json_file(target, session)
+    dump_output(
+        {
+            "ok": True,
+            "op": "switch",
+            "session_id": args.session_id,
+            "active_solution_id": args.solution_id,
+            "previous_solution_id": previous,
+        }
+    )
+
+
+def cmd_refine(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+
+    target = session_file(store_dir, args.session_id)
+    session = read_json_file(target)
+    solution = find_solution(session, args.solution_id)
+
+    update_fields = {
+        "title": args.title,
+        "summary": args.summary,
+        "approach": args.approach,
+        "cost": args.cost,
+        "risk": args.risk,
+        "validation": args.validation,
+        "status": args.status,
+    }
+    changed = False
+    for key, value in update_fields.items():
+        if value is None:
+            continue
+        solution[key] = value
+        changed = True
+
+    if not changed:
+        err_exit("refine 至少需要提供一个更新字段")
+
+    now = now_iso()
+    solution["version"] = int(solution.get("version", 1)) + 1
+    solution["updated_at"] = now
+    session["updated_at"] = now
+    session.setdefault("history", []).append(
+        {
+            "op": "refine",
+            "time": now,
+            "solution_id": args.solution_id,
+            "note": args.note or "更新方案细节",
+        }
+    )
+
+    write_json_file(target, session)
+    dump_output(
+        {
+            "ok": True,
+            "op": "refine",
+            "session_id": args.session_id,
+            "active_solution_id": session.get("active_solution_id"),
+            "solution": solution,
+        }
+    )
+
+
+def parse_solutions_input(args: argparse.Namespace) -> List[Dict[str, Any]]:
+    if args.solutions_json:
+        raw = args.solutions_json
+    elif args.solutions_file:
+        raw = Path(args.solutions_file).expanduser().read_text(encoding="utf-8")
+    else:
+        err_exit("save 需要传入 --solutions-json 或 --solutions-file")
+
+    try:
+        parsed = json.loads(raw)
+    except json.JSONDecodeError as exc:
+        err_exit(f"solutions JSON 解析失败: {exc}")
+
+    if not isinstance(parsed, list) or not parsed:
+        err_exit("solutions 必须是非空数组")
+
+    normalized: List[Dict[str, Any]] = []
+    seen = set()
+    for idx, item in enumerate(parsed, start=1):
+        if not isinstance(item, dict):
+            err_exit("solutions 数组元素必须是对象")
+        fallback_id = f"D{idx}"
+        solution = normalize_solution(item, fallback_id=fallback_id)
+        if solution["id"] in seen:
+            err_exit(f"solutions 存在重复 id: {solution['id']}")
+        seen.add(solution["id"])
+        normalized.append(solution)
+    return normalized
+
+
+def cmd_save(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+
+    target = session_file(store_dir, args.session_id)
+    solutions = parse_solutions_input(args)
+    now = now_iso()
+
+    if target.exists():
+        session = read_json_file(target)
+        old_map = {item.get("id"): item for item in session.get("solutions", [])}
+        merged_solutions: List[Dict[str, Any]] = []
+        for solution in solutions:
+            old = old_map.get(solution["id"])
+            if old:
+                old_snapshot = {
+                    "title": old.get("title"),
+                    "summary": old.get("summary"),
+                    "approach": old.get("approach"),
+                    "cost": old.get("cost"),
+                    "risk": old.get("risk"),
+                    "validation": old.get("validation"),
+                    "status": old.get("status"),
+                }
+                new_snapshot = {
+                    "title": solution.get("title"),
+                    "summary": solution.get("summary"),
+                    "approach": solution.get("approach"),
+                    "cost": solution.get("cost"),
+                    "risk": solution.get("risk"),
+                    "validation": solution.get("validation"),
+                    "status": solution.get("status"),
+                }
+                if old_snapshot == new_snapshot:
+                    solution["version"] = int(old.get("version", 1))
+                    solution["updated_at"] = old.get("updated_at", now)
+                else:
+                    solution["version"] = int(old.get("version", 1)) + 1
+                    solution["updated_at"] = now
+            else:
+                solution["version"] = 1
+                solution["updated_at"] = now
+            merged_solutions.append(solution)
+        session["solutions"] = merged_solutions
+        session["question"] = args.question or session.get("question", "")
+        session["updated_at"] = now
+    else:
+        session = {
+            "session_id": args.session_id,
+            "question": args.question or "",
+            "created_at": now,
+            "updated_at": now,
+            "active_solution_id": "",
+            "solutions": solutions,
+            "history": [],
+        }
+
+    active_solution_id = args.active_solution_id or session.get("active_solution_id") or solutions[0]["id"]
+    if not any(item["id"] == active_solution_id for item in solutions):
+        err_exit(f"active_solution_id 不存在: {active_solution_id}")
+    session["active_solution_id"] = active_solution_id
+
+    session.setdefault("history", []).append(
+        {
+            "op": "save",
+            "time": now,
+            "count": len(solutions),
+            "note": args.note or "批量保存方案",
+        }
+    )
+
+    write_json_file(target, session)
+    dump_output(
+        {
+            "ok": True,
+            "op": "save",
+            "session_id": session["session_id"],
+            "active_solution_id": session["active_solution_id"],
+            "solution_count": len(solutions),
+            "session_file": str(target),
+        }
+    )
+
+
+def build_parser() -> argparse.ArgumentParser:
+    parser = argparse.ArgumentParser(description="Divergent 模式会话管理工具")
+    parser.add_argument(
+        "--store-dir",
+        default=str(default_store_dir()),
+        help="会话存储目录，默认 ~/.codex/skills-data/thinking-divergent/sessions",
+    )
+    subparsers = parser.add_subparsers(dest="command", required=True)
+
+    new_parser = subparsers.add_parser("new", help="创建新会话并初始化占位方案")
+    new_parser.add_argument("--session-id", help="会话 ID，不传则自动生成")
+    new_parser.add_argument("--question", required=True, help="原始问题")
+    new_parser.add_argument("--count", type=int, default=5, help="初始化方案数量，默认 5")
+    new_parser.set_defaults(func=cmd_new)
+
+    list_parser = subparsers.add_parser("list", help="列出会话")
+    list_parser.set_defaults(func=cmd_list)
+
+    show_parser = subparsers.add_parser("show", help="查看会话或单个方案")
+    show_parser.add_argument("--session-id", required=True, help="会话 ID")
+    show_parser.add_argument("--solution-id", help="方案 ID，不传则返回整会话")
+    show_parser.set_defaults(func=cmd_show)
+
+    switch_parser = subparsers.add_parser("switch", help="切换激活方案")
+    switch_parser.add_argument("--session-id", required=True, help="会话 ID")
+    switch_parser.add_argument("--solution-id", required=True, help="目标方案 ID")
+    switch_parser.set_defaults(func=cmd_switch)
+
+    refine_parser = subparsers.add_parser("refine", help="精修指定方案")
+    refine_parser.add_argument("--session-id", required=True, help="会话 ID")
+    refine_parser.add_argument("--solution-id", required=True, help="方案 ID")
+    refine_parser.add_argument("--title", help="方案标题")
+    refine_parser.add_argument("--summary", help="方案摘要")
+    refine_parser.add_argument("--approach", help="实施路径")
+    refine_parser.add_argument("--cost", help="成本评估")
+    refine_parser.add_argument("--risk", help="风险评估")
+    refine_parser.add_argument("--validation", help="验证方法")
+    refine_parser.add_argument("--status", help="状态，例如 draft/selected/archived")
+    refine_parser.add_argument("--note", help="变更备注")
+    refine_parser.set_defaults(func=cmd_refine)
+
+    save_parser = subparsers.add_parser("save", help="批量保存方案（用于自动生成后落库）")
+    save_parser.add_argument("--session-id", required=True, help="会话 ID")
+    save_parser.add_argument("--question", help="原问题（不传则保持原值）")
+    save_parser.add_argument("--active-solution-id", help="激活方案 ID")
+    save_parser.add_argument("--solutions-json", help="方案数组 JSON 字符串")
+    save_parser.add_argument("--solutions-file", help="方案数组 JSON 文件路径")
+    save_parser.add_argument("--note", help="保存备注")
+    save_parser.set_defaults(func=cmd_save)
+
+    return parser
+
+
+def main() -> None:
+    parser = build_parser()
+    args = parser.parse_args()
+    args.func(args)
+
+
+if __name__ == "__main__":
+    main()
```

## 安装执行记录
1. 执行 `./scripts/install_local_skills.sh --force`。
2. 安装输出为三项 `已覆盖安装`，目标目录：`/Users/didi/.codex/skills`。
3. 安装后验证目录存在：
- `thinking-divergent/scripts/divergent_session.py`

## 测试用例
### TC-001 新建会话并自动初始化多方案
- 类型：功能测试
- 优先级：高
- 关联模块：`divergent_session.py new`
- 前置条件：可写测试目录 `/tmp/divergent-sessions-test`
- 操作步骤：
1. 执行 `./scripts/divergent_session.sh --store-dir /tmp/divergent-sessions-test new --session-id dv_test_001 --question "如何提升用户留存" --count 5`。
- 预期结果：
- 返回 `ok=true`。
- 返回 `active_solution_id=D1`。
- 会话文件包含 5 个方案占位。
- 是否通过：通过

### TC-002 方案切换与精修
- 类型：功能测试
- 优先级：高
- 关联模块：`switch`、`refine`、`show`
- 前置条件：存在 `dv_test_001` 会话
- 操作步骤：
1. 执行 `switch --session-id dv_test_001 --solution-id D3`。
2. 执行 `refine --session-id dv_test_001 --solution-id D3 --title ... --summary ...`。
3. 执行 `show --session-id dv_test_001 --solution-id D3`。
- 预期结果：
- 激活方案切换为 `D3`。
- `D3` 字段更新，`version` 增加。
- 是否通过：通过

### TC-003 批量保存方案
- 类型：功能测试
- 优先级：高
- 关联模块：`save`
- 前置条件：准备 `/tmp/dv_solutions.json`（5 个方案）
- 操作步骤：
1. 执行 `save --session-id dv_test_001 --active-solution-id D3 --solutions-file /tmp/dv_solutions.json`。
2. 执行 `show --session-id dv_test_001` 检查会话。
- 预期结果：
- 方案数组成功持久化。
- `active_solution_id` 保持为 `D3`。
- 历史记录新增 `save` 操作。
- 是否通过：通过

### TC-004 安装目录脚本可执行
- 类型：安装验证
- 优先级：中
- 关联模块：`~/.codex/skills/thinking-divergent/scripts/divergent_session.py`
- 前置条件：已执行 `install_local_skills.sh --force`
- 操作步骤：
1. 执行 `python3 ~/.codex/skills/thinking-divergent/scripts/divergent_session.py --store-dir /tmp/divergent-sessions-install-check new --session-id dv_install_check --question "安装目录功能验证" --count 5`。
- 预期结果：
- 返回 `ok=true`，会话文件创建成功。
- 是否通过：通过
