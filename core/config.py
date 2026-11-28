"""Externalized XDG configuration for Universal Agent Skill Manager.

Stores user-specific paths (central library, target agents, read-only sources)
outside the repository so the codebase stays 100% free of hardcoded personal paths.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, List, Optional


KNOWN_TARGET_PRESETS = [
    {
        "id": "antigravity",
        "name": "Antigravity",
        "path": "~/.gemini/config/skills",
        "mode": "symlink",
    },
    {
        "id": "codex",
        "name": "Codex",
        "path": "~/.codex/skills",
        "mode": "symlink",
    },
    {
        "id": "dsh",
        "name": "DeepSeek Harness",
        "path": "~/.dsh/skills",
        "mode": "symlink",
    },
    {
        "id": "claude-code",
        "name": "Claude Code",
        "path": "~/.claude/skills",
        "mode": "symlink",
    },
    {
        "id": "cursor",
        "name": "Cursor",
        "path": "~/.cursor/skills",
        "mode": "symlink",
    },
    {
        "id": "windsurf",
        "name": "Windsurf",
        "path": "~/.codeium/windsurf/skills",
        "mode": "symlink",
    },
]

KNOWN_READONLY_PRESETS = [
    {
        "id": "antigravity-builtin",
        "name": "Antigravity Built-in",
        "path": "~/.gemini/antigravity/builtin/skills",
        "kind": "builtin",
    },
    {
        "id": "antigravity-plugins",
        "name": "Antigravity Plugins",
        "path": "~/.gemini/config/plugins",
        "kind": "plugins_root",
    },
]


@dataclass
class TargetConfig:
    id: str
    name: str
    path: str
    mode: str = "symlink"  # "symlink" | "readonly"

    def resolved_path(self) -> Path:
        return Path(self.path).expanduser().resolve()


@dataclass
class ReadonlySourceConfig:
    id: str
    name: str
    path: str
    kind: str = "builtin"  # "builtin" | "plugins_root"

    def resolved_path(self) -> Path:
        return Path(self.path).expanduser().resolve()


@dataclass
class AppConfig:
    library_path: str = ""
    targets: List[TargetConfig] = field(default_factory=list)
    readonly_sources: List[ReadonlySourceConfig] = field(default_factory=list)

    def resolved_library_path(self) -> Optional[Path]:
        env_override = os.environ.get("SKILL_LIBRARY_DIR") or os.environ.get("AGY_SKILLS_DIR")
        raw = env_override or self.library_path
        if not raw or not raw.strip():
            return None
        return Path(raw).expanduser().resolve()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "library_path": self.library_path,
            "targets": [asdict(t) for t in self.targets],
            "readonly_sources": [asdict(r) for r in self.readonly_sources],
        }


def get_config_dir() -> Path:
    env_cfg = os.environ.get("SKILL_MANAGER_CONFIG")
    if env_cfg:
        return Path(env_cfg).expanduser().resolve().parent
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg).expanduser().resolve() / "skill-manager"
    return Path.home() / ".config" / "skill-manager"


def get_config_file() -> Path:
    env_cfg = os.environ.get("SKILL_MANAGER_CONFIG")
    if env_cfg:
        return Path(env_cfg).expanduser().resolve()
    return get_config_dir() / "config.json"


def get_pid_file() -> Path:
    return get_config_dir() / "server.pid"


def slugify_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "target"


def detect_available_targets() -> List[Dict[str, Any]]:
    """Probe standard agent directories on this machine (without modifying anything)."""
    detected: List[Dict[str, Any]] = []
    for preset in KNOWN_TARGET_PRESETS:
        p = Path(preset["path"]).expanduser()
        detected.append(
            {
                **preset,
                "exists": p.is_dir(),
                "resolved_path": str(p.resolve()) if p.exists() else str(p),
            }
        )
    return detected


def detect_available_readonly_sources() -> List[ReadonlySourceConfig]:
    found: List[ReadonlySourceConfig] = []
    for preset in KNOWN_READONLY_PRESETS:
        p = Path(preset["path"]).expanduser()
        if p.is_dir():
            found.append(ReadonlySourceConfig(**preset))
    return found


def build_default_config() -> AppConfig:
    """Create an initial config based on detected directories on this machine."""
    targets: List[TargetConfig] = []
    for item in detect_available_targets():
        if item["exists"]:
            targets.append(
                TargetConfig(
                    id=item["id"],
                    name=item["name"],
                    path=item["path"],
                    mode=item["mode"],
                )
            )
    readonly_sources = detect_available_readonly_sources()
    return AppConfig(
        library_path="",
        targets=targets,
        readonly_sources=readonly_sources,
    )


def load_config() -> AppConfig:
    cfg_file = get_config_file()
    if not cfg_file.is_file():
        return build_default_config()

    try:
        raw = json.loads(cfg_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return build_default_config()

    targets = [
        TargetConfig(
            id=str(t.get("id") or slugify_id(str(t.get("name", "target")))),
            name=str(t.get("name") or t.get("id") or "Target"),
            path=str(t.get("path") or ""),
            mode=str(t.get("mode") or "symlink"),
        )
        for t in raw.get("targets", [])
        if t.get("path")
    ]
    readonly_sources = [
        ReadonlySourceConfig(
            id=str(r.get("id") or slugify_id(str(r.get("name", "readonly")))),
            name=str(r.get("name") or r.get("id") or "Read-only"),
            path=str(r.get("path") or ""),
            kind=str(r.get("kind") or "builtin"),
        )
        for r in raw.get("readonly_sources", [])
        if r.get("path")
    ]
    return AppConfig(
        library_path=str(raw.get("library_path") or ""),
        targets=targets,
        readonly_sources=readonly_sources,
    )


def save_config(cfg: AppConfig) -> Path:
    cfg_file = get_config_file()
    cfg_file.parent.mkdir(parents=True, exist_ok=True)
    cfg_file.write_text(
        json.dumps(cfg.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return cfg_file


def update_library_path(new_path: str) -> AppConfig:
    cfg = load_config()
    cfg.library_path = new_path.strip()
    save_config(cfg)
    return cfg


def add_target(name: str, path: str, target_id: Optional[str] = None, mode: str = "symlink") -> AppConfig:
    cfg = load_config()
    tid = target_id.strip() if target_id else slugify_id(name)
    # Replace if ID already exists, else append
    updated = [t for t in cfg.targets if t.id != tid]
    updated.append(TargetConfig(id=tid, name=name.strip(), path=path.strip(), mode=mode))
    cfg.targets = updated
    save_config(cfg)
    return cfg


def remove_target(target_id: str) -> AppConfig:
    cfg = load_config()
    cfg.targets = [t for t in cfg.targets if t.id != target_id]
    save_config(cfg)
    return cfg
