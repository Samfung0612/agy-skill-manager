"""Local HTTP server for Antigravity Skill Manager Web UI."""

from __future__ import annotations

import json
import sys
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

from core.git_sync import (
    GitError,
    get_git_diff,
    get_git_log,
    get_git_status,
    git_commit_and_push,
    git_fetch,
    git_pull,
)
from core.scanner import find_skill, read_skill_content, scan_all_skills
from core.toggler import ToggleError, set_skill_enabled

INDEX_HTML_PATH = Path(__file__).parent / "index.html"


class SkillManagerHandler(BaseHTTPRequestHandler):
    default_workspace: Optional[str] = None

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Quiet request logging unless verbose needed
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
            if not INDEX_HTML_PATH.is_file():
                self._send_json({"error": "index.html not found"}, HTTPStatus.NOT_FOUND)
                return
            self._send_html(INDEX_HTML_PATH.read_bytes())
            return

        if path == "/api/skills":
            workspace = self._resolve_workspace(query)
            skills = scan_all_skills(workspace=workspace)
            counts = {
                "total": len(skills),
                "global": sum(1 for s in skills if s.scope == "global"),
                "builtin": sum(1 for s in skills if s.scope == "builtin"),
                "plugin": sum(1 for s in skills if s.scope == "plugin"),
                "workspace": sum(1 for s in skills if s.scope == "workspace"),
                "enabled": sum(1 for s in skills if s.enabled),
                "disabled": sum(1 for s in skills if not s.enabled),
            }
            self._send_json(
                {
                    "workspace": workspace or "",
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

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        body = self._read_json_body()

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
                        "git": get_git_status(),
                    }
                )
            except ToggleError as exc:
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
            message = str(body.get("message") or "chore(skills): sync antigravity skills")
            push = bool(body.get("push", True))
            try:
                result = git_commit_and_push(message=message, push=push)
                result["status"] = get_git_status()
                result["commits"] = get_git_log(limit=12)
                self._send_json(result)
            except GitError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)


def run_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    workspace: Optional[str] = None,
    open_browser: bool = True,
) -> None:
    SkillManagerHandler.default_workspace = workspace
    server = ThreadingHTTPServer((host, port), SkillManagerHandler)
    url = f"http://{host}:{port}"
    print(f"Antigravity Skill Manager running at {url}")
    if workspace:
        print(f"Workspace: {workspace}")
    print("Press Ctrl+C to stop.")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
        sys.exit(0)
