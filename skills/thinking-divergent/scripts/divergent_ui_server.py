#!/usr/bin/env python3
"""Divergent 多版本引擎的可视化 UI 服务。

能力：
1. 提供 /api/* 接口转发到 divergent_session.py。
2. 托管 assets/divergent-ui 静态页面。
3. 支持树图展示、节点切换、多选批量落地的前端联调。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse


@dataclass
class AppContext:
    engine_script: Path
    static_dir: Path
    python_bin: str
    default_store_dir: str
    default_workspace_dir: str


class ApiError(Exception):
    """用于 API 响应的业务错误。"""

    def __init__(self, message: str, status: int = HTTPStatus.BAD_REQUEST) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


class DivergentUIHandler(SimpleHTTPRequestHandler):
    """同时提供静态资源和 API。"""

    # 由 build_handler 动态注入
    app_context: AppContext

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(self.app_context.static_dir), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        """控制台日志统一输出到 stderr。"""
        sys.stderr.write("[DivergentUI] " + format % args + "\n")

    def _send_json(self, payload: Dict[str, Any], status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> Dict[str, Any]:
        content_len = int(self.headers.get("Content-Length", "0"))
        if content_len <= 0:
            return {}
        raw = self.rfile.read(content_len)
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ApiError(f"请求体 JSON 解析失败: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ApiError("请求体必须是 JSON 对象")
        return parsed

    @staticmethod
    def _first(query: Dict[str, List[str]], key: str, default: str = "") -> str:
        values = query.get(key)
        if not values:
            return default
        return values[0]

    def _resolve_store_dir(self, query: Dict[str, List[str]], body: Optional[Dict[str, Any]] = None) -> str:
        if body and isinstance(body.get("store_dir"), str) and body.get("store_dir", "").strip():
            return body["store_dir"].strip()
        from_query = self._first(query, "store_dir")
        if from_query:
            return from_query
        return self.app_context.default_store_dir

    def _resolve_workspace_dir(self, body: Optional[Dict[str, Any]] = None) -> str:
        if body and isinstance(body.get("workspace_dir"), str) and body.get("workspace_dir", "").strip():
            return body["workspace_dir"].strip()
        return self.app_context.default_workspace_dir

    def _require_field(self, body: Dict[str, Any], key: str) -> Any:
        if key not in body:
            raise ApiError(f"缺少必填字段: {key}")
        return body[key]

    def _run_engine(self, store_dir: str, command: str, args: List[str]) -> Dict[str, Any]:
        cmd = [
            self.app_context.python_bin,
            str(self.app_context.engine_script),
            "--store-dir",
            store_dir,
            command,
            *args,
        ]
        env = dict(os.environ)
        # 避免 UI 服务内部请求再次触发引擎自动 ensure UI，造成无意义递归调用。
        env["DIVERGENT_UI_SERVER_REQUEST"] = "1"

        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
        )

        stdout = result.stdout.strip()
        stderr = result.stderr.strip()

        if result.returncode != 0:
            detail = stderr or stdout or "引擎执行失败"
            raise ApiError(detail, status=HTTPStatus.BAD_REQUEST)

        if not stdout:
            return {"ok": True, "op": command}

        try:
            parsed = json.loads(stdout)
        except json.JSONDecodeError:
            parsed = {"ok": True, "op": command, "raw_output": stdout}

        if not isinstance(parsed, dict):
            return {"ok": True, "op": command, "data": parsed}
        return parsed

    def do_GET(self) -> None:
        parsed = urlparse(self.path)

        if not parsed.path.startswith("/api/"):
            if parsed.path in ("/", ""):
                self.path = "/index.html"
            return super().do_GET()

        try:
            query = parse_qs(parsed.query)
            if parsed.path == "/api/health":
                return self._send_json(
                    {
                        "ok": True,
                        "service": "divergent-ui-server",
                        "engine_script": str(self.app_context.engine_script),
                    }
                )

            if parsed.path == "/api/config":
                return self._send_json(
                    {
                        "ok": True,
                        "store_dir": self.app_context.default_store_dir,
                        "workspace_dir": self.app_context.default_workspace_dir,
                    }
                )

            if parsed.path == "/api/list":
                store_dir = self._resolve_store_dir(query)
                data = self._run_engine(store_dir=store_dir, command="list", args=[])
                data["store_dir"] = store_dir
                return self._send_json(data)

            if parsed.path == "/api/tree":
                session_id = self._first(query, "session_id")
                if not session_id:
                    raise ApiError("缺少参数: session_id")
                store_dir = self._resolve_store_dir(query)
                data = self._run_engine(store_dir=store_dir, command="tree", args=["--session-id", session_id])
                data["store_dir"] = store_dir
                return self._send_json(data)

            if parsed.path == "/api/show":
                session_id = self._first(query, "session_id")
                if not session_id:
                    raise ApiError("缺少参数: session_id")
                store_dir = self._resolve_store_dir(query)
                args = ["--session-id", session_id]
                version_id = self._first(query, "version_id")
                if version_id:
                    args += ["--version-id", version_id]
                data = self._run_engine(store_dir=store_dir, command="show", args=args)
                data["store_dir"] = store_dir
                return self._send_json(data)

            raise ApiError(f"未知 GET 接口: {parsed.path}", status=HTTPStatus.NOT_FOUND)

        except ApiError as exc:
            self._send_json({"ok": False, "error": exc.message}, status=exc.status)
        except Exception as exc:  # noqa: BLE001
            self._send_json(
                {"ok": False, "error": f"服务异常: {exc}"},
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
            )

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/"):
            return self._send_json(
                {"ok": False, "error": "仅支持 /api/* POST"},
                status=HTTPStatus.NOT_FOUND,
            )

        try:
            query = parse_qs(parsed.query)
            body = self._read_json_body()
            store_dir = self._resolve_store_dir(query, body)

            if parsed.path == "/api/new":
                question = str(self._require_field(body, "question")).strip()
                count = int(body.get("count", 5))
                args = ["--question", question, "--count", str(count)]
                session_id = str(body.get("session_id", "")).strip()
                if session_id:
                    args += ["--session-id", session_id]
                data = self._run_engine(store_dir=store_dir, command="new", args=args)
                data["store_dir"] = store_dir
                return self._send_json(data)

            if parsed.path == "/api/switch":
                session_id = str(self._require_field(body, "session_id")).strip()
                version_id = str(self._require_field(body, "version_id")).strip()
                args = ["--session-id", session_id, "--version-id", version_id]
                workspace_dir = str(body.get("workspace_dir", "")).strip()
                if workspace_dir:
                    args += ["--workspace-dir", workspace_dir]
                data = self._run_engine(store_dir=store_dir, command="switch", args=args)
                data["store_dir"] = store_dir
                return self._send_json(data)

            if parsed.path == "/api/select":
                session_id = str(self._require_field(body, "session_id")).strip()
                version_ids_raw = body.get("version_ids", [])
                if isinstance(version_ids_raw, list):
                    version_ids = [str(item).strip() for item in version_ids_raw if str(item).strip()]
                elif version_ids_raw is None:
                    version_ids = []
                else:
                    version_ids = [str(version_ids_raw).strip()]
                args = ["--session-id", session_id]
                if version_ids:
                    args += ["--version-ids", ",".join(version_ids)]
                else:
                    # 允许前端将版本集合清空，解决“取消最后一个选中节点”场景。
                    args += ["--clear"]
                note = str(body.get("note", "")).strip()
                if note:
                    args += ["--note", note]
                data = self._run_engine(store_dir=store_dir, command="select", args=args)
                data["store_dir"] = store_dir
                return self._send_json(data)

            if parsed.path == "/api/apply":
                session_id = str(self._require_field(body, "session_id")).strip()
                workspace_dir = self._resolve_workspace_dir(body)
                mode = str(body.get("mode", "multi")).strip() or "multi"
                args = [
                    "--session-id",
                    session_id,
                    "--workspace-dir",
                    workspace_dir,
                    "--mode",
                    mode,
                ]

                version_ids_raw = body.get("version_ids")
                if isinstance(version_ids_raw, list) and version_ids_raw:
                    version_ids = [str(item).strip() for item in version_ids_raw if str(item).strip()]
                    if version_ids:
                        args += ["--version-ids", ",".join(version_ids)]

                note = str(body.get("note", "")).strip()
                if note:
                    args += ["--note", note]

                data = self._run_engine(store_dir=store_dir, command="apply", args=args)
                data["store_dir"] = store_dir
                return self._send_json(data)

            if parsed.path == "/api/refine":
                session_id = str(self._require_field(body, "session_id")).strip()
                version_id = str(self._require_field(body, "version_id")).strip()
                args = ["--session-id", session_id, "--version-id", version_id]

                mapping = {
                    "parent_id": "--parent-id",
                    "title": "--title",
                    "summary": "--summary",
                    "approach": "--approach",
                    "cost": "--cost",
                    "risk": "--risk",
                    "validation": "--validation",
                    "status": "--status",
                    "note": "--note",
                }
                for field, cli_flag in mapping.items():
                    value = body.get(field)
                    if value is None:
                        continue
                    text = str(value).strip()
                    if text:
                        args += [cli_flag, text]

                tags = body.get("tags")
                if isinstance(tags, list) and tags:
                    joined = ",".join(str(tag).strip() for tag in tags if str(tag).strip())
                    if joined:
                        args += ["--tags", joined]
                elif isinstance(tags, str) and tags.strip():
                    args += ["--tags", tags.strip()]

                data = self._run_engine(store_dir=store_dir, command="refine", args=args)
                data["store_dir"] = store_dir
                return self._send_json(data)

            if parsed.path == "/api/branch":
                session_id = str(self._require_field(body, "session_id")).strip()
                args = ["--session-id", session_id]

                from_version_id = str(body.get("from_version_id", "")).strip()
                if from_version_id:
                    args += ["--from-version-id", from_version_id]

                count = body.get("count")
                if count is not None:
                    args += ["--count", str(int(count))]

                title_prefix = str(body.get("title_prefix", "")).strip()
                if title_prefix:
                    args += ["--title-prefix", title_prefix]

                summary_template = str(body.get("summary_template", "")).strip()
                if summary_template:
                    args += ["--summary-template", summary_template]

                if bool(body.get("copy_artifacts", False)):
                    args += ["--copy-artifacts"]

                note = str(body.get("note", "")).strip()
                if note:
                    args += ["--note", note]

                data = self._run_engine(store_dir=store_dir, command="branch", args=args)
                data["store_dir"] = store_dir
                return self._send_json(data)

            raise ApiError(f"未知 POST 接口: {parsed.path}", status=HTTPStatus.NOT_FOUND)

        except ApiError as exc:
            self._send_json({"ok": False, "error": exc.message}, status=exc.status)
        except Exception as exc:  # noqa: BLE001
            self._send_json(
                {"ok": False, "error": f"服务异常: {exc}"},
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
            )


def build_handler(context: AppContext) -> type[DivergentUIHandler]:
    """构建绑定上下文的请求处理器。"""

    class _Handler(DivergentUIHandler):
        app_context = context

    return _Handler


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Divergent 多版本引擎 UI 服务")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址，默认 127.0.0.1")
    parser.add_argument("--port", type=int, default=8765, help="监听端口，默认 8765")
    parser.add_argument("--python-bin", default=sys.executable, help="执行引擎脚本的 Python，可选")
    parser.add_argument(
        "--engine-script",
        default=str(Path(__file__).resolve().parent / "divergent_session.py"),
        help="divergent_session.py 脚本路径",
    )
    parser.add_argument(
        "--static-dir",
        default=str(Path(__file__).resolve().parents[1] / "assets" / "divergent-ui"),
        help="前端静态资源目录",
    )
    parser.add_argument(
        "--store-dir",
        default="",
        help="默认会话目录，不传则使用 divergent_session.py 的默认目录",
    )
    parser.add_argument(
        "--workspace-dir",
        default=str(Path.cwd()),
        help="默认落地工作目录，默认当前目录",
    )
    return parser.parse_args()


def resolve_default_store_dir(explicit_store_dir: str, python_bin: str, engine_script: Path) -> str:
    """查询引擎的默认 store_dir（避免双端不一致）。"""
    if explicit_store_dir.strip():
        return explicit_store_dir.strip()

    cmd = [python_bin, str(engine_script), "--help"]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    if result.returncode == 0 and "~/.codex/skills-data/thinking-divergent/sessions" in result.stdout:
        return "~/.codex/skills-data/thinking-divergent/sessions"
    # 保底值
    return "~/.codex/skills-data/thinking-divergent/sessions"


def main() -> None:
    args = parse_args()

    engine_script = Path(args.engine_script).expanduser().resolve()
    static_dir = Path(args.static_dir).expanduser().resolve()

    if not engine_script.exists():
        raise SystemExit(f"错误: 未找到引擎脚本: {engine_script}")
    if not static_dir.exists():
        raise SystemExit(f"错误: 未找到静态资源目录: {static_dir}")

    context = AppContext(
        engine_script=engine_script,
        static_dir=static_dir,
        python_bin=args.python_bin,
        default_store_dir=resolve_default_store_dir(args.store_dir, args.python_bin, engine_script),
        default_workspace_dir=str(Path(args.workspace_dir).expanduser().resolve()),
    )

    handler_cls = build_handler(context)
    server = ThreadingHTTPServer((args.host, args.port), handler_cls)

    print(
        json.dumps(
            {
                "ok": True,
                "message": "Divergent UI 服务已启动",
                "url": f"http://{args.host}:{args.port}",
                "engine_script": str(context.engine_script),
                "static_dir": str(context.static_dir),
                "store_dir": context.default_store_dir,
                "workspace_dir": context.default_workspace_dir,
            },
            ensure_ascii=False,
            indent=2,
        )
    )

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
