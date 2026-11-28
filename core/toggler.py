"""Enable or disable Antigravity skills by toggling SKILL.md <-> SKILL.md.disabled."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

from .scanner import SkillInfo, find_skill


class ToggleError(Exception):
    """Raised when a skill cannot be toggled."""


def set_skill_enabled(
    identifier: str,
    enabled: bool,
    workspace: Optional[str] = None,
) -> Tuple[SkillInfo, bool]:
    """
    Set a skill's enabled state.

    Returns (updated_skill, changed).
    Raises ToggleError if skill is not found or not toggleable.
    """
    skill = find_skill(identifier, workspace=workspace)
    if skill is None:
        raise ToggleError(f"Skill not found: {identifier}")

    if not skill.toggleable:
        hint = (
            "Built-in skills are managed by Antigravity itself."
            if skill.scope == "builtin"
            else f"Plugin skills are managed by the '{skill.plugin_name}' plugin in Plugins Manager."
        )
        raise ToggleError(f"Cannot toggle {skill.scope} skill '{skill.name}'. {hint}")

    skill_dir = Path(skill.path)
    enabled_path = skill_dir / "SKILL.md"
    disabled_path = skill_dir / "SKILL.md.disabled"

    if enabled:
        if enabled_path.is_file():
            return skill, False
        if not disabled_path.is_file():
            raise ToggleError(f"Expected {disabled_path} to exist.")
        disabled_path.rename(enabled_path)
    else:
        if disabled_path.is_file():
            return skill, False
        if not enabled_path.is_file():
            raise ToggleError(f"Expected {enabled_path} to exist.")
        enabled_path.rename(disabled_path)

    updated = find_skill(skill.id, workspace=workspace)
    if updated is None:
        raise ToggleError(f"Skill '{skill.name}' disappeared after toggle.")
    return updated, True


def toggle_skill(identifier: str, workspace: Optional[str] = None) -> Tuple[SkillInfo, bool]:
    """Toggle a skill between enabled and disabled."""
    skill = find_skill(identifier, workspace=workspace)
    if skill is None:
        raise ToggleError(f"Skill not found: {identifier}")
    return set_skill_enabled(skill.id, not skill.enabled, workspace=workspace)
