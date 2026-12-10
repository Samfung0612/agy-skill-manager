"""Discover and parse Agent Skills across Central Library, Targets, Read-only Sources, and Workspaces."""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import AppConfig, load_config
from .linker import get_target_entry_state

WORKSPACE_AGENT_DIRS = (".agents", ".agent", "_agents", "_agent")
ASSET_SUBDIRS = ("scripts", "references", "examples", "resources")


@dataclass
class SkillInfo:
    id: str  # unique key: "<scope>:<source>:<folder_name>"
    name: str
    folder_name: str
    description: str
    scope: str  # "library" | "target_local" | "builtin" | "plugin" | "workspace"
    enabled: bool
    toggleable: bool
    path: str
    skill_file: str
    source_name: Optional[str]
    assets: Dict[str, List[str]]
    warnings: List[str]
    updated_at: str
    size_bytes: int
    frontmatter: Dict[str, str]
    body_preview: str
    targets: Dict[str, Dict[str, Any]] = field(default_factory=dict)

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
                folded = " ".join(part.strip() for part in block_lines if part.strip())
                data[key] = folded.strip()
            else:
                data[key] = "\n".join(block_lines).strip()
            continue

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


def _build_skill_info(
    entry: Path,
    scope: str,
    toggleable: bool,
    source_name: Optional[str] = None,
    targets_map: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Optional[SkillInfo]:
    enabled_file = entry / "SKILL.md"
    disabled_file = entry / "SKILL.md.disabled"

    if enabled_file.is_file():
        skill_file = enabled_file
        enabled = True
    elif disabled_file.is_file():
        skill_file = disabled_file
        enabled = False
    else:
        return None

    try:
        content = skill_file.read_text(encoding="utf-8", errors="replace")
        stat = skill_file.stat()
    except OSError:
        return None

    fm, body, warnings = parse_frontmatter(content)
    name = fm.get("name") or entry.name
    description = fm.get("description") or "(No description)"
    updated_at = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")

    scope_key = source_name or "root"
    skill_id = f"{scope}:{scope_key}:{entry.name}"

    preview_lines = [ln for ln in body.splitlines() if ln.strip()][:6]
    body_preview = "\n".join(preview_lines)

    return SkillInfo(
        id=skill_id,
        name=name,
        folder_name=entry.name,
        description=description,
        scope=scope,
        enabled=enabled,
        toggleable=toggleable,
        path=str(entry.resolve()),
        skill_file=str(skill_file.resolve()),
        source_name=source_name,
        assets=_collect_assets(entry),
        warnings=warnings,
        updated_at=updated_at,
        size_bytes=stat.st_size,
        frontmatter=fm,
        body_preview=body_preview,
        targets=targets_map or {},
    )


def _scan_dir(
    root: Path,
    scope: str,
    toggleable: bool,
    source_name: Optional[str] = None,
) -> List[SkillInfo]:
    results: List[SkillInfo] = []
    if not root.exists() or not root.is_dir():
        return results

    try:
        entries = sorted(root.iterdir(), key=lambda p: p.name.lower())
    except PermissionError:
        return results

    for entry in entries:
        if entry.name.startswith(".") or not entry.is_dir():
            continue
        info = _build_skill_info(entry, scope=scope, toggleable=toggleable, source_name=source_name)
        if info:
            results.append(info)
    return results


def scan_all_skills(
    workspace: Optional[str] = None,
    cfg: Optional[AppConfig] = None,
) -> List[SkillInfo]:
    """Scan Central Library (with per-target link status), target-only locals, readonly sources, and workspace."""
    cfg = cfg or load_config()
    skills: List[SkillInfo] = []
    lib_dir = cfg.resolved_library_path()
    library_folders: set = set()

    # 1. Central Library skills (with matrix state across all configured targets)
    if lib_dir is not None and lib_dir.is_dir():
        try:
            entries = sorted(lib_dir.iterdir(), key=lambda p: p.name.lower())
        except PermissionError:
            entries = []

        for entry in entries:
            if entry.name.startswith(".") or not entry.is_dir():
                continue
            targets_map: Dict[str, Dict[str, Any]] = {}
            any_enabled = False
            for tgt in cfg.targets:
                tgt_entry = tgt.resolved_path() / entry.name
                st = get_target_entry_state(entry, tgt_entry)
                targets_map[tgt.id] = {
                    "target_name": tgt.name,
                    **st,
                }
                if st["enabled"]:
                    any_enabled = True

            info = _build_skill_info(
                entry,
                scope="library",
                toggleable=True,
                source_name="library",
                targets_map=targets_map,
            )
            if info:
                # For library skills, enabled reflects whether at least one target has it active
                # (or true if no targets configured yet)
                info.enabled = any_enabled if cfg.targets else True
                skills.append(info)
                library_folders.add(entry.name)

    # 2. Target-only local skills (present in a target dir but NOT in Central Library)
    for tgt in cfg.targets:
        tgt_root = tgt.resolved_path()
        if not tgt_root.is_dir():
            continue
        try:
            entries = sorted(tgt_root.iterdir(), key=lambda p: p.name.lower())
        except PermissionError:
            continue

        for entry in entries:
            if entry.name.startswith("."):
                continue
            if entry.name in library_folders:
                continue
            if not entry.is_dir():
                continue
            st = get_target_entry_state(None, entry)
            info = _build_skill_info(
                entry,
                scope="target_local",
                toggleable=False,
                source_name=tgt.id,
                targets_map={tgt.id: {"target_name": tgt.name, **st}},
            )
            if info:
                skills.append(info)

    # 3. Read-only sources (e.g., Built-in & Plugins)
    for ro in cfg.readonly_sources:
        ro_path = ro.resolved_path()
        if not ro_path.is_dir():
            continue
        if ro.kind == "plugins_root":
            for plugin_dir in sorted(ro_path.iterdir(), key=lambda p: p.name.lower()):
                if not plugin_dir.is_dir() or plugin_dir.name.startswith("."):
                    continue
                plugin_skills = plugin_dir / "skills"
                if plugin_skills.is_dir():
                    skills.extend(
                        _scan_dir(
                            plugin_skills,
                            scope="plugin",
                            toggleable=False,
                            source_name=plugin_dir.name,
                        )
                    )
        else:
            skills.extend(
                _scan_dir(
                    ro_path,
                    scope="builtin",
                    toggleable=False,
                    source_name=ro.id,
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
                        _scan_dir(
                            ws_skills,
                            scope="workspace",
                            toggleable=True,
                            source_name=agent_dir,
                        )
                    )

    return skills


def find_skill(
    identifier: str,
    workspace: Optional[str] = None,
    cfg: Optional[AppConfig] = None,
) -> Optional[SkillInfo]:
    """Find a skill by exact ID, exact name, or folder_name."""
    skills = scan_all_skills(workspace=workspace, cfg=cfg)
    for s in skills:
        if s.id == identifier:
            return s
    priority = {"library": 0, "workspace": 1, "target_local": 2, "plugin": 3, "builtin": 4}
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
