#!/usr/bin/env python3
"""Universal Agent Skill Manager — CLI & Local Web UI."""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
from pathlib import Path
from typing import List, Optional

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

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
from web.server import run_server

USE_COLOR = sys.stdout.isatty()


def c(text: str, code: str) -> str:
    if not USE_COLOR:
        return text
    return f"\033[{code}m{text}\033[0m"


def scope_tag(scope: str, source_name: Optional[str] = None) -> str:
    if scope == "library":
        return c("[library]", "36")
    if scope == "target_local":
        return c(f"[local:{source_name or '?'}]", "33")
    if scope == "builtin":
        return c("[builtin]", "34")
    if scope == "plugin":
        return c(f"[plugin:{source_name or '?'}]", "35")
    if scope == "workspace":
        return c("[workspace]", "32")
    return f"[{scope}]"


def _format_target_pills(targets_map: dict) -> str:
    if not targets_map:
        return ""
    parts = []
    for tid, info in targets_map.items():
        st = info.get("state")
        if st == "linked":
            parts.append(c(f"● {tid}", "32"))
        elif st == "local_dir":
            parts.append(c(f"▲ {tid}(local)", "33"))
        elif st == "other_symlink":
            parts.append(c(f"◆ {tid}(ext)", "35"))
        elif st == "broken_symlink":
            parts.append(c(f"✕ {tid}(broken)", "31"))
        else:
            parts.append(c(f"○ {tid}", "90"))
    return "  ".join(parts)


def cmd_list(args: argparse.Namespace) -> int:
    cfg = load_config()
    skills = scan_all_skills(workspace=args.workspace, cfg=cfg)

    if args.scope != "all":
        skills = [s for s in skills if s.scope == args.scope]
    if args.search:
        q = args.search.lower()
        skills = [
            s
            for s in skills
            if q in s.name.lower()
            or q in s.folder_name.lower()
            or q in s.description.lower()
            or q in (s.source_name or "").lower()
        ]

    if args.json:
        print(json.dumps([s.to_dict() for s in skills], ensure_ascii=False, indent=2))
        return 0

    if not skills:
        print("No skills matched your criteria.")
        if not cfg.resolved_library_path():
            print(c("Tip: Set your Central Skill Library first with: agy_skills.py config set-library <path>", "33"))
        return 0

    print(f"Found {c(str(len(skills)), '1')} skills:\n")
    for s in skills:
        desc = s.description.replace("\n", " ")
        if len(desc) > 84:
            desc = desc[:81] + "..."
        warn = c(f" ⚠({len(s.warnings)})", "31") if s.warnings else ""
        pills = _format_target_pills(s.targets)
        print(f"  {scope_tag(s.scope, s.source_name):<24} {c(s.name, '1')}{warn}")
        if pills:
            print(f"      Targets: {pills}")
        print(f"      {c(desc, '90')}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    skill = find_skill(args.name, workspace=args.workspace)
    if skill is None:
        print(f"Error: Skill not found: {args.name}", file=sys.stderr)
        return 1

    content = read_skill_content(skill)
    if args.json:
        print(json.dumps(skill.to_dict(include_body=True, full_content=content), ensure_ascii=False, indent=2))
        return 0

    print(f"{c(skill.name, '1')}  {scope_tag(skill.scope, skill.source_name)}")
    print(f"ID:          {skill.id}")
    print(f"File:        {skill.skill_file}")
    print(f"Updated:     {skill.updated_at} ({skill.size_bytes} bytes)")
    if skill.targets:
        print(f"Targets:     {_format_target_pills(skill.targets)}")
    if skill.assets:
        assets_str = ", ".join(f"{k}({len(v)})" for k, v in skill.assets.items())
        print(f"Assets:      {assets_str}")
    if skill.warnings:
        print(c(f"Warnings:    {'; '.join(skill.warnings)}", "31"))
    print(f"Description: {skill.description}")

    if args.full:
        print("\n" + "-" * 60)
        print(content)
    return 0


def cmd_link_toggle(args: argparse.Namespace, enable: bool) -> int:
    if args.target:
        try:
            if enable:
                res = enable_skill_on_target(args.name, args.target)
            else:
                res = disable_skill_on_target(args.name, args.target)
            state = c("LINKED", "32") if enable else c("UNLINKED", "33")
            note = "" if res["changed"] else " (no change)"
            print(f"{args.name} on [{args.target}] -> {state}{note}")
            return 0
        except LinkError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    # Fallback: workspace skill SKILL.md toggle
    try:
        skill, changed = set_skill_enabled(args.name, enabled=enable, workspace=args.workspace)
        state = c("ENABLED", "32") if skill.enabled else c("DISABLED", "33")
        print(f"{skill.name} -> {state}" + ("" if changed else " (no change)"))
        return 0
    except ToggleError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        print("Tip: For Central Library skills, specify --target <target_id>.", file=sys.stderr)
        return 1


def cmd_config(args: argparse.Namespace) -> int:
    sub = args.config_command
    if sub == "show":
        cfg = load_config()
        lib = cfg.resolved_library_path()
        print(f"Config file:  {get_config_file()}")
        print(f"Library path: {cfg.library_path or '(not set)'}")
        if lib:
            print(f"Resolved:     {lib} ({'exists' if lib.is_dir() else 'missing'})")
        print(f"Targets ({len(cfg.targets)}):")
        for t in cfg.targets:
            print(f"  - {t.id:<16} {t.name:<20} {t.path}")
        return 0

    if sub == "set-library":
        p = Path(args.path).expanduser().resolve()
        if not p.is_dir():
            if args.create:
                p.mkdir(parents=True, exist_ok=True)
            else:
                print(f"Error: Directory does not exist: {p} (use --create to create it)", file=sys.stderr)
                return 1
        cfg = update_library_path(args.path)
        print(f"Central Skill Library set to: {cfg.library_path}")
        return 0

    return 0


def cmd_targets(args: argparse.Namespace) -> int:
    sub = args.targets_command
    if sub == "list":
        cfg = load_config()
        if args.json:
            print(json.dumps([t.__dict__ for t in cfg.targets], ensure_ascii=False, indent=2))
            return 0
        if not cfg.targets:
            print("No targets configured. Run 'targets detect' or 'targets add'.")
            return 0
        for t in cfg.targets:
            exists = c("OK", "32") if t.resolved_path().is_dir() else c("MISSING", "33")
            print(f"  {c(t.id, '1'):<22} {t.name:<20} [{exists}]  {t.path}")
        return 0

    if sub == "detect":
        for item in detect_available_targets():
            mark = c("FOUND", "32") if item["exists"] else c("-----", "90")
            print(f"  [{mark}] {item['id']:<14} {item['name']:<20} {item['path']}")
        return 0

    if sub == "add":
        cfg = add_target(name=args.name, path=args.path, target_id=args.id)
        print(f"Added target '{args.name}' -> {args.path} (total: {len(cfg.targets)})")
        return 0

    if sub == "remove":
        cfg = remove_target(args.id)
        print(f"Removed target '{args.id}' (remaining: {len(cfg.targets)})")
        return 0

    if sub == "migrate":
        try:
            report = inspect_target_migration(args.id)
        except LinkError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

        print(f"Target: {report['target_name']} ({report['target_path']})")
        if report["has_git"]:
            print(c("Note: Target directory contains its own .git folder.", "33"))
        items = report["items"]
        if not items:
            print(c("All skills in this target are already cleanly symlinked.", "32"))
            return 0

        for it in items:
            print(f"  - {it['folder_name']:<30} [{it['status']}] {it['diff_summary']}")

        if args.apply_identical:
            count = 0
            for it in items:
                if it["status"] == "local_identical":
                    adopt_skill_to_library(it["folder_name"], args.id, overwrite_library=False)
                    count += 1
            print(c(f"\nConverted {count} identical local skill(s) to symlinks.", "32"))
        return 0

    return 0


def cmd_git(args: argparse.Namespace) -> int:
    sub = args.git_command
    try:
        if sub == "status":
            st = get_git_status()
            if not st.get("is_repo"):
                print(f"Error: {st.get('error')}", file=sys.stderr)
                return 1
            print(f"Repo:   {st['path']}")
            print(f"Branch: {c(st['branch'], '36')}  (ahead {st['ahead']}, behind {st['behind']})")
            if st.get("remote_url"):
                print(f"Remote: {st['remote_url']}")
            if st.get("sensitive_warnings"):
                print(c("\n⚠ SENSITIVE FILES DETECTED:", "31"))
                for sf in st["sensitive_warnings"]:
                    print(c(f"  ! {sf}", "31"))
                print(c("  Run 'git ignore <file>' to add them to .gitignore before syncing.", "33"))
            if st["clean"]:
                print(c("Working tree clean.", "32"))
            else:
                print(c(f"\nChanges ({len(st['changes'])}):", "33"))
                for ch in st["changes"]:
                    print(f"  {ch['raw_code']} {ch['path']}")
            return 0

        if sub == "ignore":
            res = add_to_gitignore(args.paths)
            print(f"Added to .gitignore: {', '.join(res['added']) or '(already ignored)'}")
            return 0

        if sub == "fetch":
            print(git_fetch()["output"])
            return 0

        if sub == "pull":
            print(git_pull()["output"])
            return 0

        if sub == "diff":
            print(get_git_diff(filepath=args.path))
            return 0

        if sub == "log":
            for item in get_git_log(limit=args.limit):
                print(f"  {c(item['hash'], '36')} {item['subject']} {c('(' + item['relative_date'] + ')', '90')}")
            return 0

        if sub == "sync":
            res = git_commit_and_push(
                message=args.message,
                push=not args.no_push,
                allow_sensitive=args.allow_sensitive,
            )
            print(res["output"])
            return 0

    except GitError as exc:
        print(f"Git error: {exc}", file=sys.stderr)
        return 1

    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    run_server(
        host=args.host,
        port=args.port,
        workspace=args.workspace,
        open_browser=not args.no_open,
    )
    return 0


def cmd_stop(_args: argparse.Namespace) -> int:
    pid_file = get_pid_file()
    if not pid_file.is_file():
        print("No running Skill Manager server found (PID file missing).")
        return 0
    try:
        info = json.loads(pid_file.read_text(encoding="utf-8"))
        pid = int(info["pid"])
    except (OSError, ValueError, KeyError):
        pid_file.unlink(missing_ok=True)
        print("Cleaned up invalid PID file.")
        return 0

    try:
        os.kill(pid, signal.SIGTERM)
        print(f"Stopped Skill Manager server (PID {pid}).")
    except ProcessLookupError:
        print(f"Server process (PID {pid}) was already stopped.")
    finally:
        pid_file.unlink(missing_ok=True)
    return 0


def cmd_status(_args: argparse.Namespace) -> int:
    pid_file = get_pid_file()
    if pid_file.is_file():
        try:
            info = json.loads(pid_file.read_text(encoding="utf-8"))
            pid = int(info["pid"])
            os.kill(pid, 0)
            print(c(f"Web UI running at http://{info.get('host', '127.0.0.1')}:{info.get('port', 8765)} (PID {pid})", "32"))
        except (OSError, ValueError, KeyError):
            print("Web UI: stopped (stale PID file)")
    else:
        print("Web UI: stopped")

    cfg = load_config()
    print(f"Library: {cfg.library_path or '(not configured)'}")
    print(f"Targets: {', '.join(t.id for t in cfg.targets) or '(none)'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agy-skills",
        description="Universal Agent Skill Manager (CLI + Local Web UI)",
    )
    parser.add_argument("-w", "--workspace", default=None, help="Optional workspace path to scan .agents/skills")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # list
    p_list = subparsers.add_parser("list", aliases=["ls"], help="List discovered skills")
    p_list.add_argument(
        "--scope",
        choices=["all", "library", "target_local", "builtin", "plugin", "workspace"],
        default="all",
    )
    p_list.add_argument("-s", "--search", default="", help="Search keyword")
    p_list.add_argument("--json", action="store_true", help="Output JSON")
    p_list.set_defaults(func=cmd_list)

    # show
    p_show = subparsers.add_parser("show", help="Show details of a skill")
    p_show.add_argument("name", help="Skill name, folder name, or full ID")
    p_show.add_argument("--full", action="store_true", help="Print full SKILL.md content")
    p_show.add_argument("--json", action="store_true", help="Output JSON")
    p_show.set_defaults(func=cmd_show)

    # enable / disable
    p_en = subparsers.add_parser("enable", help="Enable a skill on a Target (via symlink) or workspace")
    p_en.add_argument("name", help="Skill folder name")
    p_en.add_argument("-t", "--target", default=None, help="Target ID (e.g. antigravity, codex, dsh)")
    p_en.set_defaults(func=lambda a: cmd_link_toggle(a, True))

    p_dis = subparsers.add_parser("disable", help="Disable a skill on a Target (remove symlink) or workspace")
    p_dis.add_argument("name", help="Skill folder name")
    p_dis.add_argument("-t", "--target", default=None, help="Target ID (e.g. antigravity, codex, dsh)")
    p_dis.set_defaults(func=lambda a: cmd_link_toggle(a, False))

    # config
    p_cfg = subparsers.add_parser("config", help="Manage Skill Manager configuration")
    cfg_sub = p_cfg.add_subparsers(dest="config_command", required=True)
    cfg_sub.add_parser("show", help="Show current config")
    p_setlib = cfg_sub.add_parser("set-library", help="Set Central Skill Library path")
    p_setlib.add_argument("path", help="Path to your Central Skill Library folder")
    p_setlib.add_argument("--create", action="store_true", help="Create directory if missing")
    p_cfg.set_defaults(func=cmd_config)

    # targets
    p_tgt = subparsers.add_parser("targets", help="Manage Agent Targets")
    tgt_sub = p_tgt.add_subparsers(dest="targets_command", required=True)
    p_tlist = tgt_sub.add_parser("list", help="List configured targets")
    p_tlist.add_argument("--json", action="store_true")
    tgt_sub.add_parser("detect", help="Detect standard agent skill directories on this machine")
    p_tadd = tgt_sub.add_parser("add", help="Add or update a Target")
    p_tadd.add_argument("name", help="Display name (e.g. 'Claude Code')")
    p_tadd.add_argument("path", help="Target skills directory path")
    p_tadd.add_argument("--id", default=None, help="Optional custom ID")
    p_trem = tgt_sub.add_parser("remove", help="Remove a Target from config")
    p_trem.add_argument("id", help="Target ID")
    p_tmig = tgt_sub.add_parser("migrate", help="Inspect/convert local directories in a Target to symlinks")
    p_tmig.add_argument("id", help="Target ID")
    p_tmig.add_argument(
        "--apply-identical",
        action="store_true",
        help="Automatically convert local skills whose SKILL.md matches Central Library into symlinks",
    )
    p_tgt.set_defaults(func=cmd_targets)

    # git
    p_git = subparsers.add_parser("git", help="Git sync operations for the Central Skill Library")
    git_sub = p_git.add_subparsers(dest="git_command", required=True)
    git_sub.add_parser("status", help="Show git status & secret-hygiene check")
    git_sub.add_parser("fetch", help="Run git fetch --prune")
    git_sub.add_parser("pull", help="Run git pull --rebase")
    p_diff = git_sub.add_parser("diff", help="Show git diff against HEAD")
    p_diff.add_argument("path", nargs="?", default=None)
    p_log = git_sub.add_parser("log", help="Show recent commits")
    p_log.add_argument("-n", "--limit", type=int, default=10)
    p_ign = git_sub.add_parser("ignore", help="Add file paths to .gitignore")
    p_ign.add_argument("paths", nargs="+")
    p_sync = git_sub.add_parser("sync", help="Stage all, commit, and push")
    p_sync.add_argument("-m", "--message", default="chore(skills): sync skills")
    p_sync.add_argument("--no-push", action="store_true")
    p_sync.add_argument("--allow-sensitive", action="store_true", help="Override secret-hygiene block")
    p_git.set_defaults(func=cmd_git)

    # serve / stop / status
    p_serve = subparsers.add_parser("serve", aliases=["ui"], help="Start local Web UI")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("-p", "--port", type=int, default=8765)
    p_serve.add_argument("--no-open", action="store_true")
    p_serve.set_defaults(func=cmd_serve)

    p_stop = subparsers.add_parser("stop", help="Stop running local Web UI server")
    p_stop.set_defaults(func=cmd_stop)

    p_stat = subparsers.add_parser("status", help="Show server and config status")
    p_stat.set_defaults(func=cmd_status)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
