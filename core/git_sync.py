"""Git sync utilities for the global Antigravity skills repository (~/.gemini/config/skills)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from .scanner import get_global_skills_dir


class GitError(Exception):
    """Raised when a git command fails."""


def _run_git(args: List[str], repo_dir: Optional[Path] = None, timeout: int = 30) -> subprocess.CompletedProcess:
    target = repo_dir or get_global_skills_dir()
    try:
        return subprocess.run(
            ["git", *args],
            cwd=str(target),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise GitError("git is not installed or not in PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise GitError(f"git {' '.join(args)} timed out after {timeout}s.") from exc


def is_git_repo(repo_dir: Optional[Path] = None) -> bool:
    target = repo_dir or get_global_skills_dir()
    if not target.is_dir():
        return False
    res = _run_git(["rev-parse", "--is-inside-work-tree"], repo_dir=target)
    return res.returncode == 0 and res.stdout.strip() == "true"


def get_git_status(repo_dir: Optional[Path] = None) -> Dict[str, Any]:
    target = repo_dir or get_global_skills_dir()
    if not is_git_repo(target):
        return {
            "is_repo": False,
            "path": str(target),
            "error": "Directory is not a git repository.",
        }

    # Branch & upstream ahead/behind via porcelain v2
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

    # Human-friendly porcelain v1 for file list
    short_res = _run_git(["status", "--porcelain=v1"], repo_dir=target)
    changes: List[Dict[str, str]] = []
    for line in short_res.stdout.splitlines():
        if len(line) < 4:
            continue
        code = line[:2]
        filepath = line[3:].strip()
        changes.append({"code": code.strip() or "M", "raw_code": code, "path": filepath})

    # Remote URL
    remote_res = _run_git(["remote", "get-url", "origin"], repo_dir=target)
    remote_url = remote_res.stdout.strip() if remote_res.returncode == 0 else ""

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
    }


def get_git_log(limit: int = 12, repo_dir: Optional[Path] = None) -> List[Dict[str, str]]:
    target = repo_dir or get_global_skills_dir()
    if not is_git_repo(target):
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


def get_git_diff(filepath: Optional[str] = None, repo_dir: Optional[Path] = None) -> str:
    target = repo_dir or get_global_skills_dir()
    if not is_git_repo(target):
        raise GitError("Not a git repository.")

    args = ["diff", "HEAD"]
    if filepath:
        args.extend(["--", filepath])
    res = _run_git(args, repo_dir=target)
    output = res.stdout.strip()
    if not output:
        # Check untracked files
        status = get_git_status(target)
        untracked = [c["path"] for c in status.get("changes", []) if c["raw_code"] == "??"]
        if untracked:
            return "Untracked files:\n" + "\n".join(f"  + {p}" for p in untracked)
        return "(No diff against HEAD)"
    return output


def git_fetch(repo_dir: Optional[Path] = None) -> Dict[str, Any]:
    target = repo_dir or get_global_skills_dir()
    res = _run_git(["fetch", "--prune"], repo_dir=target, timeout=45)
    if res.returncode != 0:
        raise GitError(res.stderr.strip() or res.stdout.strip() or "git fetch failed")
    return {"ok": True, "output": (res.stdout + res.stderr).strip() or "Fetched origin."}


def git_pull(repo_dir: Optional[Path] = None) -> Dict[str, Any]:
    target = repo_dir or get_global_skills_dir()
    res = _run_git(["pull", "--rebase"], repo_dir=target, timeout=60)
    if res.returncode != 0:
        raise GitError(res.stderr.strip() or res.stdout.strip() or "git pull failed")
    return {"ok": True, "output": (res.stdout + res.stderr).strip() or "Already up to date."}


def git_commit_and_push(
    message: str,
    push: bool = True,
    repo_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    target = repo_dir or get_global_skills_dir()
    if not is_git_repo(target):
        raise GitError("Not a git repository.")

    clean_msg = message.strip() or "chore(skills): sync antigravity skills"
    outputs: List[str] = []

    status = get_git_status(target)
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
