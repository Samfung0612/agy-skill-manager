"""Discover and parse Antigravity skills across Global, Built-in, Plugin, and Workspace scopes."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple


DEFAULT_GLOBAL_SKILLS_DIR = Path.home() / ".gemini" / "config" / "skills"
DEFAULT_BUILTIN_SKILLS_DIR = Path.home() / ".gemini" / "antigravity" / "builtin" / "skills"
DEFAULT_PLUGINS_DIR = Path.home() / ".gemini" / "config" / "plugins"
WORKSPACE_AGENT_DIRS = (".agents", ".agent", "_agents", "_agent")
ASSET_SUBDIRS = ("scripts", "references", "examples", "resources")


@dataclass
class SkillInfo:
    id: str  # unique key: "<scope>:<plugin_or_root>:<folder_name>"
    name: str
    folder_name: str
    description: str
    scope: str  # "global" | "builtin" | "plugin" | "workspace"
    enabled: bool
    toggleable: bool
    path: str  # absolute path to skill directory
    skill_file: str  # absolute path to SKILL.md or SKILL.md.disabled
    plugin_name: Optional[str]
    assets: Dict[str, List[str]]
    warnings: List[str]
    updated_at: str
    size_bytes: int
    frontmatter: Dict[str, str]
    body_preview: str

    def to_dict(self, include_body: bool = False, full_content: Optional[str] = None) -> dict:
        data = asdict(self)
        if include_body and full_content is not None:
            data["content"] = full_content
        return data


def parse_frontmatter(text: str) -> Tuple[Dict[str, str], str, List[str]]:
    """Parse simple YAML frontmatter from SKILL.md without external dependencies."""
    warnings: List[str] = []
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        warnings.append("Missing YAML frontmatter (---)")
        return {}, text, warnings

    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break

    if end_idx is None:
        warnings.append("Unclosed YAML frontmatter (missing closing ---)")
        return {}, text, warnings

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :]).lstrip("\n")
    data: Dict[str, str] = {}

    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue

        match = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if not match:
            i += 1
            continue

        key = match.group(1).strip()
        raw_val = match.group(2).strip()

        # Block scalar: >, >-, |, |-
        if raw_val in (">", ">-", "|", "|-"):
            block_lines: List[str] = []
            i += 1
            base_indent: Optional[int] = None
            while i < len(fm_lines):
                sub = fm_lines[i]
                if sub.strip() == "":
                    block_lines.append("")
                    i += 1
                    continue
                indent = len(sub) - len(sub.lstrip(" "))
                if indent == 0:
                    break
                if base_indent is None:
                    base_indent = indent
                block_lines.append(sub[min(indent, base_indent) :])
                i += 1
            if raw_val.startswith(">"):
                # Folded scalar
                folded = " ".join(part.strip() for part in block_lines if part.strip())
                data[key] = folded.strip()
            else:
                data[key] = "\n".join(block_lines).strip()
            continue

        # Multi-line plain scalar (indented continuation lines)
        if raw_val == "":
            cont_lines: List[str] = []
            i += 1
            while i < len(fm_lines):
                sub = fm_lines[i]
                if sub.strip() == "":
                    i += 1
                    continue
                if len(sub) - len(sub.lstrip(" ")) == 0:
                    break
                cont_lines.append(sub.strip())
                i += 1
            data[key] = " ".join(cont_lines).strip()
            continue

        # Single-line value (strip matching quotes)
        if (raw_val.startswith('"') and raw_val.endswith('"')) or (
            raw_val.startswith("'") and raw_val.endswith("'")
        ):
            raw_val = raw_val[1:-1]
        data[key] = raw_val
        i += 1

    if not data.get("name"):
        warnings.append("Missing 'name' in frontmatter")
    if not data.get("description"):
        warnings.append("Missing 'description' in frontmatter")

    return data, body, warnings


def _collect_assets(skill_dir: Path) -> Dict[str, List[str]]:
    assets: Dict[str, List[str]] = {}
    for sub in ASSET_SUBDIRS:
        sub_path = skill_dir / sub
        if sub_path.is_dir():
            files = sorted(
                str(p.relative_to(skill_dir))
                for p in sub_path.rglob("*")
                if p.is_file() and not p.name.startswith(".")
            )
            if files:
                assets[sub] = files
    return assets


def _scan_skills_dir(
    root: Path,
    scope: str,
    toggleable: bool,
    plugin_name: Optional[str] = None,
) -> List[SkillInfo]:
    results: List[SkillInfo] = []
    if not root.exists() or not root.is_dir():
        return results

    try:
        entries = sorted(root.iterdir(), key=lambda p: p.name.lower())
    except PermissionError:
        return results

    for entry in entries:
        if not entry.is_dir() or entry.name.startswith("."):
            continue

        enabled_file = entry / "SKILL.md"
        disabled_file = entry / "SKILL.md.disabled"

        if enabled_file.is_file():
            skill_file = enabled_file
            enabled = True
        elif disabled_file.is_file():
            skill_file = disabled_file
            enabled = False
        else:
            continue

        try:
            content = skill_file.read_text(encoding="utf-8", errors="replace")
            stat = skill_file.stat()
        except OSError:
            continue

        fm, body, warnings = parse_frontmatter(content)
        name = fm.get("name") or entry.name
        description = fm.get("description") or "(No description)"
        updated_at = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")

        scope_key = plugin_name or "root"
        skill_id = f"{scope}:{scope_key}:{entry.name}"

        preview_lines = [ln for ln in body.splitlines() if ln.strip()][:6]
        body_preview = "\n".join(preview_lines)

        results.append(
            SkillInfo(
                id=skill_id,
                name=name,
                folder_name=entry.name,
                description=description,
                scope=scope,
                enabled=enabled,
                toggleable=toggleable,
                path=str(entry.resolve()),
                skill_file=str(skill_file.resolve()),
                plugin_name=plugin_name,
                assets=_collect_assets(entry),
                warnings=warnings,
                updated_at=updated_at,
                size_bytes=stat.st_size,
                frontmatter=fm,
                body_preview=body_preview,
            )
        )

    return results


def get_global_skills_dir() -> Path:
    env_dir = os.environ.get("AGY_SKILLS_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return DEFAULT_GLOBAL_SKILLS_DIR


def scan_all_skills(workspace: Optional[str] = None) -> List[SkillInfo]:
    """Scan all Antigravity skill locations and return a sorted list of SkillInfo."""
    skills: List[SkillInfo] = []

    # 1. Global skills (~/.gemini/config/skills)
    skills.extend(
        _scan_skills_dir(
            get_global_skills_dir(),
            scope="global",
            toggleable=True,
        )
    )

    # 2. Built-in skills (~/.gemini/antigravity/builtin/skills)
    skills.extend(
        _scan_skills_dir(
            DEFAULT_BUILTIN_SKILLS_DIR,
            scope="builtin",
            toggleable=False,
        )
    )

    # 3. Plugin skills (~/.gemini/config/plugins/<plugin>/skills)
    if DEFAULT_PLUGINS_DIR.is_dir():
        for plugin_dir in sorted(DEFAULT_PLUGINS_DIR.iterdir(), key=lambda p: p.name.lower()):
            if not plugin_dir.is_dir() or plugin_dir.name.startswith("."):
                continue
            plugin_skills_dir = plugin_dir / "skills"
            if plugin_skills_dir.is_dir():
                skills.extend(
                    _scan_skills_dir(
                        plugin_skills_dir,
                        scope="plugin",
                        toggleable=False,
                        plugin_name=plugin_dir.name,
                    )
                )

    # 4. Workspace skills (<workspace>/.agents/skills, etc.)
    if workspace:
        ws_root = Path(workspace).expanduser().resolve()
        if ws_root.is_dir():
            for agent_dir in WORKSPACE_AGENT_DIRS:
                ws_skills = ws_root / agent_dir / "skills"
                if ws_skills.is_dir():
                    skills.extend(
                        _scan_skills_dir(
                            ws_skills,
                            scope="workspace",
                            toggleable=True,
                            plugin_name=agent_dir,
                        )
                    )

    return skills


def find_skill(identifier: str, workspace: Optional[str] = None) -> Optional[SkillInfo]:
    """Find a skill by exact ID, exact name, or folder_name (prefers global/workspace)."""
    skills = scan_all_skills(workspace=workspace)
    # Exact ID match first
    for s in skills:
        if s.id == identifier:
            return s
    # Exact name or folder_name match (prefer global -> workspace -> plugin -> builtin)
    priority = {"global": 0, "workspace": 1, "plugin": 2, "builtin": 3}
    matches = [
        s
        for s in skills
        if s.name.lower() == identifier.lower() or s.folder_name.lower() == identifier.lower()
    ]
    if not matches:
        return None
    matches.sort(key=lambda s: priority.get(s.scope, 99))
    return matches[0]


def read_skill_content(skill: SkillInfo) -> str:
    return Path(skill.skill_file).read_text(encoding="utf-8", errors="replace")
