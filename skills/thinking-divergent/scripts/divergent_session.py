#!/usr/bin/env python3
"""Divergent 多版本生成引擎。

核心能力：
1. 多版本会话管理：创建、查看、切换、精修。
2. 多版本生成：批量分支生成（branch）与批量写入（save）。
3. 多版本落地：支持多选后批量落地（apply multi）或激活版本落地（apply active）。
4. 关系追溯：输出树结构（tree）用于前端节点展示与点击切换。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION_ID_PATTERN = re.compile(r"^V(\d+)$")


def now_iso() -> str:
    """返回本地时区 ISO 时间字符串。"""
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def default_store_dir() -> Path:
    """返回默认存储目录。"""
    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser()
    return codex_home / "skills-data" / "thinking-divergent" / "sessions"


def err_exit(message: str) -> None:
    """统一错误输出并退出。"""
    print(f"错误: {message}", file=sys.stderr)
    raise SystemExit(1)


def ensure_store_dir(store_dir: Path) -> None:
    store_dir.mkdir(parents=True, exist_ok=True)


def session_file(store_dir: Path, session_id: str) -> Path:
    return store_dir / f"{session_id}.json"


def artifact_root_dir(store_dir: Path, session_id: str) -> Path:
    return store_dir / f"{session_id}_artifacts"


def version_artifact_dir(store_dir: Path, session_id: str, version_id: str) -> Path:
    return artifact_root_dir(store_dir, session_id) / version_id


def read_json_file(path: Path) -> Dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as fp:
            return json.load(fp)
    except FileNotFoundError:
        err_exit(f"会话不存在: {path}")
    except json.JSONDecodeError as exc:
        err_exit(f"会话文件格式错误: {path} ({exc})")
    return {}


def write_json_file(path: Path, payload: Dict[str, Any]) -> None:
    with path.open("w", encoding="utf-8") as fp:
        json.dump(payload, fp, ensure_ascii=False, indent=2)
        fp.write("\n")


def build_session_id() -> str:
    ts = datetime.now().strftime("%Y%m%d%H%M%S")
    return f"dv_{ts}"


def safe_relpath(raw_path: str) -> str:
    """校验并标准化相对路径，防止目录穿越。"""
    path = raw_path.strip().replace("\\", "/")
    if not path:
        err_exit("artifact path 不能为空")
    if path.startswith("/"):
        err_exit(f"artifact path 必须是相对路径: {raw_path}")
    norm = Path(path)
    if any(part in ("..", "") for part in norm.parts):
        err_exit(f"artifact path 非法: {raw_path}")
    return "/".join(norm.parts)


def snapshot_version(version: Dict[str, Any]) -> Dict[str, Any]:
    """提取用于比较版本变更的核心字段快照。"""
    return {
        "parent_id": version.get("parent_id", "R0"),
        "title": version.get("title", ""),
        "summary": version.get("summary", ""),
        "approach": version.get("approach", ""),
        "cost": version.get("cost", ""),
        "risk": version.get("risk", ""),
        "validation": version.get("validation", ""),
        "status": version.get("status", "draft"),
        "artifact_files": version.get("artifact_files", []),
        "tags": version.get("tags", []),
    }


def normalize_artifacts(raw: Any) -> List[Dict[str, str]]:
    """将 artifacts 输入标准化为 [{path, content}]。"""
    if raw is None:
        return []
    if not isinstance(raw, list):
        err_exit("artifacts 必须是数组")

    normalized: List[Dict[str, str]] = []
    seen = set()
    for item in raw:
        if not isinstance(item, dict):
            err_exit("artifact 元素必须是对象")
        path = safe_relpath(str(item.get("path", "")))
        if path in seen:
            err_exit(f"artifact path 重复: {path}")
        seen.add(path)
        normalized.append(
            {
                "path": path,
                "content": str(item.get("content", "")),
            }
        )
    return normalized


def write_version_artifacts(
    store_dir: Path,
    session_id: str,
    version_id: str,
    artifacts: List[Dict[str, str]],
) -> List[str]:
    """将版本产物写入磁盘，并返回产物路径清单。"""
    target_dir = version_artifact_dir(store_dir, session_id, version_id)
    if target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    files: List[str] = []
    for artifact in artifacts:
        rel_path = artifact["path"]
        file_path = target_dir / rel_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(artifact["content"], encoding="utf-8")
        files.append(rel_path)

    files.sort()
    return files


def copy_version_artifacts(store_dir: Path, session_id: str, from_version_id: str, to_version_id: str) -> List[str]:
    """复制版本产物目录，返回复制后的文件列表。"""
    src = version_artifact_dir(store_dir, session_id, from_version_id)
    dst = version_artifact_dir(store_dir, session_id, to_version_id)

    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)

    if not src.exists():
        return []

    for path in src.rglob("*"):
        if path.is_file():
            rel_path = path.relative_to(src)
            target = dst / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)

    files = [str(p.relative_to(dst)).replace("\\", "/") for p in dst.rglob("*") if p.is_file()]
    files.sort()
    return files


def write_branch_plan_artifact(
    store_dir: Path,
    session_id: str,
    version_id: str,
    parent_version: Optional[Dict[str, Any]],
    branch_index: int,
) -> str:
    """为分支版本写入默认续写计划，确保分支不是纯复制。"""
    target_dir = version_artifact_dir(store_dir, session_id, version_id)
    target_dir.mkdir(parents=True, exist_ok=True)

    rel_path = "_branch/BRANCH_PLAN.md"
    file_path = target_dir / rel_path
    file_path.parent.mkdir(parents=True, exist_ok=True)

    parent_id = parent_version["id"] if parent_version else "R0"
    parent_title = parent_version.get("title", parent_id) if parent_version else "ROOT"
    parent_summary = parent_version.get("summary", "无") if parent_version else "无"
    parent_approach = parent_version.get("approach", "无") if parent_version else "无"

    content = (
        f"# 分支续写计划：{version_id}\n\n"
        f"- 生成时间：{now_iso()}\n"
        f"- 父版本：{parent_id}\n"
        f"- 父标题：{parent_title}\n"
        f"- 父摘要：{parent_summary}\n"
        f"- 父实施路径：{parent_approach}\n"
        f"- 分支序号：{branch_index}\n\n"
        "## 本分支必须新增内容\n"
        "1. 明确与父版本至少 2 处差异（结构/视觉/交互/技术路径任选）。\n"
        "2. 给出本分支独立的验证步骤与验收标准。\n"
        "3. 在落地文件中体现分支差异，避免仅复制父版本。\n"
    )
    file_path.write_text(content, encoding="utf-8")
    return rel_path


def build_placeholder_version(version_id: str, parent_id: str, now: str) -> Dict[str, Any]:
    return {
        "id": version_id,
        "parent_id": parent_id,
        "title": f"候选版本 {version_id}",
        "summary": "待补充",
        "approach": "待补充",
        "cost": "待评估",
        "risk": "待评估",
        "validation": "待验证",
        "status": "draft",
        "version": 1,
        "tags": [],
        "artifact_files": [],
        "created_at": now,
        "updated_at": now,
    }


def normalize_version(raw: Dict[str, Any], fallback_id: str, parent_default: str, now: str) -> Dict[str, Any]:
    version_id = str(raw.get("id", fallback_id)).strip()
    if not version_id:
        err_exit("版本缺少 id 字段")

    parent_id = str(raw.get("parent_id", parent_default)).strip() or parent_default
    normalized: Dict[str, Any] = {
        "id": version_id,
        "parent_id": parent_id,
        "title": str(raw.get("title", f"候选版本 {version_id}")).strip(),
        "summary": str(raw.get("summary", "待补充")).strip(),
        "approach": str(raw.get("approach", "待补充")).strip(),
        "cost": str(raw.get("cost", "待评估")).strip(),
        "risk": str(raw.get("risk", "待评估")).strip(),
        "validation": str(raw.get("validation", "待验证")).strip(),
        "status": str(raw.get("status", "draft")).strip() or "draft",
        "tags": list(raw.get("tags", [])) if isinstance(raw.get("tags", []), list) else [],
        "artifact_files": list(raw.get("artifact_files", [])) if isinstance(raw.get("artifact_files", []), list) else [],
        "version": int(raw.get("version", 1)),
        "created_at": str(raw.get("created_at", now)).strip() or now,
        "updated_at": str(raw.get("updated_at", now)).strip() or now,
    }

    if normalized["version"] < 1:
        normalized["version"] = 1

    if "artifacts" in raw:
        normalized["artifacts"] = normalize_artifacts(raw.get("artifacts"))

    return normalized


def build_edges(versions: List[Dict[str, Any]], root_version_id: str) -> List[Dict[str, str]]:
    edges: List[Dict[str, str]] = []
    for version in versions:
        edges.append(
            {
                "from": version.get("parent_id", root_version_id) or root_version_id,
                "to": version["id"],
                "relation": "derive",
            }
        )
    return edges


def ensure_session_shape(session: Dict[str, Any]) -> Dict[str, Any]:
    """兼容旧数据结构（solutions -> versions）。"""
    now = now_iso()

    if "versions" not in session:
        legacy_solutions = session.get("solutions", [])
        versions: List[Dict[str, Any]] = []
        for idx, solution in enumerate(legacy_solutions, start=1):
            if not isinstance(solution, dict):
                continue
            version_id = str(solution.get("id", f"V{idx}"))
            versions.append(
                {
                    "id": version_id,
                    "parent_id": "R0",
                    "title": str(solution.get("title", f"候选版本 {version_id}")),
                    "summary": str(solution.get("summary", "待补充")),
                    "approach": str(solution.get("approach", "待补充")),
                    "cost": str(solution.get("cost", "待评估")),
                    "risk": str(solution.get("risk", "待评估")),
                    "validation": str(solution.get("validation", "待验证")),
                    "status": str(solution.get("status", "draft")),
                    "tags": [],
                    "artifact_files": [],
                    "version": int(solution.get("version", 1)),
                    "created_at": str(solution.get("updated_at", now)),
                    "updated_at": str(solution.get("updated_at", now)),
                }
            )
        session["versions"] = versions

    session.setdefault("root_version_id", "R0")
    root_version_id = session["root_version_id"]

    versions = session.get("versions", [])
    if not isinstance(versions, list):
        err_exit("会话格式错误: versions 不是数组")

    # 标准化版本字段
    normalized_versions: List[Dict[str, Any]] = []
    seen = set()
    for idx, raw in enumerate(versions, start=1):
        if not isinstance(raw, dict):
            continue
        item = normalize_version(raw, fallback_id=f"V{idx}", parent_default=root_version_id, now=now)
        if item["id"] in seen:
            err_exit(f"会话格式错误: 版本 ID 重复 {item['id']}")
        seen.add(item["id"])
        normalized_versions.append(item)
    session["versions"] = normalized_versions

    # 兼容 active_solution_id
    if "active_version_id" not in session:
        active_legacy = str(session.get("active_solution_id", "")).strip()
        if active_legacy:
            session["active_version_id"] = active_legacy
        elif normalized_versions:
            session["active_version_id"] = normalized_versions[0]["id"]
        else:
            session["active_version_id"] = ""

    if session["active_version_id"] and not any(v["id"] == session["active_version_id"] for v in normalized_versions):
        session["active_version_id"] = normalized_versions[0]["id"] if normalized_versions else ""

    # selected_version_ids
    if "selected_version_ids" not in session:
        selected = [v["id"] for v in normalized_versions if v.get("status") == "selected"]
        session["selected_version_ids"] = selected

    selected_ids = []
    for vid in session.get("selected_version_ids", []):
        if any(v["id"] == vid for v in normalized_versions):
            if vid not in selected_ids:
                selected_ids.append(vid)
    session["selected_version_ids"] = selected_ids

    # edges
    session["edges"] = build_edges(normalized_versions, root_version_id)

    # 历史字段
    session.setdefault("history", [])
    session.setdefault("question", "")
    session.setdefault("created_at", now)
    session.setdefault("updated_at", now)

    return session


def load_session(store_dir: Path, session_id: str) -> Dict[str, Any]:
    session = read_json_file(session_file(store_dir, session_id))
    session = ensure_session_shape(session)
    return session


def save_session(store_dir: Path, session: Dict[str, Any]) -> None:
    session["updated_at"] = now_iso()
    write_json_file(session_file(store_dir, session["session_id"]), session)


def get_version(session: Dict[str, Any], version_id: str) -> Dict[str, Any]:
    for version in session.get("versions", []):
        if version.get("id") == version_id:
            return version
    err_exit(f"未找到版本: {version_id}")
    return {}


def parse_id_list(raw: str) -> List[str]:
    ids = [part.strip() for part in raw.split(",") if part.strip()]
    if not ids:
        err_exit("版本 ID 列表不能为空")
    dedup: List[str] = []
    seen = set()
    for item in ids:
        if item not in seen:
            seen.add(item)
            dedup.append(item)
    return dedup


def next_top_level_version_ids(session: Dict[str, Any], count: int) -> List[str]:
    max_num = 0
    root_id = session.get("root_version_id", "R0")
    for version in session.get("versions", []):
        parent_id = version.get("parent_id", root_id) or root_id
        if parent_id != root_id:
            continue
        vid = str(version.get("id", ""))
        match = VERSION_ID_PATTERN.match(vid)
        if match:
            max_num = max(max_num, int(match.group(1)))

    return [f"V{max_num + i}" for i in range(1, count + 1)]


def next_branch_version_ids(session: Dict[str, Any], parent_id: str, count: int) -> List[str]:
    """生成分支版本 ID。

    规则：
    1. 父为 ROOT 时，沿用顶层编号：V1、V2...
    2. 父为具体版本时，采用层级编号：V1-1、V1-2、V1-1-1...
    """
    root_id = session.get("root_version_id", "R0")
    if parent_id == root_id:
        return next_top_level_version_ids(session, count)

    versions = session.get("versions", [])
    existing_ids = {str(v.get("id", "")) for v in versions}
    prefix = f"{parent_id}-"

    max_suffix = 0
    for version in versions:
        version_parent = version.get("parent_id", root_id) or root_id
        if version_parent != parent_id:
            continue
        vid = str(version.get("id", ""))
        if not vid.startswith(prefix):
            continue
        suffix = vid[len(prefix) :]
        if suffix.isdigit():
            max_suffix = max(max_suffix, int(suffix))

    result: List[str] = []
    cursor = max_suffix
    while len(result) < count:
        cursor += 1
        candidate = f"{parent_id}-{cursor}"
        if candidate in existing_ids or candidate in result:
            continue
        result.append(candidate)
    return result


def resolve_branch_summary(
    summary_template: Optional[str],
    parent_version: Optional[Dict[str, Any]],
    parent_id: str,
    version_id: str,
    branch_index: int,
) -> str:
    if summary_template:
        return summary_template

    if parent_version is None:
        return "待补充"

    parent_summary = str(parent_version.get("summary", "")).strip()
    if not parent_summary or parent_summary == "待补充":
        parent_summary = "父版本核心思路"

    return (
        f"基于 {parent_id} 续写的第 {branch_index} 个分支（{version_id}）。"
        f"继承点：{parent_summary}；"
        "新增点：请补充至少 2 处与父版本的可验证差异。"
    )


def maybe_ensure_divergent_ui(store_dir: Path) -> None:
    """在非 UI 服务调用场景下，自动确保 UI 运行。"""
    if os.environ.get("DIVERGENT_DISABLE_AUTO_UI", "0") == "1":
        return
    if os.environ.get("DIVERGENT_UI_SERVER_REQUEST", "0") == "1":
        return

    candidates = [
        Path(__file__).resolve().parent / "ensure_divergent_ui.sh",
        Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser()
        / "skills"
        / "thinking-divergent"
        / "scripts"
        / "ensure_divergent_ui.sh",
    ]
    ensure_script = next((path for path in candidates if path.exists()), None)
    if ensure_script is None:
        return

    host = os.environ.get("DV_UI_HOST", "127.0.0.1")
    port = os.environ.get("DV_UI_PORT", "8765")
    workspace_dir = os.environ.get("DV_UI_WORKSPACE_DIR", str(Path.cwd()))

    cmd = [
        "bash",
        str(ensure_script),
        "ensure",
        "--host",
        host,
        "--port",
        port,
        "--store-dir",
        str(store_dir),
        "--workspace-dir",
        workspace_dir,
    ]

    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        if detail:
            print(f"警告: 自动启动 Divergent UI 失败: {detail}", file=sys.stderr)


def dump_output(payload: Dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def resolve_version_ids_for_apply(session: Dict[str, Any], raw_ids: Optional[str]) -> List[str]:
    if raw_ids:
        ids = parse_id_list(raw_ids)
    else:
        selected = session.get("selected_version_ids", [])
        if selected:
            ids = selected
        else:
            active = session.get("active_version_id", "")
            ids = [active] if active else []

    if not ids:
        err_exit("没有可落地的版本，请先选择版本或指定 --version-ids")

    for vid in ids:
        _ = get_version(session, vid)
    return ids


def apply_versions_to_workspace(
    store_dir: Path,
    session: Dict[str, Any],
    version_ids: List[str],
    workspace_dir: Path,
    mode: str,
) -> List[Dict[str, str]]:
    workspace_dir.mkdir(parents=True, exist_ok=True)
    session_id = session["session_id"]
    applied: List[Dict[str, str]] = []

    if mode == "active" and len(version_ids) != 1:
        err_exit("active 模式只允许落地 1 个版本")

    if mode == "active":
        version_id = version_ids[0]
        src_dir = version_artifact_dir(store_dir, session_id, version_id)
        target_dir = workspace_dir / ".divergent_active" / session_id
        if target_dir.exists():
            shutil.rmtree(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

        if src_dir.exists():
            for path in src_dir.rglob("*"):
                if path.is_file():
                    rel = path.relative_to(src_dir)
                    dst = target_dir / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(path, dst)

        applied.append({"version_id": version_id, "target": str(target_dir)})
        return applied

    # multi 模式：每个版本独立落地，便于多版本并行查看
    for version_id in version_ids:
        src_dir = version_artifact_dir(store_dir, session_id, version_id)
        target_dir = workspace_dir / ".divergent_versions" / session_id / version_id
        if target_dir.exists():
            shutil.rmtree(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

        if src_dir.exists():
            for path in src_dir.rglob("*"):
                if path.is_file():
                    rel = path.relative_to(src_dir)
                    dst = target_dir / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(path, dst)

        applied.append({"version_id": version_id, "target": str(target_dir)})

    return applied


def parse_versions_input(args: argparse.Namespace) -> List[Dict[str, Any]]:
    if args.versions_json:
        raw = args.versions_json
    elif args.versions_file:
        raw = Path(args.versions_file).expanduser().read_text(encoding="utf-8")
    else:
        err_exit("save 需要传入 --versions-json 或 --versions-file")

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        err_exit(f"versions JSON 解析失败: {exc}")

    if not isinstance(parsed, list) or not parsed:
        err_exit("versions 必须是非空数组")

    return parsed


def update_edges_and_selected(session: Dict[str, Any]) -> None:
    root_version_id = session["root_version_id"]
    session["edges"] = build_edges(session["versions"], root_version_id)

    valid_ids = {v["id"] for v in session["versions"]}
    selected = [vid for vid in session.get("selected_version_ids", []) if vid in valid_ids]
    session["selected_version_ids"] = selected

    active = session.get("active_version_id", "")
    if active and active not in valid_ids:
        session["active_version_id"] = session["versions"][0]["id"] if session["versions"] else ""


def cmd_new(args: argparse.Namespace) -> None:
    store_dir = Path(args.store_dir).expanduser()
    ensure_store_dir(store_dir)

    if args.count < 2:
        err_exit("count 不能小于 2")

    session_id = args.session_id or build_session_id()
    target = session_file(store_dir, session_id)
    if target.exists():
        err_exit(f"会话已存在: {session_id}")

    now = now_iso()
    root_version_id = "R0"
    versions: List[Dict[str, Any]] = []
    for idx in range(1, args.count + 1):
        versions.append(build_placeholder_version(f"V{idx}", root_version_id, now))

    session = {
        "session_id": session_id,
        "question": args.question,
        "created_at": now,
        "updated_at": now,
        "root_version_id": root_version_id,
        "active_version_id": versions[0]["id"],
        "selected_version_ids": [],
        "versions": versions,
        "edges": build_edges(versions, root_version_id),
        "history": [
            {
                "op": "new",
                "time": now,
                "count": args.count,
                "note": "初始化多版本会话",
            }
        ],
    }
    save_session(store_dir, session)

    dump_output(
        {
            "ok": True,
            "op": "new",
            "session_id": session_id,
            "active_version_id": session["active_version_id"],
            "version_count": len(versions),
            "session_file": str(target),
        }
    )


def cmd_list(args: argparse.Namespace) -> None:
    store_dir = Path(args.store_dir).expanduser()
    ensure_store_dir(store_dir)

    sessions: List[Dict[str, Any]] = []
    for path in sorted(store_dir.glob("*.json")):
        try:
            session = ensure_session_shape(read_json_file(path))
        except SystemExit:
            continue
        sessions.append(
            {
                "session_id": session.get("session_id", path.stem),
                "question": session.get("question", ""),
                "active_version_id": session.get("active_version_id", ""),
                "selected_version_ids": session.get("selected_version_ids", []),
                "updated_at": session.get("updated_at", ""),
                "version_count": len(session.get("versions", [])),
                "session_file": str(path),
            }
        )

    sessions.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
    dump_output({"ok": True, "op": "list", "count": len(sessions), "sessions": sessions})


def cmd_show(args: argparse.Namespace) -> None:
    store_dir = Path(args.store_dir).expanduser()
    ensure_store_dir(store_dir)
    session = load_session(store_dir, args.session_id)

    if args.version_id:
        version = get_version(session, args.version_id)
        dump_output(
            {
                "ok": True,
                "op": "show",
                "session_id": session["session_id"],
                "active_version_id": session.get("active_version_id", ""),
                "selected_version_ids": session.get("selected_version_ids", []),
                "version": version,
            }
        )
        return

    dump_output({"ok": True, "op": "show", "session": session})


def cmd_tree(args: argparse.Namespace) -> None:
    store_dir = Path(args.store_dir).expanduser()
    ensure_store_dir(store_dir)
    session = load_session(store_dir, args.session_id)

    root_id = session["root_version_id"]
    versions = session["versions"]
    selected = set(session.get("selected_version_ids", []))
    active = session.get("active_version_id", "")

    nodes: List[Dict[str, Any]] = [
        {
            "id": root_id,
            "label": "ROOT",
            "parent_id": "",
            "is_root": True,
            "is_active": False,
            "is_selected": False,
        }
    ]

    for version in versions:
        nodes.append(
            {
                "id": version["id"],
                "label": version.get("title", version["id"]),
                "parent_id": version.get("parent_id", root_id) or root_id,
                "status": version.get("status", "draft"),
                "version": version.get("version", 1),
                "is_root": False,
                "is_active": version["id"] == active,
                "is_selected": version["id"] in selected,
            }
        )

    dump_output(
        {
            "ok": True,
            "op": "tree",
            "session_id": session["session_id"],
            "active_version_id": active,
            "selected_version_ids": session.get("selected_version_ids", []),
            "nodes": nodes,
            "edges": session.get("edges", []),
        }
    )


def cmd_switch(args: argparse.Namespace) -> None:
    store_dir = Path(args.store_dir).expanduser()
    ensure_store_dir(store_dir)
    session = load_session(store_dir, args.session_id)

    _ = get_version(session, args.version_id)
    previous = session.get("active_version_id", "")
    now = now_iso()
    session["active_version_id"] = args.version_id

    session.setdefault("history", []).append(
        {
            "op": "switch",
            "time": now,
            "from": previous,
            "to": args.version_id,
        }
    )

    applied_paths: List[Dict[str, str]] = []
    if args.workspace_dir:
        workspace = Path(args.workspace_dir).expanduser()
        applied_paths = apply_versions_to_workspace(
            store_dir=store_dir,
            session=session,
            version_ids=[args.version_id],
            workspace_dir=workspace,
            mode="active",
        )
        session["history"].append(
            {
                "op": "apply",
                "time": now_iso(),
                "mode": "active",
                "workspace_dir": str(workspace),
                "version_ids": [args.version_id],
                "note": "switch 后自动落地 active 版本",
            }
        )

    save_session(store_dir, session)

    dump_output(
        {
            "ok": True,
            "op": "switch",
            "session_id": session["session_id"],
            "active_version_id": args.version_id,
            "previous_version_id": previous,
            "applied": applied_paths,
        }
    )


def cmd_select(args: argparse.Namespace) -> None:
    store_dir = Path(args.store_dir).expanduser()
    ensure_store_dir(store_dir)
    session = load_session(store_dir, args.session_id)

    if args.clear and args.version_ids:
        err_exit("select 不能同时传 --version-ids 和 --clear")

    if args.clear:
        ids: List[str] = []
    else:
        if not args.version_ids:
            err_exit("select 需要传入 --version-ids 或 --clear")
        ids = parse_id_list(args.version_ids)
        for vid in ids:
            _ = get_version(session, vid)

    session["selected_version_ids"] = ids

    for version in session["versions"]:
        if version["id"] in ids:
            version["status"] = "selected"
            version["updated_at"] = now_iso()
        elif version.get("status") == "selected":
            version["status"] = "draft"
            version["updated_at"] = now_iso()

    session.setdefault("history", []).append(
        {
            "op": "select",
            "time": now_iso(),
            "version_ids": ids,
            "note": args.note or "更新多选版本集合",
        }
    )

    save_session(store_dir, session)
    dump_output(
        {
            "ok": True,
            "op": "select",
            "session_id": session["session_id"],
            "selected_version_ids": ids,
        }
    )


def cmd_refine(args: argparse.Namespace) -> None:
    store_dir = Path(args.store_dir).expanduser()
    ensure_store_dir(store_dir)
    session = load_session(store_dir, args.session_id)

    version = get_version(session, args.version_id)

    update_fields = {
        "parent_id": args.parent_id,
        "title": args.title,
        "summary": args.summary,
        "approach": args.approach,
        "cost": args.cost,
        "risk": args.risk,
        "validation": args.validation,
        "status": args.status,
    }

    changed = False
    for key, value in update_fields.items():
        if value is None:
            continue
        version[key] = value
        changed = True

    if args.tags is not None:
        version["tags"] = [item.strip() for item in args.tags.split(",") if item.strip()]
        changed = True

    if args.artifacts_json or args.artifacts_file:
        if args.artifacts_json:
            artifact_raw = args.artifacts_json
        else:
            artifact_raw = Path(args.artifacts_file).expanduser().read_text(encoding="utf-8")
        try:
            artifacts = json.loads(artifact_raw)
        except json.JSONDecodeError as exc:
            err_exit(f"artifacts JSON 解析失败: {exc}")
        normalized_artifacts = normalize_artifacts(artifacts)
        version["artifact_files"] = write_version_artifacts(
            store_dir=store_dir,
            session_id=session["session_id"],
            version_id=version["id"],
            artifacts=normalized_artifacts,
        )
        changed = True

    if not changed:
        err_exit("refine 至少需要提供一个更新字段")

    # 父子关系校验
    root_id = session["root_version_id"]
    parent_id = version.get("parent_id", root_id)
    if parent_id != root_id and not any(v["id"] == parent_id for v in session["versions"]):
        err_exit(f"parent_id 不存在: {parent_id}")
    if parent_id == version["id"]:
        err_exit("parent_id 不能等于自身 id")

    version["version"] = int(version.get("version", 1)) + 1
    version["updated_at"] = now_iso()

    update_edges_and_selected(session)
    session.setdefault("history", []).append(
        {
            "op": "refine",
            "time": now_iso(),
            "version_id": version["id"],
            "note": args.note or "精修版本细节",
        }
    )

    save_session(store_dir, session)
    dump_output(
        {
            "ok": True,
            "op": "refine",
            "session_id": session["session_id"],
            "active_version_id": session.get("active_version_id", ""),
            "version": version,
        }
    )


def cmd_save(args: argparse.Namespace) -> None:
    store_dir = Path(args.store_dir).expanduser()
    ensure_store_dir(store_dir)

    raw_versions = parse_versions_input(args)
    now = now_iso()

    target = session_file(store_dir, args.session_id)
    if target.exists():
        session = load_session(store_dir, args.session_id)
    else:
        session = {
            "session_id": args.session_id,
            "question": args.question or "",
            "created_at": now,
            "updated_at": now,
            "root_version_id": "R0",
            "active_version_id": "",
            "selected_version_ids": [],
            "versions": [],
            "edges": [],
            "history": [],
        }

    root_id = session["root_version_id"]
    old_map = {v["id"]: v for v in session["versions"]}
    new_map: Dict[str, Dict[str, Any]] = {}

    for idx, raw in enumerate(raw_versions, start=1):
        if not isinstance(raw, dict):
            err_exit("versions 数组元素必须是对象")

        version = normalize_version(raw, fallback_id=f"V{idx}", parent_default=root_id, now=now)
        version_id = version["id"]
        if version_id in new_map:
            err_exit(f"versions 存在重复 id: {version_id}")

        old = old_map.get(version_id)

        # artifacts 输入优先，否则沿用旧版本
        if "artifacts" in version:
            version["artifact_files"] = write_version_artifacts(
                store_dir=store_dir,
                session_id=session["session_id"],
                version_id=version_id,
                artifacts=version.pop("artifacts"),
            )
        elif old:
            version["artifact_files"] = old.get("artifact_files", [])
        else:
            version["artifact_files"] = version.get("artifact_files", [])

        # 基础时间字段
        if old:
            version["created_at"] = old.get("created_at", now)
            if snapshot_version(version) == snapshot_version(old):
                version["version"] = int(old.get("version", 1))
                version["updated_at"] = old.get("updated_at", now)
            else:
                version["version"] = int(old.get("version", 1)) + 1
                version["updated_at"] = now
        else:
            version["created_at"] = now
            version["updated_at"] = now
            version["version"] = max(1, int(version.get("version", 1)))

        new_map[version_id] = version

    # replace_all: 未传入的旧版本直接移除；默认 merge 保留
    if args.replace_all:
        merged_versions = list(new_map.values())
    else:
        merged_versions = []
        for old_version in session["versions"]:
            if old_version["id"] in new_map:
                merged_versions.append(new_map.pop(old_version["id"]))
            else:
                merged_versions.append(old_version)
        merged_versions.extend(new_map.values())

    # parent 关系校验
    valid_ids = {v["id"] for v in merged_versions}
    for version in merged_versions:
        parent_id = version.get("parent_id", root_id) or root_id
        if parent_id == version["id"]:
            err_exit(f"parent_id 不能等于自身: {version['id']}")
        if parent_id != root_id and parent_id not in valid_ids:
            err_exit(f"parent_id 不存在: {parent_id} (version={version['id']})")

    session["versions"] = merged_versions
    if args.question is not None:
        session["question"] = args.question

    active_version_id = args.active_version_id or session.get("active_version_id", "")
    if not active_version_id and merged_versions:
        active_version_id = merged_versions[0]["id"]
    if active_version_id and not any(v["id"] == active_version_id for v in merged_versions):
        err_exit(f"active_version_id 不存在: {active_version_id}")
    session["active_version_id"] = active_version_id

    if args.selected_version_ids:
        selected = parse_id_list(args.selected_version_ids)
        for vid in selected:
            if vid not in valid_ids:
                err_exit(f"selected_version_ids 存在非法 id: {vid}")
        session["selected_version_ids"] = selected

    update_edges_and_selected(session)
    session.setdefault("history", []).append(
        {
            "op": "save",
            "time": now_iso(),
            "count": len(raw_versions),
            "replace_all": args.replace_all,
            "note": args.note or "批量保存版本",
        }
    )

    save_session(store_dir, session)
    dump_output(
        {
            "ok": True,
            "op": "save",
            "session_id": session["session_id"],
            "active_version_id": session.get("active_version_id", ""),
            "selected_version_ids": session.get("selected_version_ids", []),
            "version_count": len(session["versions"]),
            "session_file": str(target),
        }
    )


def cmd_branch(args: argparse.Namespace) -> None:
    store_dir = Path(args.store_dir).expanduser()
    ensure_store_dir(store_dir)
    session = load_session(store_dir, args.session_id)

    if args.count < 1:
        err_exit("branch count 不能小于 1")

    parent_id = args.from_version_id or session.get("active_version_id", "") or session["root_version_id"]
    if parent_id != session["root_version_id"]:
        parent_version = get_version(session, parent_id)
    else:
        parent_version = None

    new_ids = next_branch_version_ids(session, parent_id=parent_id, count=args.count)
    now = now_iso()
    new_versions: List[Dict[str, Any]] = []

    for idx, version_id in enumerate(new_ids, start=1):
        item = build_placeholder_version(version_id, parent_id, now)
        if args.title_prefix:
            item["title"] = f"{args.title_prefix}{idx}"
        elif parent_version is not None:
            parent_title = str(parent_version.get("title", parent_id)).strip() or parent_id
            item["title"] = f"{parent_title}-续写{idx}"
        else:
            item["title"] = f"候选版本 {version_id}"

        item["summary"] = resolve_branch_summary(
            summary_template=args.summary_template,
            parent_version=parent_version,
            parent_id=parent_id,
            version_id=version_id,
            branch_index=idx,
        )
        if parent_version is not None:
            item["approach"] = (
                f"延续 {parent_id} 的基础实现，并在结构/内容/验证中新增可量化差异。"
            )

        if args.copy_artifacts and parent_version is not None:
            item["artifact_files"] = copy_version_artifacts(
                store_dir=store_dir,
                session_id=session["session_id"],
                from_version_id=parent_version["id"],
                to_version_id=version_id,
            )

        # 无论是否复制父产物，都写入分支计划，避免出现“仅复制无新内容”。
        branch_plan_file = write_branch_plan_artifact(
            store_dir=store_dir,
            session_id=session["session_id"],
            version_id=version_id,
            parent_version=parent_version,
            branch_index=idx,
        )
        if branch_plan_file not in item["artifact_files"]:
            item["artifact_files"].append(branch_plan_file)
            item["artifact_files"].sort()

        new_versions.append(item)

    session["versions"].extend(new_versions)
    update_edges_and_selected(session)
    session.setdefault("history", []).append(
        {
            "op": "branch",
            "time": now_iso(),
            "from_version_id": parent_id,
            "new_version_ids": [v["id"] for v in new_versions],
            "copy_artifacts": args.copy_artifacts,
            "note": args.note or "批量生成分支版本",
        }
    )

    save_session(store_dir, session)
    dump_output(
        {
            "ok": True,
            "op": "branch",
            "session_id": session["session_id"],
            "from_version_id": parent_id,
            "new_version_ids": [v["id"] for v in new_versions],
            "version_count": len(session["versions"]),
        }
    )


def cmd_apply(args: argparse.Namespace) -> None:
    store_dir = Path(args.store_dir).expanduser()
    ensure_store_dir(store_dir)

    session = load_session(store_dir, args.session_id)
    version_ids = resolve_version_ids_for_apply(session, args.version_ids)

    workspace = Path(args.workspace_dir).expanduser()
    applied = apply_versions_to_workspace(
        store_dir=store_dir,
        session=session,
        version_ids=version_ids,
        workspace_dir=workspace,
        mode=args.mode,
    )

    session.setdefault("history", []).append(
        {
            "op": "apply",
            "time": now_iso(),
            "mode": args.mode,
            "workspace_dir": str(workspace),
            "version_ids": version_ids,
            "note": args.note or "版本落地",
        }
    )

    save_session(store_dir, session)
    dump_output(
        {
            "ok": True,
            "op": "apply",
            "session_id": session["session_id"],
            "mode": args.mode,
            "applied": applied,
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Divergent 多版本生成引擎")
    parser.add_argument(
        "--store-dir",
        default=str(default_store_dir()),
        help="会话存储目录，默认 ~/.codex/skills-data/thinking-divergent/sessions",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # new
    new_parser = subparsers.add_parser("new", help="创建新会话并初始化多个候选版本")
    new_parser.add_argument("--session-id", help="会话 ID，不传则自动生成")
    new_parser.add_argument("--question", required=True, help="原始问题")
    new_parser.add_argument("--count", type=int, default=5, help="初始化版本数量，默认 5")
    new_parser.set_defaults(func=cmd_new)

    # list
    list_parser = subparsers.add_parser("list", help="列出会话")
    list_parser.set_defaults(func=cmd_list)

    # show
    show_parser = subparsers.add_parser("show", help="查看会话或单个版本")
    show_parser.add_argument("--session-id", required=True, help="会话 ID")
    show_parser.add_argument("--version-id", help="版本 ID，不传则返回整会话")
    show_parser.set_defaults(func=cmd_show)

    # tree
    tree_parser = subparsers.add_parser("tree", help="导出树形结构数据（节点+边）")
    tree_parser.add_argument("--session-id", required=True, help="会话 ID")
    tree_parser.set_defaults(func=cmd_tree)

    # switch
    switch_parser = subparsers.add_parser("switch", help="切换激活版本")
    switch_parser.add_argument("--session-id", required=True, help="会话 ID")
    switch_parser.add_argument("--version-id", required=True, help="目标版本 ID")
    switch_parser.add_argument("--workspace-dir", help="可选：切换后自动落地到该目录 (.divergent_active)")
    switch_parser.set_defaults(func=cmd_switch)

    # select
    select_parser = subparsers.add_parser("select", help="设置多选版本集合")
    select_parser.add_argument("--session-id", required=True, help="会话 ID")
    select_parser.add_argument("--version-ids", help="逗号分隔版本 ID，如 V1,V3")
    select_parser.add_argument("--clear", action="store_true", help="清空已选版本集合")
    select_parser.add_argument("--note", help="变更备注")
    select_parser.set_defaults(func=cmd_select)

    # refine
    refine_parser = subparsers.add_parser("refine", help="精修单个版本")
    refine_parser.add_argument("--session-id", required=True, help="会话 ID")
    refine_parser.add_argument("--version-id", required=True, help="版本 ID")
    refine_parser.add_argument("--parent-id", help="父版本 ID，可用于调整树关系")
    refine_parser.add_argument("--title", help="版本标题")
    refine_parser.add_argument("--summary", help="版本摘要")
    refine_parser.add_argument("--approach", help="实施路径")
    refine_parser.add_argument("--cost", help="成本评估")
    refine_parser.add_argument("--risk", help="风险评估")
    refine_parser.add_argument("--validation", help="验证方法")
    refine_parser.add_argument("--status", help="状态，例如 draft/selected/applied/archived")
    refine_parser.add_argument("--tags", help="标签，逗号分隔")
    refine_parser.add_argument("--artifacts-json", help="产物数组 JSON 字符串")
    refine_parser.add_argument("--artifacts-file", help="产物数组 JSON 文件路径")
    refine_parser.add_argument("--note", help="变更备注")
    refine_parser.set_defaults(func=cmd_refine)

    # save
    save_parser = subparsers.add_parser("save", help="批量保存多版本（支持产物入库）")
    save_parser.add_argument("--session-id", required=True, help="会话 ID")
    save_parser.add_argument("--question", help="原问题（不传则保持原值）")
    save_parser.add_argument("--active-version-id", help="激活版本 ID")
    save_parser.add_argument("--selected-version-ids", help="多选版本 ID，逗号分隔")
    save_parser.add_argument("--versions-json", help="版本数组 JSON 字符串")
    save_parser.add_argument("--versions-file", help="版本数组 JSON 文件路径")
    save_parser.add_argument("--replace-all", action="store_true", help="覆盖会话中的全部版本")
    save_parser.add_argument("--note", help="保存备注")
    save_parser.set_defaults(func=cmd_save)

    # branch
    branch_parser = subparsers.add_parser("branch", help="从指定版本批量生成分支版本")
    branch_parser.add_argument("--session-id", required=True, help="会话 ID")
    branch_parser.add_argument("--from-version-id", help="父版本 ID，不传默认当前 active")
    branch_parser.add_argument("--count", type=int, default=3, help="生成分支数量，默认 3")
    branch_parser.add_argument("--title-prefix", default="分支版本-", help="分支标题前缀")
    branch_parser.add_argument("--summary-template", help="分支摘要模板")
    branch_parser.add_argument("--copy-artifacts", action="store_true", help="复制父版本产物作为初始落地内容")
    branch_parser.add_argument("--note", help="分支备注")
    branch_parser.set_defaults(func=cmd_branch)

    # apply
    apply_parser = subparsers.add_parser("apply", help="将版本产物落地到工作目录")
    apply_parser.add_argument("--session-id", required=True, help="会话 ID")
    apply_parser.add_argument("--workspace-dir", required=True, help="工作目录")
    apply_parser.add_argument("--version-ids", help="逗号分隔版本 ID；不传则优先 selected，再回退 active")
    apply_parser.add_argument(
        "--mode",
        choices=["multi", "active"],
        default="multi",
        help="multi: 每个版本独立落地到 .divergent_versions；active: 单版本落地到 .divergent_active",
    )
    apply_parser.add_argument("--note", help="落地备注")
    apply_parser.set_defaults(func=cmd_apply)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    store_dir = Path(args.store_dir).expanduser()
    maybe_ensure_divergent_ui(store_dir)
    args.func(args)


if __name__ == "__main__":
    main()
