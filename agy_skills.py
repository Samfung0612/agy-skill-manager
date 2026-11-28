#!/usr/bin/env python3
"""Antigravity Skill Manager — CLI & Local Web UI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

# Allow running directly as a script from any working directory
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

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
from core.toggler import ToggleError, set_skill_enabled, toggle_skill
from web.server import run_server


# ANSI helpers (auto-disabled if stdout is not a TTY)
USE_COLOR = sys.stdout.isatty()


def c(text: str, code: str) -> str:
    if not USE_COLOR:
        return text
    return f"\033[{code}m{text}\033[0m"


def scope_tag(scope: str, plugin_name: Optional[str] = None) -> str:
    if scope == "global":
        return c("[global]", "36")
    if scope == "builtin":
        return c("[builtin]", "34")
    if scope == "plugin":
        label = f"[plugin:{plugin_name}]" if plugin_name else "[plugin]"
        return c(label, "35")
    if scope == "workspace":
        return c("[workspace]", "32")
    return f"[{scope}]"


def status_tag(enabled: bool) -> str:
    return c("ON ", "32") if enabled else c("OFF", "33")


def cmd_list(args: argparse.Namespace) -> int:
    skills = scan_all_skills(workspace=args.workspace)

    if args.scope != "all":
        skills = [s for s in skills if s.scope == args.scope]
    if args.status == "enabled":
        skills = [s for s in skills if s.enabled]
    elif args.status == "disabled":
        skills = [s for s in skills if not s.enabled]
    if args.search:
        q = args.search.lower()
        skills = [
            s
            for s in skills
            if q in s.name.lower()
            or q in s.folder_name.lower()
            or q in s.description.lower()
            or q in (s.plugin_name or "").lower()
        ]

    if args.json:
        print(json.dumps([s.to_dict() for s in skills], ensure_ascii=False, indent=2))
        return 0

    if not skills:
        print("No skills matched your criteria.")
        return 0

    print(f"Found {c(str(len(skills)), '1')} skills:\n")
    for s in skills:
        desc = s.description.replace("\n", " ")
        if len(desc) > 84:
            desc = desc[:81] + "..."
        warn = c(f" ⚠({len(s.warnings)})", "31") if s.warnings else ""
        print(f"  {status_tag(s.enabled)} {scope_tag(s.scope, s.plugin_name):<24} {c(s.name, '1')}{warn}")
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

    print(f"{c(skill.name, '1')}  {status_tag(skill.enabled)}  {scope_tag(skill.scope, skill.plugin_name)}")
    print(f"ID:          {skill.id}")
    print(f"File:        {skill.skill_file}")
    print(f"Updated:     {skill.updated_at} ({skill.size_bytes} bytes)")
    print(f"Toggleable:  {'yes' if skill.toggleable else 'no (read-only)'}")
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


def cmd_toggle_action(args: argparse.Namespace, target_enabled: Optional[bool]) -> int:
    try:
        if target_enabled is None:
            skill, changed = toggle_skill(args.name, workspace=args.workspace)
        else:
            skill, changed = set_skill_enabled(args.name, enabled=target_enabled, workspace=args.workspace)
    except ToggleError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    state_str = c("ENABLED", "32") if skill.enabled else c("DISABLED", "33")
    if changed:
        print(f"{skill.name} -> {state_str} ({skill.skill_file})")
    else:
        print(f"{skill.name} is already {state_str}.")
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
            if st["clean"]:
                print(c("Working tree clean.", "32"))
            else:
                print(c(f"\nChanges ({len(st['changes'])}):", "33"))
                for ch in st["changes"]:
                    print(f"  {ch['raw_code']} {ch['path']}")
            return 0

        if sub == "fetch":
            res = git_fetch()
            print(res["output"])
            return 0

        if sub == "pull":
            res = git_pull()
            print(res["output"])
            return 0

        if sub == "diff":
            print(get_git_diff(filepath=args.path))
            return 0

        if sub == "log":
            commits = get_git_log(limit=args.limit)
            for item in commits:
                print(f"  {c(item['hash'], '36')} {item['subject']} {c('(' + item['relative_date'] + ')', '90')}")
            return 0

        if sub == "sync":
            res = git_commit_and_push(message=args.message, push=not args.no_push)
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agy-skills",
        description="Antigravity Skill Manager (CLI + Local Web UI)",
    )
    parser.add_argument(
        "-w",
        "--workspace",
        default=None,
        help="Optional workspace path to also scan .agents/skills",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # list
    p_list = subparsers.add_parser("list", aliases=["ls"], help="List discovered skills")
    p_list.add_argument(
        "--scope",
        choices=["all", "global", "builtin", "plugin", "workspace"],
        default="all",
        help="Filter by skill scope",
    )
    p_list.add_argument(
        "--status",
        choices=["all", "enabled", "disabled"],
        default="all",
        help="Filter by enabled/disabled status",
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

    # enable / disable / toggle
    p_en = subparsers.add_parser("enable", help="Enable a disabled Global/Workspace skill")
    p_en.add_argument("name", help="Skill name, folder name, or full ID")
    p_en.set_defaults(func=lambda a: cmd_toggle_action(a, True))

    p_dis = subparsers.add_parser("disable", help="Disable a Global/Workspace skill")
    p_dis.add_argument("name", help="Skill name, folder name, or full ID")
    p_dis.set_defaults(func=lambda a: cmd_toggle_action(a, False))

    p_tog = subparsers.add_parser("toggle", help="Toggle a Global/Workspace skill")
    p_tog.add_argument("name", help="Skill name, folder name, or full ID")
    p_tog.set_defaults(func=lambda a: cmd_toggle_action(a, None))

    # git
    p_git = subparsers.add_parser("git", help="Git sync operations for ~/.gemini/config/skills")
    git_sub = p_git.add_subparsers(dest="git_command", required=True)

    git_sub.add_parser("status", help="Show git status of global skills repo")
    git_sub.add_parser("fetch", help="Run git fetch --prune")
    git_sub.add_parser("pull", help="Run git pull --rebase")

    p_diff = git_sub.add_parser("diff", help="Show git diff against HEAD")
    p_diff.add_argument("path", nargs="?", default=None, help="Optional file path")

    p_log = git_sub.add_parser("log", help="Show recent commits")
    p_log.add_argument("-n", "--limit", type=int, default=10, help="Number of commits")

    p_sync = git_sub.add_parser("sync", help="Stage all, commit, and push")
    p_sync.add_argument(
        "-m",
        "--message",
        default="chore(skills): sync antigravity skills",
        help="Commit message",
    )
    p_sync.add_argument("--no-push", action="store_true", help="Commit locally without pushing")
    p_git.set_defaults(func=cmd_git)

    # serve
    p_serve = subparsers.add_parser("serve", aliases=["ui"], help="Start local Web UI")
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    p_serve.add_argument("-p", "--port", type=int, default=8765, help="Port (default: 8765)")
    p_serve.add_argument("--no-open", action="store_true", help="Do not auto-open browser")
    p_serve.set_defaults(func=cmd_serve)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
