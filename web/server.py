"""Local HTTP server for Universal Agent Skill Manager Web UI."""

from __future__ import annotations

import json
import mimetypes
import os
import sys
import threading
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

from core.config import (
    add_target,
    detect_available_targets,
    get_config_file,
    get_pid_file,
    load_config,
    remove_target,
    update_library_path,
)
from core.git_sync import (
    GitError,
    add_to_gitignore,
    get_git_diff,
    get_git_log,
    get_git_status,
    git_commit_and_push,
    git_fetch,
    git_pull,
)
from core.linker import (
    LinkError,
    adopt_skill_to_library,
    disable_skill_on_target,
    enable_skill_on_target,
    inspect_target_migration,
)
from core.scanner import find_skill, read_skill_content, scan_all_skills
from core.toggler import ToggleError, set_skill_enabled

INDEX_HTML_PATH = Path(__file__).parent / "index.html"
DIST_DIR = Path(__file__).parent / "dist"


class SkillManagerHandler(BaseHTTPRequestHandler):
    default_workspace: Optional[str] = None
    http_server_ref: Optional[ThreadingHTTPServer] = None

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, html_bytes: bytes, status: int = HTTPStatus.OK) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html_bytes)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(html_bytes)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def _resolve_workspace(self, query: Dict[str, list], body: Optional[Dict[str, Any]] = None) -> Optional[str]:
        if body and body.get("workspace"):
            return str(body["workspace"])
        ws_list = query.get("workspace")
        if ws_list and ws_list[0].strip():
            return ws_list[0].strip()
        return self.default_workspace

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            dist_index = DIST_DIR / "index.html"
            target_index = dist_index if dist_index.is_file() else INDEX_HTML_PATH
            if not target_index.is_file():
                self._send_json({"error": "index.html not found"}, HTTPStatus.NOT_FOUND)
                return
            self._send_html(target_index.read_bytes())
            return

        if not path.startswith("/api/") and DIST_DIR.is_dir():
            rel = path.lstrip("/")
            candidate = (DIST_DIR / rel).resolve()
            if str(candidate).startswith(str(DIST_DIR.resolve())) and candidate.is_file():
                ctype, _ = mimetypes.guess_type(str(candidate))
                data = candidate.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype or "application/octet-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

        if path == "/api/config":
            cfg = load_config()
            lib = cfg.resolved_library_path()
            self._send_json(
                {
                    "config_file": str(get_config_file()),
                    "library_path": cfg.library_path,
                    "resolved_library_path": str(lib) if lib else "",
                    "library_exists": bool(lib and lib.is_dir()),
                    "targets": [
                        {
                            "id": t.id,
                            "name": t.name,
                            "path": t.path,
                            "resolved_path": str(t.resolved_path()),
                            "exists": t.resolved_path().is_dir(),
                            "mode": t.mode,
                        }
                        for t in cfg.targets
                    ],
                    "detected_targets": detect_available_targets(),
                }
            )
            return

        if path == "/api/skills":
            cfg = load_config()
            lib = cfg.resolved_library_path()
            workspace = self._resolve_workspace(query)
            skills = scan_all_skills(workspace=workspace, cfg=cfg)
            counts = {
                "total": len(skills),
                "library": sum(1 for s in skills if s.scope == "library"),
                "target_local": sum(1 for s in skills if s.scope == "target_local"),
                "builtin": sum(1 for s in skills if s.scope == "builtin"),
                "plugin": sum(1 for s in skills if s.scope == "plugin"),
                "workspace": sum(1 for s in skills if s.scope == "workspace"),
            }
            self._send_json(
                {
                    "library_configured": bool(lib and lib.is_dir()),
                    "library_path": str(lib) if lib else "",
                    "workspace": workspace or "",
                    "targets": [{"id": t.id, "name": t.name, "path": t.path, "mode": t.mode} for t in cfg.targets],
                    "counts": counts,
                    "skills": [s.to_dict() for s in skills],
                }
            )
            return

        if path.startswith("/api/skills/"):
            skill_id = urllib.parse.unquote(path[len("/api/skills/") :])
            workspace = self._resolve_workspace(query)
            skill = find_skill(skill_id, workspace=workspace)
            if skill is None:
                self._send_json({"error": f"Skill not found: {skill_id}"}, HTTPStatus.NOT_FOUND)
                return
            content = read_skill_content(skill)
            self._send_json(skill.to_dict(include_body=True, full_content=content))
            return

        if path.startswith("/api/targets/") and path.endswith("/migration"):
            target_id = urllib.parse.unquote(path[len("/api/targets/") : -len("/migration")])
            try:
                report = inspect_target_migration(target_id)
                self._send_json(report)
            except LinkError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/git/status":
            status = get_git_status()
            commits = get_git_log(limit=12) if status.get("is_repo") else []
            self._send_json({"status": status, "commits": commits})
            return

        if path == "/api/git/diff":
            filepath = query.get("path", [None])[0]
            try:
                diff_text = get_git_diff(filepath=filepath)
                self._send_json({"diff": diff_text})
            except GitError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_DELETE(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/config/targets/"):
            target_id = urllib.parse.unquote(path[len("/api/config/targets/") :])
            cfg = remove_target(target_id)
            self._send_json({"ok": True, "targets": [t.id for t in cfg.targets]})
            return

        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        body = self._read_json_body()

        if path == "/api/server/shutdown":
            self._send_json({"ok": True, "message": "Server shutting down..."})
            srv = self.http_server_ref
            if srv is not None:
                threading.Thread(target=srv.shutdown, daemon=True).start()
            return

        if path == "/api/config/library":
            raw_path = str(body.get("library_path") or "").strip()
            if not raw_path:
                self._send_json({"error": "library_path is required"}, HTTPStatus.BAD_REQUEST)
                return
            resolved = Path(raw_path).expanduser().resolve()
            if not resolved.is_dir():
                if body.get("create"):
                    resolved.mkdir(parents=True, exist_ok=True)
                else:
                    self._send_json(
                        {"error": f"Directory does not exist: {resolved}"},
                        HTTPStatus.BAD_REQUEST,
                    )
                    return
            cfg = update_library_path(raw_path)
            self._send_json({"ok": True, "library_path": cfg.library_path, "resolved": str(resolved)})
            return

        if path == "/api/config/targets":
            name = str(body.get("name") or "").strip()
            t_path = str(body.get("path") or "").strip()
            t_id = str(body.get("id") or "").strip() or None
            mode = str(body.get("mode") or "symlink").strip()
            if not name or not t_path:
                self._send_json({"error": "Both 'name' and 'path' are required"}, HTTPStatus.BAD_REQUEST)
                return
            cfg = add_target(name=name, path=t_path, target_id=t_id, mode=mode)
            self._send_json({"ok": True, "targets": [t.id for t in cfg.targets]})
            return

        # Symlink toggle: POST /api/targets/<target_id>/skills/<folder_name>
        if path.startswith("/api/targets/") and "/skills/" in path:
            rest = path[len("/api/targets/") :]
            target_id_raw, folder_raw = rest.split("/skills/", 1)
            target_id = urllib.parse.unquote(target_id_raw)
            folder_name = urllib.parse.unquote(folder_raw)
            if "enabled" not in body:
                self._send_json({"error": "Missing 'enabled' boolean"}, HTTPStatus.BAD_REQUEST)
                return
            try:
                if bool(body["enabled"]):
                    res = enable_skill_on_target(folder_name, target_id)
                else:
                    res = disable_skill_on_target(folder_name, target_id)
                self._send_json(res)
            except LinkError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        # Adopt local dir into Central Library & convert to symlink
        if path.startswith("/api/targets/") and path.endswith("/adopt"):
            target_id = urllib.parse.unquote(path[len("/api/targets/") : -len("/adopt")])
            folder_name = str(body.get("folder_name") or "").strip()
            overwrite = bool(body.get("overwrite_library", False))
            if not folder_name:
                self._send_json({"error": "folder_name is required"}, HTTPStatus.BAD_REQUEST)
                return
            try:
                res = adopt_skill_to_library(folder_name, target_id, overwrite_library=overwrite)
                self._send_json(res)
            except LinkError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        # Legacy/workspace toggle: SKILL.md <-> SKILL.md.disabled
        if path.startswith("/api/skills/") and path.endswith("/toggle"):
            skill_id = urllib.parse.unquote(path[len("/api/skills/") : -len("/toggle")])
            workspace = self._resolve_workspace(query, body)
            if "enabled" not in body:
                self._send_json({"error": "Missing 'enabled' boolean in body"}, HTTPStatus.BAD_REQUEST)
                return
            try:
                updated, changed = set_skill_enabled(
                    skill_id,
                    enabled=bool(body["enabled"]),
                    workspace=workspace,
                )
                content = read_skill_content(updated)
                self._send_json(
                    {
                        "ok": True,
                        "changed": changed,
                        "skill": updated.to_dict(include_body=True, full_content=content),
                    }
                )
            except ToggleError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/git/gitignore":
            paths = body.get("paths") or []
            if not isinstance(paths, list) or not paths:
                self._send_json({"error": "paths array is required"}, HTTPStatus.BAD_REQUEST)
                return
            try:
                res = add_to_gitignore([str(p) for p in paths])
                res["status"] = get_git_status()
                self._send_json(res)
            except GitError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/git/fetch":
            try:
                result = git_fetch()
                result["status"] = get_git_status()
                self._send_json(result)
            except GitError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/git/pull":
            try:
                result = git_pull()
                result["status"] = get_git_status()
                result["commits"] = get_git_log(limit=12)
                self._send_json(result)
            except GitError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/git/sync":
            message = str(body.get("message") or "chore(skills): sync skills")
            push = bool(body.get("push", True))
            allow_sensitive = bool(body.get("allow_sensitive", False))
            try:
                result = git_commit_and_push(
                    message=message,
                    push=push,
                    allow_sensitive=allow_sensitive,
                )
                result["status"] = get_git_status()
                result["commits"] = get_git_log(limit=12)
                self._send_json(result)
            except GitError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)


def _write_pid_file(host: str, port: int) -> Path:
    pid_file = get_pid_file()
    pid_file.parent.mkdir(parents=True, exist_ok=True)
    pid_file.write_text(
        json.dumps({"pid": os.getpid(), "host": host, "port": port}),
        encoding="utf-8",
    )
    return pid_file


def _remove_pid_file() -> None:
    pid_file = get_pid_file()
    try:
        if pid_file.is_file():
            pid_file.unlink()
    except OSError:
        pass


def run_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    workspace: Optional[str] = None,
    open_browser: bool = True,
) -> None:
    SkillManagerHandler.default_workspace = workspace
    server = ThreadingHTTPServer((host, port), SkillManagerHandler)
    SkillManagerHandler.http_server_ref = server
    _write_pid_file(host, port)

    url = f"http://{host}:{port}"
    print(f"Universal Agent Skill Manager running at {url} (PID {os.getpid()})")
    if workspace:
        print(f"Workspace: {workspace}")
    print("Press Ctrl+C, click 'Stop Server' in Web UI, or run 'agy_skills.py stop' to exit.")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
        _remove_pid_file()
        sys.exit(0)
