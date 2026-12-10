"""Symlink-based skill distribution and safe migration between Central Library and Targets."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import AppConfig, TargetConfig, load_config


class LinkError(Exception):
    """Raised when a symlink or migration operation cannot be completed safely."""


def _find_target(cfg: AppConfig, target_id: str) -> TargetConfig:
    for t in cfg.targets:
        if t.id == target_id:
            return t
    raise LinkError(f"Target not found: {target_id}")


def get_target_entry_state(lib_skill_dir: Optional[Path], target_entry: Path) -> Dict[str, Any]:
    """Classify the state of a skill entry inside a Target directory."""
    if not target_entry.exists() and not target_entry.is_symlink():
        return {"state": "unlinked", "enabled": False, "link_target": None}

    if target_entry.is_symlink():
        raw_link = os.readlink(target_entry)
        try:
            resolved = target_entry.resolve(strict=True)
        except OSError:
            return {"state": "broken_symlink", "enabled": False, "link_target": raw_link}

        if lib_skill_dir is not None and resolved == lib_skill_dir.resolve():
            return {"state": "linked", "enabled": True, "link_target": str(resolved)}
        return {"state": "other_symlink", "enabled": True, "link_target": str(resolved)}

    if target_entry.is_dir():
        has_enabled = (target_entry / "SKILL.md").is_file()
        return {"state": "local_dir", "enabled": has_enabled, "link_target": None}

    return {"state": "unknown", "enabled": False, "link_target": None}


def enable_skill_on_target(
    folder_name: str,
    target_id: str,
    cfg: Optional[AppConfig] = None,
) -> Dict[str, Any]:
    """Create a symlink in Target pointing to Central Library/<folder_name>."""
    cfg = cfg or load_config()
    lib_dir = cfg.resolved_library_path()
    if lib_dir is None or not lib_dir.is_dir():
        raise LinkError("Central Skill Library path is not configured or does not exist.")

    lib_skill = (lib_dir / folder_name).resolve()
    if not lib_skill.is_dir() or not (lib_skill / "SKILL.md").is_file():
        raise LinkError(f"Skill '{folder_name}' not found in Central Library ({lib_dir}).")

    target = _find_target(cfg, target_id)
    if target.mode != "symlink":
        raise LinkError(f"Target '{target.name}' is read-only.")

    target_root = target.resolved_path()
    target_root.mkdir(parents=True, exist_ok=True)
    dest = target_root / folder_name

    state_info = get_target_entry_state(lib_skill, dest)
    if state_info["state"] == "linked":
        return {"ok": True, "changed": False, "state": "linked", "target": target.id}

    if state_info["state"] == "broken_symlink":
        dest.unlink()
    elif state_info["state"] in ("local_dir", "other_symlink", "unknown"):
        raise LinkError(
            f"'{folder_name}' already exists in {target.name} as {state_info['state']}. "
            "Use Migrate/Adopt to safely convert it to a symlink."
        )

    os.symlink(str(lib_skill), str(dest))
    return {"ok": True, "changed": True, "state": "linked", "target": target.id}


def disable_skill_on_target(
    folder_name: str,
    target_id: str,
    cfg: Optional[AppConfig] = None,
) -> Dict[str, Any]:
    """Remove the symlink from Target (never touches Central Library or real directories)."""
    cfg = cfg or load_config()
    target = _find_target(cfg, target_id)
    if target.mode != "symlink":
        raise LinkError(f"Target '{target.name}' is read-only.")

    dest = target.resolved_path() / folder_name
    lib_dir = cfg.resolved_library_path()
    lib_skill = (lib_dir / folder_name).resolve() if lib_dir else None

    state_info = get_target_entry_state(lib_skill, dest)
    if state_info["state"] == "unlinked":
        return {"ok": True, "changed": False, "state": "unlinked", "target": target.id}

    if state_info["state"] in ("linked", "broken_symlink", "other_symlink"):
        dest.unlink()
        return {"ok": True, "changed": True, "state": "unlinked", "target": target.id}

    raise LinkError(
        f"Refusing to delete real directory '{dest}'. "
        "Migrate it to the Central Library first so no files are lost."
    )


def inspect_target_migration(
    target_id: str,
    cfg: Optional[AppConfig] = None,
) -> Dict[str, Any]:
    """Analyze a Target directory for real folders or broken symlinks that can be migrated."""
    cfg = cfg or load_config()
    lib_dir = cfg.resolved_library_path()
    if lib_dir is None or not lib_dir.is_dir():
        raise LinkError("Central Skill Library path is not configured or does not exist.")

    target = _find_target(cfg, target_id)
    target_root = target.resolved_path()
    if not target_root.is_dir():
        return {
            "target": target.id,
            "target_name": target.name,
            "target_path": str(target_root),
            "has_git": False,
            "items": [],
        }

    items: List[Dict[str, Any]] = []
    for entry in sorted(target_root.iterdir(), key=lambda p: p.name.lower()):
        if entry.name.startswith("."):
            continue
        is_skill_dir = entry.is_dir() and (
            (entry / "SKILL.md").is_file() or (entry / "SKILL.md.disabled").is_file()
        )
        if not entry.is_symlink() and not is_skill_dir:
            continue

        lib_candidate = lib_dir / entry.name
        state_info = get_target_entry_state(lib_candidate if lib_candidate.is_dir() else None, entry)
        if state_info["state"] == "linked":
            continue

        status = state_info["state"]
        diff_summary = ""
        if status == "local_dir":
            if lib_candidate.is_dir() and (lib_candidate / "SKILL.md").is_file():
                target_md = (entry / "SKILL.md") if (entry / "SKILL.md").is_file() else (entry / "SKILL.md.disabled")
                lib_text = (lib_candidate / "SKILL.md").read_text(encoding="utf-8", errors="replace")
                tgt_text = target_md.read_text(encoding="utf-8", errors="replace")
                if lib_text == tgt_text:
                    status = "local_identical"
                    diff_summary = "SKILL.md matches Central Library"
                else:
                    status = "local_differs"
                    diff_summary = "SKILL.md differs from Central Library"
            else:
                status = "local_only"
                diff_summary = "Not yet in Central Library"

        items.append(
            {
                "folder_name": entry.name,
                "status": status,
                "diff_summary": diff_summary,
                "link_target": state_info.get("link_target"),
            }
        )

    return {
        "target": target.id,
        "target_name": target.name,
        "target_path": str(target_root),
        "has_git": (target_root / ".git").exists(),
        "items": items,
    }


def adopt_skill_to_library(
    folder_name: str,
    target_id: str,
    overwrite_library: bool = False,
    cfg: Optional[AppConfig] = None,
) -> Dict[str, Any]:
    """Safely convert a local skill directory in Target into a symlink to Central Library."""
    cfg = cfg or load_config()
    lib_dir = cfg.resolved_library_path()
    if lib_dir is None or not lib_dir.is_dir():
        raise LinkError("Central Skill Library path is not configured or does not exist.")

    target = _find_target(cfg, target_id)
    dest = target.resolved_path() / folder_name
    lib_skill = lib_dir / folder_name

    if not dest.exists() and not dest.is_symlink():
        raise LinkError(f"'{folder_name}' does not exist in {target.name}.")

    if dest.is_symlink():
        # Replace broken or external symlink with symlink to library (if exists in library)
        if not lib_skill.is_dir():
            raise LinkError(f"'{folder_name}' is a symlink, not in Central Library.")
        dest.unlink()
        os.symlink(str(lib_skill.resolve()), str(dest))
        return {"ok": True, "action": "relinked", "folder_name": folder_name, "target": target.id}

    # Normalize disabled SKILL.md.disabled back to SKILL.md before importing
    if not (dest / "SKILL.md").is_file() and (dest / "SKILL.md.disabled").is_file():
        (dest / "SKILL.md.disabled").rename(dest / "SKILL.md")

    if not lib_skill.exists():
        shutil.copytree(dest, lib_skill)
        action = "imported_and_linked"
    elif overwrite_library:
        shutil.rmtree(lib_skill)
        shutil.copytree(dest, lib_skill)
        action = "overwrote_library_and_linked"
    else:
        action = "linked_to_existing_library"

    # Replace local dir with symlink
    shutil.rmtree(dest)
    os.symlink(str(lib_skill.resolve()), str(dest))
    return {"ok": True, "action": action, "folder_name": folder_name, "target": target.id}
