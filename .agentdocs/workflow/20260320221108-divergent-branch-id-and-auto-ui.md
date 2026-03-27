# thinking-divergent 分支命名与自动 UI 启动修复

## 背景与目标
- 在 `light` 项目测试中发现两类关键问题：
1. 从 `V1` 续写时分支编号不可追溯，仍然是全局 `V4/V5`，且分支内容容易退化为父版本复制。
2. 发散模式下版本管理 UI 仍可能需要手动命令启动。
- 本次目标：
- 分支编号改为层级可追溯（`V1-1`、`V1-2`、`V1-1-1`）。
- 分支续写默认带“新增内容锚点”，避免纯复制。
- 调用引擎命令时自动尝试拉起 UI（无需先手工启动）。

## 约束与原则
- 保持向后兼容：顶层版本仍用 `V1/V2/...`。
- 不引入第三方依赖。
- 所有改动使用 `diff` 记录。

## 阶段与 TODO
- [x] 重构分支 ID 生成逻辑（父子层级命名）。
- [x] 为分支自动写入 `_branch/BRANCH_PLAN.md`，保证分支存在新增内容。
- [x] 引擎入口默认自动 `ensure` UI 启动。
- [x] UI 服务转发时加环境变量，避免递归 ensure。
- [x] 更新技能与说明文档。
- [x] 按仓库规范更新索引与项目认知。

## 关键风险
- 新老 ID 规则并存时，历史会话若包含非常规 ID，分支编号会按“父节点+数字后缀”继续递增。
- 自动 ensure 依赖端口可用；端口被外部占用时会给出提示，不会强杀外部进程。

## 当前进展
- 分支 ID 已改为层级命名并通过回归验证。
- 分支续写默认含 `_branch/BRANCH_PLAN.md`，避免“仅复制无新内容”。
- `divergent_session.py` 执行时默认自动尝试拉起 UI。

## 代码变更
- skills/thinking-divergent/scripts/divergent_session.py
```diff
diff --git a/skills/thinking-divergent/scripts/divergent_session.py b/skills/thinking-divergent/scripts/divergent_session.py
new file mode 100755
index 0000000..61574dd
--- /dev/null
+++ b/skills/thinking-divergent/scripts/divergent_session.py
@@ -0,0 +1,1345 @@
+#!/usr/bin/env python3
+"""Divergent 多版本生成引擎。
+
+核心能力：
+1. 多版本会话管理：创建、查看、切换、精修。
+2. 多版本生成：批量分支生成（branch）与批量写入（save）。
+3. 多版本落地：支持多选后批量落地（apply multi）或激活版本落地（apply active）。
+4. 关系追溯：输出树结构（tree）用于前端节点展示与点击切换。
+"""
+
+from __future__ import annotations
+
+import argparse
+import json
+import os
+import re
+import shutil
+import subprocess
+import sys
+from datetime import datetime
+from pathlib import Path
+from typing import Any, Dict, List, Optional
+
+
+VERSION_ID_PATTERN = re.compile(r"^V(\d+)$")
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
+def artifact_root_dir(store_dir: Path, session_id: str) -> Path:
+    return store_dir / f"{session_id}_artifacts"
+
+
+def version_artifact_dir(store_dir: Path, session_id: str, version_id: str) -> Path:
+    return artifact_root_dir(store_dir, session_id) / version_id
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
+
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
+    }
+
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
+    return normalized
+
+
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
+def write_branch_plan_artifact(
+    store_dir: Path,
+    session_id: str,
+    version_id: str,
+    parent_version: Optional[Dict[str, Any]],
+    branch_index: int,
+) -> str:
+    """为分支版本写入默认续写计划，确保分支不是纯复制。"""
+    target_dir = version_artifact_dir(store_dir, session_id, version_id)
+    target_dir.mkdir(parents=True, exist_ok=True)
+
+    rel_path = "_branch/BRANCH_PLAN.md"
+    file_path = target_dir / rel_path
+    file_path.parent.mkdir(parents=True, exist_ok=True)
+
+    parent_id = parent_version["id"] if parent_version else "R0"
+    parent_title = parent_version.get("title", parent_id) if parent_version else "ROOT"
+    parent_summary = parent_version.get("summary", "无") if parent_version else "无"
+    parent_approach = parent_version.get("approach", "无") if parent_version else "无"
+
+    content = (
+        f"# 分支续写计划：{version_id}\n\n"
+        f"- 生成时间：{now_iso()}\n"
+        f"- 父版本：{parent_id}\n"
+        f"- 父标题：{parent_title}\n"
+        f"- 父摘要：{parent_summary}\n"
+        f"- 父实施路径：{parent_approach}\n"
+        f"- 分支序号：{branch_index}\n\n"
+        "## 本分支必须新增内容\n"
+        "1. 明确与父版本至少 2 处差异（结构/视觉/交互/技术路径任选）。\n"
+        "2. 给出本分支独立的验证步骤与验收标准。\n"
+        "3. 在落地文件中体现分支差异，避免仅复制父版本。\n"
+    )
+    file_path.write_text(content, encoding="utf-8")
+    return rel_path
+
+
+def build_placeholder_version(version_id: str, parent_id: str, now: str) -> Dict[str, Any]:
+    return {
+        "id": version_id,
+        "parent_id": parent_id,
+        "title": f"候选版本 {version_id}",
+        "summary": "待补充",
+        "approach": "待补充",
+        "cost": "待评估",
+        "risk": "待评估",
+        "validation": "待验证",
+        "status": "draft",
+        "version": 1,
+        "tags": [],
+        "artifact_files": [],
+        "created_at": now,
+        "updated_at": now,
+    }
+
+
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
+def load_session(store_dir: Path, session_id: str) -> Dict[str, Any]:
+    session = read_json_file(session_file(store_dir, session_id))
+    session = ensure_session_shape(session)
+    return session
+
+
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
+def next_top_level_version_ids(session: Dict[str, Any], count: int) -> List[str]:
+    max_num = 0
+    root_id = session.get("root_version_id", "R0")
+    for version in session.get("versions", []):
+        parent_id = version.get("parent_id", root_id) or root_id
+        if parent_id != root_id:
+            continue
+        vid = str(version.get("id", ""))
+        match = VERSION_ID_PATTERN.match(vid)
+        if match:
+            max_num = max(max_num, int(match.group(1)))
+
+    return [f"V{max_num + i}" for i in range(1, count + 1)]
+
+
+def next_branch_version_ids(session: Dict[str, Any], parent_id: str, count: int) -> List[str]:
+    """生成分支版本 ID。
+
+    规则：
+    1. 父为 ROOT 时，沿用顶层编号：V1、V2...
+    2. 父为具体版本时，采用层级编号：V1-1、V1-2、V1-1-1...
+    """
+    root_id = session.get("root_version_id", "R0")
+    if parent_id == root_id:
+        return next_top_level_version_ids(session, count)
+
+    versions = session.get("versions", [])
+    existing_ids = {str(v.get("id", "")) for v in versions}
+    prefix = f"{parent_id}-"
+
+    max_suffix = 0
+    for version in versions:
+        version_parent = version.get("parent_id", root_id) or root_id
+        if version_parent != parent_id:
+            continue
+        vid = str(version.get("id", ""))
+        if not vid.startswith(prefix):
+            continue
+        suffix = vid[len(prefix) :]
+        if suffix.isdigit():
+            max_suffix = max(max_suffix, int(suffix))
+
+    result: List[str] = []
+    cursor = max_suffix
+    while len(result) < count:
+        cursor += 1
+        candidate = f"{parent_id}-{cursor}"
+        if candidate in existing_ids or candidate in result:
+            continue
+        result.append(candidate)
+    return result
+
+
+def resolve_branch_summary(
+    summary_template: Optional[str],
+    parent_version: Optional[Dict[str, Any]],
+    parent_id: str,
+    version_id: str,
+    branch_index: int,
+) -> str:
+    if summary_template:
+        return summary_template
+
+    if parent_version is None:
+        return "待补充"
+
+    parent_summary = str(parent_version.get("summary", "")).strip()
+    if not parent_summary or parent_summary == "待补充":
+        parent_summary = "父版本核心思路"
+
+    return (
+        f"基于 {parent_id} 续写的第 {branch_index} 个分支（{version_id}）。"
+        f"继承点：{parent_summary}；"
+        "新增点：请补充至少 2 处与父版本的可验证差异。"
+    )
+
+
+def maybe_ensure_divergent_ui(store_dir: Path) -> None:
+    """在非 UI 服务调用场景下，自动确保 UI 运行。"""
+    if os.environ.get("DIVERGENT_DISABLE_AUTO_UI", "0") == "1":
+        return
+    if os.environ.get("DIVERGENT_UI_SERVER_REQUEST", "0") == "1":
+        return
+
+    candidates = [
+        Path(__file__).resolve().parent / "ensure_divergent_ui.sh",
+        Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser()
+        / "skills"
+        / "thinking-divergent"
+        / "scripts"
+        / "ensure_divergent_ui.sh",
+    ]
+    ensure_script = next((path for path in candidates if path.exists()), None)
+    if ensure_script is None:
+        return
+
+    host = os.environ.get("DV_UI_HOST", "127.0.0.1")
+    port = os.environ.get("DV_UI_PORT", "8765")
+    workspace_dir = os.environ.get("DV_UI_WORKSPACE_DIR", str(Path.cwd()))
+
+    cmd = [
+        "bash",
+        str(ensure_script),
+        "ensure",
+        "--host",
+        host,
+        "--port",
+        port,
+        "--store-dir",
+        str(store_dir),
+        "--workspace-dir",
+        workspace_dir,
+    ]
+
+    result = subprocess.run(
+        cmd,
+        stdout=subprocess.PIPE,
+        stderr=subprocess.PIPE,
+        text=True,
+        encoding="utf-8",
+    )
+    if result.returncode != 0:
+        detail = (result.stderr or result.stdout).strip()
+        if detail:
+            print(f"警告: 自动启动 Divergent UI 失败: {detail}", file=sys.stderr)
+
+
+def dump_output(payload: Dict[str, Any]) -> None:
+    print(json.dumps(payload, ensure_ascii=False, indent=2))
+
+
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
+def cmd_new(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+
+    if args.count < 2:
+        err_exit("count 不能小于 2")
+
+    session_id = args.session_id or build_session_id()
+    target = session_file(store_dir, session_id)
+    if target.exists():
+        err_exit(f"会话已存在: {session_id}")
+
+    now = now_iso()
+    root_version_id = "R0"
+    versions: List[Dict[str, Any]] = []
+    for idx in range(1, args.count + 1):
+        versions.append(build_placeholder_version(f"V{idx}", root_version_id, now))
+
+    session = {
+        "session_id": session_id,
+        "question": args.question,
+        "created_at": now,
+        "updated_at": now,
+        "root_version_id": root_version_id,
+        "active_version_id": versions[0]["id"],
+        "selected_version_ids": [],
+        "versions": versions,
+        "edges": build_edges(versions, root_version_id),
+        "history": [
+            {
+                "op": "new",
+                "time": now,
+                "count": args.count,
+                "note": "初始化多版本会话",
+            }
+        ],
+    }
+    save_session(store_dir, session)
+
+    dump_output(
+        {
+            "ok": True,
+            "op": "new",
+            "session_id": session_id,
+            "active_version_id": session["active_version_id"],
+            "version_count": len(versions),
+            "session_file": str(target),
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
+            session = ensure_session_shape(read_json_file(path))
+        except SystemExit:
+            continue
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
+
+    sessions.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
+    dump_output({"ok": True, "op": "list", "count": len(sessions), "sessions": sessions})
+
+
+def cmd_show(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+    session = load_session(store_dir, args.session_id)
+
+    if args.version_id:
+        version = get_version(session, args.version_id)
+        dump_output(
+            {
+                "ok": True,
+                "op": "show",
+                "session_id": session["session_id"],
+                "active_version_id": session.get("active_version_id", ""),
+                "selected_version_ids": session.get("selected_version_ids", []),
+                "version": version,
+            }
+        )
+        return
+
+    dump_output({"ok": True, "op": "show", "session": session})
+
+
+def cmd_tree(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+    session = load_session(store_dir, args.session_id)
+
+    root_id = session["root_version_id"]
+    versions = session["versions"]
+    selected = set(session.get("selected_version_ids", []))
+    active = session.get("active_version_id", "")
+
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
+    now = now_iso()
+    session["active_version_id"] = args.version_id
+
+    session.setdefault("history", []).append(
+        {
+            "op": "switch",
+            "time": now,
+            "from": previous,
+            "to": args.version_id,
+        }
+    )
+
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
+    dump_output(
+        {
+            "ok": True,
+            "op": "switch",
+            "session_id": session["session_id"],
+            "active_version_id": args.version_id,
+            "previous_version_id": previous,
+            "applied": applied_paths,
+        }
+    )
+
+
+def cmd_select(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+    session = load_session(store_dir, args.session_id)
+
+    if args.clear and args.version_ids:
+        err_exit("select 不能同时传 --version-ids 和 --clear")
+
+    if args.clear:
+        ids: List[str] = []
+    else:
+        if not args.version_ids:
+            err_exit("select 需要传入 --version-ids 或 --clear")
+        ids = parse_id_list(args.version_ids)
+        for vid in ids:
+            _ = get_version(session, vid)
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
+def cmd_refine(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+    session = load_session(store_dir, args.session_id)
+
+    version = get_version(session, args.version_id)
+
+    update_fields = {
+        "parent_id": args.parent_id,
+        "title": args.title,
+        "summary": args.summary,
+        "approach": args.approach,
+        "cost": args.cost,
+        "risk": args.risk,
+        "validation": args.validation,
+        "status": args.status,
+    }
+
+    changed = False
+    for key, value in update_fields.items():
+        if value is None:
+            continue
+        version[key] = value
+        changed = True
+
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
+    if not changed:
+        err_exit("refine 至少需要提供一个更新字段")
+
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
+    session.setdefault("history", []).append(
+        {
+            "op": "refine",
+            "time": now_iso(),
+            "version_id": version["id"],
+            "note": args.note or "精修版本细节",
+        }
+    )
+
+    save_session(store_dir, session)
+    dump_output(
+        {
+            "ok": True,
+            "op": "refine",
+            "session_id": session["session_id"],
+            "active_version_id": session.get("active_version_id", ""),
+            "version": version,
+        }
+    )
+
+
+def cmd_save(args: argparse.Namespace) -> None:
+    store_dir = Path(args.store_dir).expanduser()
+    ensure_store_dir(store_dir)
+
+    raw_versions = parse_versions_input(args)
+    now = now_iso()
+
+    target = session_file(store_dir, args.session_id)
+    if target.exists():
+        session = load_session(store_dir, args.session_id)
+    else:
+        session = {
+            "session_id": args.session_id,
+            "question": args.question or "",
+            "created_at": now,
+            "updated_at": now,
+            "root_version_id": "R0",
+            "active_version_id": "",
+            "selected_version_ids": [],
+            "versions": [],
+            "edges": [],
+            "history": [],
+        }
+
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
+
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
+    session.setdefault("history", []).append(
+        {
+            "op": "save",
+            "time": now_iso(),
+            "count": len(raw_versions),
+            "replace_all": args.replace_all,
+            "note": args.note or "批量保存版本",
+        }
+    )
+
+    save_session(store_dir, session)
+    dump_output(
+        {
+            "ok": True,
+            "op": "save",
+            "session_id": session["session_id"],
+            "active_version_id": session.get("active_version_id", ""),
+            "selected_version_ids": session.get("selected_version_ids", []),
+            "version_count": len(session["versions"]),
+            "session_file": str(target),
+        }
+    )
+
+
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
+    new_ids = next_branch_version_ids(session, parent_id=parent_id, count=args.count)
+    now = now_iso()
+    new_versions: List[Dict[str, Any]] = []
+
+    for idx, version_id in enumerate(new_ids, start=1):
+        item = build_placeholder_version(version_id, parent_id, now)
+        if args.title_prefix:
+            item["title"] = f"{args.title_prefix}{idx}"
+        elif parent_version is not None:
+            parent_title = str(parent_version.get("title", parent_id)).strip() or parent_id
+            item["title"] = f"{parent_title}-续写{idx}"
+        else:
+            item["title"] = f"候选版本 {version_id}"
+
+        item["summary"] = resolve_branch_summary(
+            summary_template=args.summary_template,
+            parent_version=parent_version,
+            parent_id=parent_id,
+            version_id=version_id,
+            branch_index=idx,
+        )
+        if parent_version is not None:
+            item["approach"] = (
+                f"延续 {parent_id} 的基础实现，并在结构/内容/验证中新增可量化差异。"
+            )
+
+        if args.copy_artifacts and parent_version is not None:
+            item["artifact_files"] = copy_version_artifacts(
+                store_dir=store_dir,
+                session_id=session["session_id"],
+                from_version_id=parent_version["id"],
+                to_version_id=version_id,
+            )
+
+        # 无论是否复制父产物，都写入分支计划，避免出现“仅复制无新内容”。
+        branch_plan_file = write_branch_plan_artifact(
+            store_dir=store_dir,
+            session_id=session["session_id"],
+            version_id=version_id,
+            parent_version=parent_version,
+            branch_index=idx,
+        )
+        if branch_plan_file not in item["artifact_files"]:
+            item["artifact_files"].append(branch_plan_file)
+            item["artifact_files"].sort()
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
+def build_parser() -> argparse.ArgumentParser:
+    parser = argparse.ArgumentParser(description="Divergent 多版本生成引擎")
+    parser.add_argument(
+        "--store-dir",
+        default=str(default_store_dir()),
+        help="会话存储目录，默认 ~/.codex/skills-data/thinking-divergent/sessions",
+    )
+    subparsers = parser.add_subparsers(dest="command", required=True)
+
+    # new
+    new_parser = subparsers.add_parser("new", help="创建新会话并初始化多个候选版本")
+    new_parser.add_argument("--session-id", help="会话 ID，不传则自动生成")
+    new_parser.add_argument("--question", required=True, help="原始问题")
+    new_parser.add_argument("--count", type=int, default=5, help="初始化版本数量，默认 5")
+    new_parser.set_defaults(func=cmd_new)
+
+    # list
+    list_parser = subparsers.add_parser("list", help="列出会话")
+    list_parser.set_defaults(func=cmd_list)
+
+    # show
+    show_parser = subparsers.add_parser("show", help="查看会话或单个版本")
+    show_parser.add_argument("--session-id", required=True, help="会话 ID")
+    show_parser.add_argument("--version-id", help="版本 ID，不传则返回整会话")
+    show_parser.set_defaults(func=cmd_show)
+
+    # tree
+    tree_parser = subparsers.add_parser("tree", help="导出树形结构数据（节点+边）")
+    tree_parser.add_argument("--session-id", required=True, help="会话 ID")
+    tree_parser.set_defaults(func=cmd_tree)
+
+    # switch
+    switch_parser = subparsers.add_parser("switch", help="切换激活版本")
+    switch_parser.add_argument("--session-id", required=True, help="会话 ID")
+    switch_parser.add_argument("--version-id", required=True, help="目标版本 ID")
+    switch_parser.add_argument("--workspace-dir", help="可选：切换后自动落地到该目录 (.divergent_active)")
+    switch_parser.set_defaults(func=cmd_switch)
+
+    # select
+    select_parser = subparsers.add_parser("select", help="设置多选版本集合")
+    select_parser.add_argument("--session-id", required=True, help="会话 ID")
+    select_parser.add_argument("--version-ids", help="逗号分隔版本 ID，如 V1,V3")
+    select_parser.add_argument("--clear", action="store_true", help="清空已选版本集合")
+    select_parser.add_argument("--note", help="变更备注")
+    select_parser.set_defaults(func=cmd_select)
+
+    # refine
+    refine_parser = subparsers.add_parser("refine", help="精修单个版本")
+    refine_parser.add_argument("--session-id", required=True, help="会话 ID")
+    refine_parser.add_argument("--version-id", required=True, help="版本 ID")
+    refine_parser.add_argument("--parent-id", help="父版本 ID，可用于调整树关系")
+    refine_parser.add_argument("--title", help="版本标题")
+    refine_parser.add_argument("--summary", help="版本摘要")
+    refine_parser.add_argument("--approach", help="实施路径")
+    refine_parser.add_argument("--cost", help="成本评估")
+    refine_parser.add_argument("--risk", help="风险评估")
+    refine_parser.add_argument("--validation", help="验证方法")
+    refine_parser.add_argument("--status", help="状态，例如 draft/selected/applied/archived")
+    refine_parser.add_argument("--tags", help="标签，逗号分隔")
+    refine_parser.add_argument("--artifacts-json", help="产物数组 JSON 字符串")
+    refine_parser.add_argument("--artifacts-file", help="产物数组 JSON 文件路径")
+    refine_parser.add_argument("--note", help="变更备注")
+    refine_parser.set_defaults(func=cmd_refine)
+
+    # save
+    save_parser = subparsers.add_parser("save", help="批量保存多版本（支持产物入库）")
+    save_parser.add_argument("--session-id", required=True, help="会话 ID")
+    save_parser.add_argument("--question", help="原问题（不传则保持原值）")
+    save_parser.add_argument("--active-version-id", help="激活版本 ID")
+    save_parser.add_argument("--selected-version-ids", help="多选版本 ID，逗号分隔")
+    save_parser.add_argument("--versions-json", help="版本数组 JSON 字符串")
+    save_parser.add_argument("--versions-file", help="版本数组 JSON 文件路径")
+    save_parser.add_argument("--replace-all", action="store_true", help="覆盖会话中的全部版本")
+    save_parser.add_argument("--note", help="保存备注")
+    save_parser.set_defaults(func=cmd_save)
+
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
+    return parser
+
+
+def main() -> None:
+    parser = build_parser()
+    args = parser.parse_args()
+    store_dir = Path(args.store_dir).expanduser()
+    maybe_ensure_divergent_ui(store_dir)
+    args.func(args)
+
+
+if __name__ == "__main__":
+    main()
```

- skills/thinking-divergent/scripts/divergent_ui_server.py
```diff
diff --git a/skills/thinking-divergent/scripts/divergent_ui_server.py b/skills/thinking-divergent/scripts/divergent_ui_server.py
new file mode 100644
index 0000000..048c577
--- /dev/null
+++ b/skills/thinking-divergent/scripts/divergent_ui_server.py
@@ -0,0 +1,469 @@
+#!/usr/bin/env python3
+"""Divergent 多版本引擎的可视化 UI 服务。
+
+能力：
+1. 提供 /api/* 接口转发到 divergent_session.py。
+2. 托管 assets/divergent-ui 静态页面。
+3. 支持树图展示、节点切换、多选批量落地的前端联调。
+"""
+
+from __future__ import annotations
+
+import argparse
+import json
+import os
+import subprocess
+import sys
+from dataclasses import dataclass
+from http import HTTPStatus
+from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
+from pathlib import Path
+from typing import Any, Dict, List, Optional
+from urllib.parse import parse_qs, urlparse
+
+
+@dataclass
+class AppContext:
+    engine_script: Path
+    static_dir: Path
+    python_bin: str
+    default_store_dir: str
+    default_workspace_dir: str
+
+
+class ApiError(Exception):
+    """用于 API 响应的业务错误。"""
+
+    def __init__(self, message: str, status: int = HTTPStatus.BAD_REQUEST) -> None:
+        super().__init__(message)
+        self.message = message
+        self.status = status
+
+
+class DivergentUIHandler(SimpleHTTPRequestHandler):
+    """同时提供静态资源和 API。"""
+
+    # 由 build_handler 动态注入
+    app_context: AppContext
+
+    def __init__(self, *args: Any, **kwargs: Any) -> None:
+        super().__init__(*args, directory=str(self.app_context.static_dir), **kwargs)
+
+    def log_message(self, format: str, *args: Any) -> None:
+        """控制台日志统一输出到 stderr。"""
+        sys.stderr.write("[DivergentUI] " + format % args + "\n")
+
+    def _send_json(self, payload: Dict[str, Any], status: int = HTTPStatus.OK) -> None:
+        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
+        self.send_response(status)
+        self.send_header("Content-Type", "application/json; charset=utf-8")
+        self.send_header("Content-Length", str(len(body)))
+        self.send_header("Cache-Control", "no-store")
+        self.end_headers()
+        self.wfile.write(body)
+
+    def _read_json_body(self) -> Dict[str, Any]:
+        content_len = int(self.headers.get("Content-Length", "0"))
+        if content_len <= 0:
+            return {}
+        raw = self.rfile.read(content_len)
+        try:
+            parsed = json.loads(raw.decode("utf-8"))
+        except json.JSONDecodeError as exc:
+            raise ApiError(f"请求体 JSON 解析失败: {exc}") from exc
+        if not isinstance(parsed, dict):
+            raise ApiError("请求体必须是 JSON 对象")
+        return parsed
+
+    @staticmethod
+    def _first(query: Dict[str, List[str]], key: str, default: str = "") -> str:
+        values = query.get(key)
+        if not values:
+            return default
+        return values[0]
+
+    def _resolve_store_dir(self, query: Dict[str, List[str]], body: Optional[Dict[str, Any]] = None) -> str:
+        if body and isinstance(body.get("store_dir"), str) and body.get("store_dir", "").strip():
+            return body["store_dir"].strip()
+        from_query = self._first(query, "store_dir")
+        if from_query:
+            return from_query
+        return self.app_context.default_store_dir
+
+    def _resolve_workspace_dir(self, body: Optional[Dict[str, Any]] = None) -> str:
+        if body and isinstance(body.get("workspace_dir"), str) and body.get("workspace_dir", "").strip():
+            return body["workspace_dir"].strip()
+        return self.app_context.default_workspace_dir
+
+    def _require_field(self, body: Dict[str, Any], key: str) -> Any:
+        if key not in body:
+            raise ApiError(f"缺少必填字段: {key}")
+        return body[key]
+
+    def _run_engine(self, store_dir: str, command: str, args: List[str]) -> Dict[str, Any]:
+        cmd = [
+            self.app_context.python_bin,
+            str(self.app_context.engine_script),
+            "--store-dir",
+            store_dir,
+            command,
+            *args,
+        ]
+        env = dict(os.environ)
+        # 避免 UI 服务内部请求再次触发引擎自动 ensure UI，造成无意义递归调用。
+        env["DIVERGENT_UI_SERVER_REQUEST"] = "1"
+
+        result = subprocess.run(
+            cmd,
+            stdout=subprocess.PIPE,
+            stderr=subprocess.PIPE,
+            text=True,
+            encoding="utf-8",
+            env=env,
+        )
+
+        stdout = result.stdout.strip()
+        stderr = result.stderr.strip()
+
+        if result.returncode != 0:
+            detail = stderr or stdout or "引擎执行失败"
+            raise ApiError(detail, status=HTTPStatus.BAD_REQUEST)
+
+        if not stdout:
+            return {"ok": True, "op": command}
+
+        try:
+            parsed = json.loads(stdout)
+        except json.JSONDecodeError:
+            parsed = {"ok": True, "op": command, "raw_output": stdout}
+
+        if not isinstance(parsed, dict):
+            return {"ok": True, "op": command, "data": parsed}
+        return parsed
+
+    def do_GET(self) -> None:
+        parsed = urlparse(self.path)
+
+        if not parsed.path.startswith("/api/"):
+            if parsed.path in ("/", ""):
+                self.path = "/index.html"
+            return super().do_GET()
+
+        try:
+            query = parse_qs(parsed.query)
+            if parsed.path == "/api/health":
+                return self._send_json(
+                    {
+                        "ok": True,
+                        "service": "divergent-ui-server",
+                        "engine_script": str(self.app_context.engine_script),
+                    }
+                )
+
+            if parsed.path == "/api/config":
+                return self._send_json(
+                    {
+                        "ok": True,
+                        "store_dir": self.app_context.default_store_dir,
+                        "workspace_dir": self.app_context.default_workspace_dir,
+                    }
+                )
+
+            if parsed.path == "/api/list":
+                store_dir = self._resolve_store_dir(query)
+                data = self._run_engine(store_dir=store_dir, command="list", args=[])
+                data["store_dir"] = store_dir
+                return self._send_json(data)
+
+            if parsed.path == "/api/tree":
+                session_id = self._first(query, "session_id")
+                if not session_id:
+                    raise ApiError("缺少参数: session_id")
+                store_dir = self._resolve_store_dir(query)
+                data = self._run_engine(store_dir=store_dir, command="tree", args=["--session-id", session_id])
+                data["store_dir"] = store_dir
+                return self._send_json(data)
+
+            if parsed.path == "/api/show":
+                session_id = self._first(query, "session_id")
+                if not session_id:
+                    raise ApiError("缺少参数: session_id")
+                store_dir = self._resolve_store_dir(query)
+                args = ["--session-id", session_id]
+                version_id = self._first(query, "version_id")
+                if version_id:
+                    args += ["--version-id", version_id]
+                data = self._run_engine(store_dir=store_dir, command="show", args=args)
+                data["store_dir"] = store_dir
+                return self._send_json(data)
+
+            raise ApiError(f"未知 GET 接口: {parsed.path}", status=HTTPStatus.NOT_FOUND)
+
+        except ApiError as exc:
+            self._send_json({"ok": False, "error": exc.message}, status=exc.status)
+        except Exception as exc:  # noqa: BLE001
+            self._send_json(
+                {"ok": False, "error": f"服务异常: {exc}"},
+                status=HTTPStatus.INTERNAL_SERVER_ERROR,
+            )
+
+    def do_POST(self) -> None:
+        parsed = urlparse(self.path)
+        if not parsed.path.startswith("/api/"):
+            return self._send_json(
+                {"ok": False, "error": "仅支持 /api/* POST"},
+                status=HTTPStatus.NOT_FOUND,
+            )
+
+        try:
+            query = parse_qs(parsed.query)
+            body = self._read_json_body()
+            store_dir = self._resolve_store_dir(query, body)
+
+            if parsed.path == "/api/new":
+                question = str(self._require_field(body, "question")).strip()
+                count = int(body.get("count", 5))
+                args = ["--question", question, "--count", str(count)]
+                session_id = str(body.get("session_id", "")).strip()
+                if session_id:
+                    args += ["--session-id", session_id]
+                data = self._run_engine(store_dir=store_dir, command="new", args=args)
+                data["store_dir"] = store_dir
+                return self._send_json(data)
+
+            if parsed.path == "/api/switch":
+                session_id = str(self._require_field(body, "session_id")).strip()
+                version_id = str(self._require_field(body, "version_id")).strip()
+                args = ["--session-id", session_id, "--version-id", version_id]
+                workspace_dir = str(body.get("workspace_dir", "")).strip()
+                if workspace_dir:
+                    args += ["--workspace-dir", workspace_dir]
+                data = self._run_engine(store_dir=store_dir, command="switch", args=args)
+                data["store_dir"] = store_dir
+                return self._send_json(data)
+
+            if parsed.path == "/api/select":
+                session_id = str(self._require_field(body, "session_id")).strip()
+                version_ids_raw = body.get("version_ids", [])
+                if isinstance(version_ids_raw, list):
+                    version_ids = [str(item).strip() for item in version_ids_raw if str(item).strip()]
+                elif version_ids_raw is None:
+                    version_ids = []
+                else:
+                    version_ids = [str(version_ids_raw).strip()]
+                args = ["--session-id", session_id]
+                if version_ids:
+                    args += ["--version-ids", ",".join(version_ids)]
+                else:
+                    # 允许前端将版本集合清空，解决“取消最后一个选中节点”场景。
+                    args += ["--clear"]
+                note = str(body.get("note", "")).strip()
+                if note:
+                    args += ["--note", note]
+                data = self._run_engine(store_dir=store_dir, command="select", args=args)
+                data["store_dir"] = store_dir
+                return self._send_json(data)
+
+            if parsed.path == "/api/apply":
+                session_id = str(self._require_field(body, "session_id")).strip()
+                workspace_dir = self._resolve_workspace_dir(body)
+                mode = str(body.get("mode", "multi")).strip() or "multi"
+                args = [
+                    "--session-id",
+                    session_id,
+                    "--workspace-dir",
+                    workspace_dir,
+                    "--mode",
+                    mode,
+                ]
+
+                version_ids_raw = body.get("version_ids")
+                if isinstance(version_ids_raw, list) and version_ids_raw:
+                    version_ids = [str(item).strip() for item in version_ids_raw if str(item).strip()]
+                    if version_ids:
+                        args += ["--version-ids", ",".join(version_ids)]
+
+                note = str(body.get("note", "")).strip()
+                if note:
+                    args += ["--note", note]
+
+                data = self._run_engine(store_dir=store_dir, command="apply", args=args)
+                data["store_dir"] = store_dir
+                return self._send_json(data)
+
+            if parsed.path == "/api/refine":
+                session_id = str(self._require_field(body, "session_id")).strip()
+                version_id = str(self._require_field(body, "version_id")).strip()
+                args = ["--session-id", session_id, "--version-id", version_id]
+
+                mapping = {
+                    "parent_id": "--parent-id",
+                    "title": "--title",
+                    "summary": "--summary",
+                    "approach": "--approach",
+                    "cost": "--cost",
+                    "risk": "--risk",
+                    "validation": "--validation",
+                    "status": "--status",
+                    "note": "--note",
+                }
+                for field, cli_flag in mapping.items():
+                    value = body.get(field)
+                    if value is None:
+                        continue
+                    text = str(value).strip()
+                    if text:
+                        args += [cli_flag, text]
+
+                tags = body.get("tags")
+                if isinstance(tags, list) and tags:
+                    joined = ",".join(str(tag).strip() for tag in tags if str(tag).strip())
+                    if joined:
+                        args += ["--tags", joined]
+                elif isinstance(tags, str) and tags.strip():
+                    args += ["--tags", tags.strip()]
+
+                data = self._run_engine(store_dir=store_dir, command="refine", args=args)
+                data["store_dir"] = store_dir
+                return self._send_json(data)
+
+            if parsed.path == "/api/branch":
+                session_id = str(self._require_field(body, "session_id")).strip()
+                args = ["--session-id", session_id]
+
+                from_version_id = str(body.get("from_version_id", "")).strip()
+                if from_version_id:
+                    args += ["--from-version-id", from_version_id]
+
+                count = body.get("count")
+                if count is not None:
+                    args += ["--count", str(int(count))]
+
+                title_prefix = str(body.get("title_prefix", "")).strip()
+                if title_prefix:
+                    args += ["--title-prefix", title_prefix]
+
+                summary_template = str(body.get("summary_template", "")).strip()
+                if summary_template:
+                    args += ["--summary-template", summary_template]
+
+                if bool(body.get("copy_artifacts", False)):
+                    args += ["--copy-artifacts"]
+
+                note = str(body.get("note", "")).strip()
+                if note:
+                    args += ["--note", note]
+
+                data = self._run_engine(store_dir=store_dir, command="branch", args=args)
+                data["store_dir"] = store_dir
+                return self._send_json(data)
+
+            raise ApiError(f"未知 POST 接口: {parsed.path}", status=HTTPStatus.NOT_FOUND)
+
+        except ApiError as exc:
+            self._send_json({"ok": False, "error": exc.message}, status=exc.status)
+        except Exception as exc:  # noqa: BLE001
+            self._send_json(
+                {"ok": False, "error": f"服务异常: {exc}"},
+                status=HTTPStatus.INTERNAL_SERVER_ERROR,
+            )
+
+
+def build_handler(context: AppContext) -> type[DivergentUIHandler]:
+    """构建绑定上下文的请求处理器。"""
+
+    class _Handler(DivergentUIHandler):
+        app_context = context
+
+    return _Handler
+
+
+def parse_args() -> argparse.Namespace:
+    parser = argparse.ArgumentParser(description="Divergent 多版本引擎 UI 服务")
+    parser.add_argument("--host", default="127.0.0.1", help="监听地址，默认 127.0.0.1")
+    parser.add_argument("--port", type=int, default=8765, help="监听端口，默认 8765")
+    parser.add_argument("--python-bin", default=sys.executable, help="执行引擎脚本的 Python，可选")
+    parser.add_argument(
+        "--engine-script",
+        default=str(Path(__file__).resolve().parent / "divergent_session.py"),
+        help="divergent_session.py 脚本路径",
+    )
+    parser.add_argument(
+        "--static-dir",
+        default=str(Path(__file__).resolve().parents[1] / "assets" / "divergent-ui"),
+        help="前端静态资源目录",
+    )
+    parser.add_argument(
+        "--store-dir",
+        default="",
+        help="默认会话目录，不传则使用 divergent_session.py 的默认目录",
+    )
+    parser.add_argument(
+        "--workspace-dir",
+        default=str(Path.cwd()),
+        help="默认落地工作目录，默认当前目录",
+    )
+    return parser.parse_args()
+
+
+def resolve_default_store_dir(explicit_store_dir: str, python_bin: str, engine_script: Path) -> str:
+    """查询引擎的默认 store_dir（避免双端不一致）。"""
+    if explicit_store_dir.strip():
+        return explicit_store_dir.strip()
+
+    cmd = [python_bin, str(engine_script), "--help"]
+    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
+    if result.returncode == 0 and "~/.codex/skills-data/thinking-divergent/sessions" in result.stdout:
+        return "~/.codex/skills-data/thinking-divergent/sessions"
+    # 保底值
+    return "~/.codex/skills-data/thinking-divergent/sessions"
+
+
+def main() -> None:
+    args = parse_args()
+
+    engine_script = Path(args.engine_script).expanduser().resolve()
+    static_dir = Path(args.static_dir).expanduser().resolve()
+
+    if not engine_script.exists():
+        raise SystemExit(f"错误: 未找到引擎脚本: {engine_script}")
+    if not static_dir.exists():
+        raise SystemExit(f"错误: 未找到静态资源目录: {static_dir}")
+
+    context = AppContext(
+        engine_script=engine_script,
+        static_dir=static_dir,
+        python_bin=args.python_bin,
+        default_store_dir=resolve_default_store_dir(args.store_dir, args.python_bin, engine_script),
+        default_workspace_dir=str(Path(args.workspace_dir).expanduser().resolve()),
+    )
+
+    handler_cls = build_handler(context)
+    server = ThreadingHTTPServer((args.host, args.port), handler_cls)
+
+    print(
+        json.dumps(
+            {
+                "ok": True,
+                "message": "Divergent UI 服务已启动",
+                "url": f"http://{args.host}:{args.port}",
+                "engine_script": str(context.engine_script),
+                "static_dir": str(context.static_dir),
+                "store_dir": context.default_store_dir,
+                "workspace_dir": context.default_workspace_dir,
+            },
+            ensure_ascii=False,
+            indent=2,
+        )
+    )
+
+    try:
+        server.serve_forever()
+    except KeyboardInterrupt:
+        pass
+    finally:
+        server.server_close()
+
+
+if __name__ == "__main__":
+    main()
```

- skills/thinking-divergent/SKILL.md
```diff
diff --git a/skills/thinking-divergent/SKILL.md b/skills/thinking-divergent/SKILL.md
index 130ad35..6fb25f0 100644
--- a/skills/thinking-divergent/SKILL.md
+++ b/skills/thinking-divergent/SKILL.md
@@ -1,25 +1,108 @@
 ---
 name: thinking-divergent
-description: 发散创意思维模型技能。用于用户要求头脑风暴、创意探索、跨领域联想、生成多候选方案时触发。关键词包括发散、脑暴、创意、多方案、备选方向。
+description: 发散创意思维模型技能。用于用户要求头脑风暴、创意探索、跨领域联想、直接生成多个落地版本并可切换追溯时触发。关键词包括发散、脑暴、多版本、批量落地、树形切换、版本追溯。
 ---
 
-# 发散创意执行规范
-
-1. 先重述问题与约束，避免偏题。
-2. 至少提出 5 个候选方案，先发散后收敛。
-3. 强制覆盖不同成本象限：
-- 至少 2 个低成本快速试点方案。
-- 至少 2 个高壁垒中长期方案。
-4. 每个方案必须包含：
-- 核心想法
-- 价值收益
-- 实施成本
-- 主要风险
-- 最小验证实验
-5. 最后给出 Top 2 推荐，并说明取舍理由。
-
-# 输出结构
-- 目标与约束
-- 方案清单（>=5）
-- 对比结论
-- 推荐试点步骤
+# 多版本生成规范
+
+1. 对新问题，不只输出候选思路，必须生成多个“可落地版本”（默认 >= 3）。
+2. 每个版本必须具备：
+- `id`（如 `V1`）
+- `parent_id`（用于树关系）
+- 标题与摘要
+- 实施路径
+- 产物文件（artifacts，至少 1 个）
+3. 版本生成后，必须保存到会话，并允许多选批量落地。
+4. 用户指定“切换到某版本”时，先切换 `active_version_id`，再落地该版本。
+5. 分支命名必须可追溯：父为 `V1` 时，子版本按 `V1-1`、`V1-2` 递增；再分支则为 `V1-1-1`。
+6. 输出始终包含可追溯信息：`session_id`、`active_version_id`、`selected_version_ids`。
+
+# 会话工具
+
+工具脚本路径（安装后）：
+`$CODEX_HOME/skills/thinking-divergent/scripts/divergent_session.py`
+
+仓库开发态可用包装脚本：
+`./scripts/divergent_session.sh`
+
+核心命令：
+```bash
+./scripts/divergent_session.sh new --question "要解决的问题" --count 5
+./scripts/divergent_session.sh save --session-id dv_20260320110000 --versions-file /tmp/versions.json
+./scripts/divergent_session.sh select --session-id dv_20260320110000 --version-ids V1,V3
+./scripts/divergent_session.sh select --session-id dv_20260320110000 --clear
+./scripts/divergent_session.sh apply --session-id dv_20260320110000 --workspace-dir /path/to/work --mode multi
+./scripts/divergent_session.sh tree --session-id dv_20260320110000
+./scripts/divergent_session.sh switch --session-id dv_20260320110000 --version-id V3 --workspace-dir /path/to/work
+```
+
+分支生成（从某版本继续发散）：
+```bash
+./scripts/divergent_session.sh branch \
+  --session-id dv_20260320110000 \
+  --from-version-id V2 \
+  --count 3 \
+  --title-prefix "V2-分支-" \
+  --copy-artifacts
+```
+
+# 可视化 UI（MVP）
+
+自动启动（推荐）：
+```bash
+bash "$CODEX_HOME/skills/thinking-divergent/scripts/ensure_divergent_ui.sh" ensure \
+  --host "${DV_UI_HOST:-127.0.0.1}" \
+  --port "${DV_UI_PORT:-8765}" \
+  --store-dir "${DV_UI_STORE_DIR:-$HOME/.codex/skills-data/thinking-divergent/sessions}" \
+  --workspace-dir "${DV_UI_WORKSPACE_DIR:-$PWD}"
+```
+
+说明：
+1. 每次触发 `thinking-divergent` 时，先执行一次 `ensure`。
+2. 若 UI 未运行，会自动后台启动。
+3. 若引擎脚本或前端资源有变更，会自动重启并加载最新版本（热更新）。
+4. 可用 `status/stop/restart` 管理服务生命周期。
+5. 从本版本开始，直接调用 `divergent_session.py` 也会自动尝试 `ensure`，不必手工先起 UI。
+
+仓库开发态启动：
+```bash
+./scripts/start_divergent_ui.sh --host 127.0.0.1 --port 8765 --workspace-dir /path/to/work
+```
+
+安装后启动：
+```bash
+python3 "$CODEX_HOME/skills/thinking-divergent/scripts/divergent_ui_server.py" \
+  --host 127.0.0.1 \
+  --port 8765 \
+  --workspace-dir /path/to/work
+```
+
+浏览器访问：`http://127.0.0.1:8765`
+
+交互约定：
+1. 普通点击树节点：切换 `active_version_id`（可选自动落地 active）。
+2. 开启“选择模式”后点击节点：加入/移出 `selected_version_ids`。
+3. 点击“落地已选版本”：触发 `apply --mode multi`。
+4. 点击“落地激活版本”：触发 `apply --mode active`。
+5. 点击“从激活版本继续发散”：触发 `branch` 并挂到当前激活节点下。
+
+API 路由（MVP）：
+- `GET /api/health`：服务健康检查
+- `GET /api/config`：默认目录配置
+- `GET /api/list`：会话列表
+- `GET /api/tree`：版本树数据
+- `GET /api/show`：版本详情
+- `POST /api/new`：新建会话
+- `POST /api/switch`：切换激活版本（可带工作目录自动落地）
+- `POST /api/select`：更新多选版本集合（支持清空）
+- `POST /api/refine`：保存版本详情
+- `POST /api/branch`：从父版本继续发散
+- `POST /api/apply`：落地（multi/active）
+
+# 强制输出结构
+- `session_id`
+- `active_version_id`
+- `selected_version_ids`
+- `tree.nodes`
+- `tree.edges`
+- 已落地版本路径（multi 或 active）
```

- prompt-skills/README.md
```diff
diff --git a/prompt-skills/README.md b/prompt-skills/README.md
index 28278e2..5dc7d5d 100644
--- a/prompt-skills/README.md
+++ b/prompt-skills/README.md
@@ -20,11 +20,41 @@ chmod +x ./scripts/install_local_skills.sh
 ./scripts/install_local_skills.sh
 ```
 
+开发态建议使用软链接安装（改动自动生效）：
+```bash
+./scripts/install_local_skills.sh --force --link
+```
+
 安装后（重启 Codex 生效）可在对话中显式调用：
 - `$thinking-divergent`：例如“用发散模式给我 8 个增长点子”。
 - `$thinking-logical`：例如“用逻辑推理模式定位慢查询根因”。
 - `$thinking-critic`：例如“用批判评估模式审查这次发布方案”。
 
+`$thinking-divergent` 还支持会话管理（多方案保存与切换）：
+```bash
+./scripts/divergent_session.sh new --question "我要解决的核心问题" --count 5
+./scripts/divergent_session.sh save --session-id dv_20260320110000 --versions-file /tmp/versions.json
+./scripts/divergent_session.sh select --session-id dv_20260320110000 --version-ids V1,V3
+./scripts/divergent_session.sh select --session-id dv_20260320110000 --clear
+./scripts/divergent_session.sh apply --session-id dv_20260320110000 --workspace-dir /path/to/work --mode multi
+./scripts/divergent_session.sh tree --session-id dv_20260320110000
+./scripts/divergent_session.sh switch --session-id dv_20260320110000 --version-id V3 --workspace-dir /path/to/work
+```
+
+可视化 MVP（树图界面 + 节点切换 + 多选落地）：
+```bash
+./scripts/start_divergent_ui.sh --host 127.0.0.1 --port 8765 --workspace-dir /path/to/work
+```
+浏览器访问 `http://127.0.0.1:8765`，默认点击节点切换激活版本，开启“选择模式”后可多选并批量落地。
+
+自动启动 + 自动热更新（推荐）：
+```bash
+./scripts/ensure_divergent_ui.sh ensure --workspace-dir "$(pwd)"
+```
+- 若 UI 未启动：自动后台启动。
+- 若你修改了引擎或前端文件：再次执行 `ensure` 会自动重启到最新版本。
+- 从当前版本起，执行 `divergent_session.py` 相关命令时也会自动尝试拉起 UI。
+
 ## 手动拼装方式
 1. 固定加载 `base.md` 作为通用行为约束。
 2. 按任务类型追加一个模式文件。
```

- prompt-skills/divergent.md
```diff
diff --git a/prompt-skills/divergent.md b/prompt-skills/divergent.md
index a506c54..0917ffa 100644
--- a/prompt-skills/divergent.md
+++ b/prompt-skills/divergent.md
@@ -8,9 +8,15 @@
 2. 强制跨象限：至少覆盖“低成本/高收益”“高成本/高壁垒”两种方向。
 3. 鼓励反直觉选项：至少包含一个逆常规方案。
 4. 每个方案包含价值、代价、验证方式。
+5. 多版本落地：默认生成多个可执行版本（而非仅讨论），支持多选后批量落地。
+6. 树形追溯：版本必须带父子关系，可导出树结构并按节点切换版本。
+7. 可视化优先：在可用时优先通过树图界面执行“节点切换 + 多选落地”。
+8. 自动化优先：进入该模式时先执行 `ensure_divergent_ui.sh ensure`，确保 UI 自动启动并跟随代码变更热更新。
+9. 分支命名可追溯：从 `V1` 续写生成 `V1-1`、`V1-2`，避免继续使用全局 `V4`、`V5`。
 
 ## 输出模板
 1. 问题重述（1-2句）
-2. 方案清单（至少5项）
-3. 方案对比表（价值/成本/风险/验证）
-4. 推荐优先级（Top 2）与试点步骤
+2. 多版本设计（至少3个，每个含 `id`、`parent_id`、产物说明）
+3. 已落地清单（默认落地全部选中版本）
+4. 树结构（`nodes`/`edges`）
+5. 当前会话标识（`session_id`）与激活版本（`active_version_id`）
```

- AGENTS.md
```diff
diff --git a/AGENTS.md b/AGENTS.md
index d25005f..d54775f 100644
--- a/AGENTS.md
+++ b/AGENTS.md
@@ -9,7 +9,14 @@
 - `prompt-skills/logical.md`：逻辑推理模式。
 - `prompt-skills/critic.md`：批判评估模式。
 - `scripts/use_skill.sh`：按模式输出组合 Prompt 的切换入口。
+- `scripts/divergent_session.sh`：发散模式会话管理包装脚本，统一入口支持 `new/list/show/tree/switch/select/refine/save/branch/apply`。
+- `scripts/start_divergent_ui.sh`：发散模式可视化 UI 启动脚本（本地源码优先，安装目录回退）。
+- `scripts/ensure_divergent_ui.sh`：发散模式 UI 自动保活脚本，支持自动启动、状态检查、热更新重启。
 - `skills/thinking-divergent/SKILL.md`：Codex 可安装的发散创意技能。
+- `skills/thinking-divergent/scripts/divergent_session.py`：发散模式多版本生成引擎，支持分支生成、树结构、批量落地与切换。
+- `skills/thinking-divergent/scripts/divergent_ui_server.py`：发散模式 UI 服务端，提供 API 与静态资源托管。
+- `skills/thinking-divergent/scripts/ensure_divergent_ui.sh`：安装目录可直接调用的 UI 自动守护脚本。
+- `skills/thinking-divergent/assets/divergent-ui/*`：树图界面前端资源（`index.html`、`styles.css`、`app.js`）。
 - `skills/thinking-logical/SKILL.md`：Codex 可安装的逻辑推理技能。
 - `skills/thinking-critic/SKILL.md`：Codex 可安装的批判评估技能。
 - `scripts/install_local_skills.sh`：将本地技能安装到 `~/.codex/skills` 的入口脚本。
@@ -17,3 +24,8 @@
 ## 项目新认知记录
 - `2026-03-13 13:09:07`：项目从空仓库扩展为“思维模型 Prompt Skill 工具包”，支持 `divergent`、`logical`、`critic` 三种可切换模式，并提供脚本化拼装入口。
 - `2026-03-13 13:23:09`：新增 3 个标准 Codex Skill（`thinking-divergent`、`thinking-logical`、`thinking-critic`），并完成本地安装与目录级验证。
+- `2026-03-20 14:43:18`：为 `thinking-divergent` 增加会话化能力，支持自动多方案保存、激活方案切换、单方案精修与批量落库。
+- `2026-03-20 15:22:23`：`thinking-divergent` 升级为多版本生成引擎，新增 `tree/select/branch/apply`，实现多选版本批量落地与树关系追溯。
+- `2026-03-20 16:19:00`：新增 Divergent 可视化 MVP（`divergent_ui_server.py` + 树图前端），支持节点切换、多选落地、分支扩展与会话可视化操作。
+- `2026-03-20 21:30:16`：新增 UI 自动保活与热更新机制（`ensure_divergent_ui.sh`），并在 `use_skill.sh` 的 `divergent` 模式默认自动触发；安装脚本新增 `--link` 软链模式支持变更自动生效。
+- `2026-03-20 22:11:08`：修复发散分支追溯问题，分支 ID 改为层级命名（如 `V1-1`、`V1-1-1`），并在 `branch` 时自动写入 `BRANCH_PLAN.md` 防止“仅复制无新内容”；`divergent_session.py` 调用时默认自动尝试拉起 UI。
```

- .agentdocs/index.md
```diff
diff --git a/.agentdocs/index.md b/.agentdocs/index.md
index 178eb41..90a58c4 100644
--- a/.agentdocs/index.md
+++ b/.agentdocs/index.md
@@ -1,6 +1,11 @@
 # Agent 文档索引
 
 ## 当前变更文档
+`workflow/20260320221108-divergent-branch-id-and-auto-ui.md` - 修复分支命名与续写内容问题（`V1-1` 层级 ID + 分支计划文件），并让引擎命令默认自动尝试拉起 UI。
+`workflow/20260320213016-divergent-ui-autostart-hotreload.md` - 增加发散模式 UI 自动启动与热更新机制，并新增软链安装模式实现变更自动生效。
+`workflow/20260320161847-divergent-ui-mvp.md` - 新增 Divergent 可视化 MVP（API + 树图界面 + 节点切换 + 多选落地），并补齐安装验证与交互回归。
+`workflow/20260320152423-divergent-multi-version-engine.md` - 将 thinking-divergent 升级为多版本生成引擎，支持树形关系、多选批量落地与版本切换。
+`workflow/20260320144318-divergent-session-persistence-and-switch.md` - 为 thinking-divergent 增加多方案会话持久化、方案切换与精修机制。
 `workflow/20260313132309-install-codex-thinking-skills.md` - 将三种思维模型封装为标准 Codex Skill，并完成本地安装验证。
 `workflow/20260313130907-thinking-model-skills.md` - 新增可切换思维模型 Prompt Skills（divergent/logical/critic）与脚本入口。
 
@@ -11,6 +16,19 @@
 ## 关键记忆
 - 仓库已内置三种思维模型：`divergent`、`logical`、`critic`。
 - 使用 `scripts/use_skill.sh <mode> [task]` 可以快速拼装可执行 Prompt。
+- `thinking-divergent` 已支持多版本引擎：`new/list/show/tree/switch/select/refine/save/branch/apply`。
+- 默认会话目录：`~/.codex/skills-data/thinking-divergent/sessions`。
+- 包装脚本：`scripts/divergent_session.sh`。
+- 可视化 MVP 启动脚本：`scripts/start_divergent_ui.sh`。
+- 自动保活脚本：`scripts/ensure_divergent_ui.sh`（支持 ensure/status/stop/restart）。
+- UI 服务入口：`skills/thinking-divergent/scripts/divergent_ui_server.py`。
+- 分支 ID 采用层级命名：如 `V1-1`、`V1-1-1`（不再默认续写为全局 `V4/V5`）。
+- `branch` 会自动写入 `_branch/BRANCH_PLAN.md`，确保续写版本有新增内容锚点。
+- 直接执行 `divergent_session.py` 也会默认尝试自动拉起 UI。
+- 安装脚本支持 `--link` 软链模式，便于技能代码改动后自动生效。
+- 落地产物目录：
+- 多版本并行：`<workspace>/.divergent_versions/<session_id>/<version_id>/`
+- 激活版本切换：`<workspace>/.divergent_active/<session_id>/`
 - 使用 `scripts/install_local_skills.sh` 可将本地 skill 安装到 `~/.codex/skills`。
 - 安装后可在对话中显式调用：`$thinking-divergent`、`$thinking-logical`、`$thinking-critic`。
 - 每次变更都必须同步更新本索引与 `AGENTS.md`。
```

## 测试用例
### TC-001 分支 ID 层级命名
- 类型：功能测试
- 优先级：高
- 步骤：
1. `new` 创建 `V1/V2/V3`
2. 从 `V1` 执行 `branch --count 2`
3. 再从 `V1` 执行 `branch --count 1`
4. 从 `V1-1` 执行 `branch --count 2`
- 预期：依次生成 `V1-1`、`V1-2`、`V1-3`、`V1-1-1`、`V1-1-2`
- 结果：通过

### TC-002 分支续写新增内容锚点
- 类型：回归测试
- 优先级：高
- 步骤：
1. 对父版本写入 `main.txt`
2. 执行 `branch --copy-artifacts`
3. 查看子版本 artifact
- 预期：子版本同时包含父产物与 `_branch/BRANCH_PLAN.md`
- 结果：通过

### TC-003 引擎命令自动拉起 UI
- 类型：功能测试
- 优先级：高
- 步骤：
1. 关闭指定端口 UI
2. 执行 `divergent_session.py ... list`（设置 `DV_UI_PORT`）
3. 调用 `/api/health`
- 预期：UI 自动启动，健康检查通过
- 结果：通过

### TC-004 UI 服务转发无递归干扰
- 类型：接口测试
- 优先级：中
- 步骤：
1. 启动 `divergent_ui_server.py`
2. 调用 `GET /api/list`
- 预期：接口正常返回，不出现递归启动异常
- 结果：通过
