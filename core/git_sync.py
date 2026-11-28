"""Git sync utilities with secret-hygiene protection for the Central Skill Library."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import AppConfig, load_config


class GitError(Exception):
    """Raised when a git command fails or is blocked by safety checks."""


SENSITIVE_NAME_PATTERNS = (
    re.compile(r"(^|/)\.env(\..+)?$", re.IGNORECASE),
    re.compile(r"(^|/)\.?secre[ct]{1,2}s?(\..+)?$", re.IGNORECASE),
    re.compile(r"\.(pem|key|p12|pfx|jks)$", re.IGNORECASE),
    re.compile(r"(^|/)(id_rsa|id_ed25519|credentials\.json|secrets\.ya?ml)$", re.IGNORECASE),
    re.compile(r"(^|/).*token.*\.(json|txt|env|ya?ml)$", re.IGNORECASE),
)


def _resolve_repo_dir(repo_dir: Optional[Path] = None, cfg: Optional[AppConfig] = None) -> Optional[Path]:
    if repo_dir is not None:
        return repo_dir
    cfg = cfg or load_config()
    return cfg.resolved_library_path()


def _run_git(args: List[str], repo_dir: Path, timeout: int = 30) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            ["git", *args],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise GitError("git is not installed or not in PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise GitError(f"git {' '.join(args)} timed out after {timeout}s.") from exc


def is_git_repo(repo_dir: Optional[Path] = None, cfg: Optional[AppConfig] = None) -> bool:
    target = _resolve_repo_dir(repo_dir, cfg)
    if target is None or not target.is_dir():
        return False
    res = _run_git(["rev-parse", "--is-inside-work-tree"], repo_dir=target)
    return res.returncode == 0 and res.stdout.strip() == "true"


def detect_sensitive_files(changes: List[Dict[str, str]]) -> List[str]:
    """Return file paths from git status changes that match sensitive secret patterns."""
    flagged: List[str] = []
    for ch in changes:
        path = ch.get("path", "")
        if any(pat.search(path) for pat in SENSITIVE_NAME_PATTERNS):
            flagged.append(path)
    return flagged


def get_git_status(repo_dir: Optional[Path] = None, cfg: Optional[AppConfig] = None) -> Dict[str, Any]:
    target = _resolve_repo_dir(repo_dir, cfg)
    if target is None:
        return {
            "is_repo": False,
            "path": "",
            "error": "Central Skill Library path is not configured yet.",
            "sensitive_warnings": [],
        }
    if not is_git_repo(target):
        return {
            "is_repo": False,
            "path": str(target),
            "error": "Library directory is not a git repository.",
            "sensitive_warnings": [],
        }

    status_res = _run_git(["status", "--porcelain=v2", "--branch"], repo_dir=target)
    branch = "detached"
    upstream = ""
    ahead = 0
    behind = 0

    for line in status_res.stdout.splitlines():
        if line.startswith("# branch.head "):
            branch = line.split(" ", 2)[2].strip()
        elif line.startswith("# branch.upstream "):
            upstream = line.split(" ", 2)[2].strip()
        elif line.startswith("# branch.ab "):
            parts = line.split()
            for part in parts[2:]:
                if part.startswith("+"):
                    ahead = int(part[1:])
                elif part.startswith("-"):
                    behind = int(part[1:])

    short_res = _run_git(["status", "--porcelain=v1"], repo_dir=target)
    changes: List[Dict[str, str]] = []
    for line in short_res.stdout.splitlines():
        if len(line) < 4:
            continue
        code = line[:2]
        filepath = line[3:].strip()
        changes.append({"code": code.strip() or "M", "raw_code": code, "path": filepath})

    remote_res = _run_git(["remote", "get-url", "origin"], repo_dir=target)
    remote_url = remote_res.stdout.strip() if remote_res.returncode == 0 else ""

    sensitive = detect_sensitive_files(changes)

    return {
        "is_repo": True,
        "path": str(target),
        "branch": branch,
        "upstream": upstream,
        "remote_url": remote_url,
        "ahead": ahead,
        "behind": behind,
        "clean": len(changes) == 0,
        "changes": changes,
        "sensitive_warnings": sensitive,
    }


def add_to_gitignore(paths: List[str], repo_dir: Optional[Path] = None, cfg: Optional[AppConfig] = None) -> Dict[str, Any]:
    """Append paths to .gitignore in the Central Skill Library (deduplicated)."""
    target = _resolve_repo_dir(repo_dir, cfg)
    if target is None or not target.is_dir():
        raise GitError("Library directory is not configured.")

    gitignore = target / ".gitignore"
    existing_lines = (
        gitignore.read_text(encoding="utf-8").splitlines()
        if gitignore.is_file()
        else []
    )
    existing_set = {ln.strip() for ln in existing_lines}
    added: List[str] = []
    for p in paths:
        clean = p.strip()
        if clean and clean not in existing_set:
            existing_lines.append(clean)
            existing_set.add(clean)
            added.append(clean)

    if added:
        gitignore.write_text("\n".join(existing_lines).rstrip("\n") + "\n", encoding="utf-8")

    return {"ok": True, "added": added, "gitignore": str(gitignore)}


def get_git_log(limit: int = 12, repo_dir: Optional[Path] = None, cfg: Optional[AppConfig] = None) -> List[Dict[str, str]]:
    target = _resolve_repo_dir(repo_dir, cfg)
    if target is None or not is_git_repo(target):
        return []

    fmt = "%h%x1f%ar%x1f%an%x1f%s"
    res = _run_git(["log", f"-n{limit}", f"--pretty=format:{fmt}"], repo_dir=target)
    if res.returncode != 0:
        return []

    commits: List[Dict[str, str]] = []
    for line in res.stdout.splitlines():
        parts = line.split("\x1f")
        if len(parts) == 4:
            commits.append(
                {
                    "hash": parts[0],
                    "relative_date": parts[1],
                    "author": parts[2],
                    "subject": parts[3],
                }
            )
    return commits


def get_git_diff(filepath: Optional[str] = None, repo_dir: Optional[Path] = None, cfg: Optional[AppConfig] = None) -> str:
    target = _resolve_repo_dir(repo_dir, cfg)
    if target is None or not is_git_repo(target):
        raise GitError("Library directory is not a git repository.")

    args = ["diff", "HEAD"]
    if filepath:
        args.extend(["--", filepath])
    res = _run_git(args, repo_dir=target)
    output = res.stdout.strip()
    if not output:
        status = get_git_status(target)
        untracked = [c["path"] for c in status.get("changes", []) if c["raw_code"] == "??"]
        if untracked:
            return "Untracked files:\n" + "\n".join(f"  + {p}" for p in untracked)
        return "(No diff against HEAD)"
    return output


def git_fetch(repo_dir: Optional[Path] = None, cfg: Optional[AppConfig] = None) -> Dict[str, Any]:
    target = _resolve_repo_dir(repo_dir, cfg)
    if target is None or not is_git_repo(target):
        raise GitError("Library directory is not a git repository.")
    res = _run_git(["fetch", "--prune"], repo_dir=target, timeout=45)
    if res.returncode != 0:
        raise GitError(res.stderr.strip() or res.stdout.strip() or "git fetch failed")
    return {"ok": True, "output": (res.stdout + res.stderr).strip() or "Fetched origin."}


def git_pull(repo_dir: Optional[Path] = None, cfg: Optional[AppConfig] = None) -> Dict[str, Any]:
    target = _resolve_repo_dir(repo_dir, cfg)
    if target is None or not is_git_repo(target):
        raise GitError("Library directory is not a git repository.")
    res = _run_git(["pull", "--rebase"], repo_dir=target, timeout=60)
    if res.returncode != 0:
        raise GitError(res.stderr.strip() or res.stdout.strip() or "git pull failed")
    return {"ok": True, "output": (res.stdout + res.stderr).strip() or "Already up to date."}


def git_commit_and_push(
    message: str,
    push: bool = True,
    allow_sensitive: bool = False,
    repo_dir: Optional[Path] = None,
    cfg: Optional[AppConfig] = None,
) -> Dict[str, Any]:
    target = _resolve_repo_dir(repo_dir, cfg)
    if target is None or not is_git_repo(target):
        raise GitError("Library directory is not a git repository.")

    status = get_git_status(target)
    sensitive = status.get("sensitive_warnings", [])
    if sensitive and not allow_sensitive:
        raise GitError(
            "Blocked commit due to potential secret files: "
            + ", ".join(sensitive)
            + ". Add them to .gitignore first."
        )

    clean_msg = message.strip() or "chore(skills): sync skills"
    outputs: List[str] = []

    if not status["clean"]:
        add_res = _run_git(["add", "-A"], repo_dir=target)
        if add_res.returncode != 0:
            raise GitError(add_res.stderr.strip() or "git add failed")

        commit_res = _run_git(["commit", "-m", clean_msg], repo_dir=target)
        if commit_res.returncode != 0:
            raise GitError(commit_res.stderr.strip() or commit_res.stdout.strip() or "git commit failed")
        outputs.append(commit_res.stdout.strip())
    else:
        outputs.append("Working tree clean (no new commit needed).")

    if push:
        push_res = _run_git(["push"], repo_dir=target, timeout=60)
        if push_res.returncode != 0:
            raise GitError(push_res.stderr.strip() or push_res.stdout.strip() or "git push failed")
        push_out = (push_res.stdout + "\n" + push_res.stderr).strip()
        if push_out:
            outputs.append(push_out)

    return {"ok": True, "output": "\n".join(o for o in outputs if o)}
