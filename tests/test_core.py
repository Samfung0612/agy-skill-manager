"""Unit tests for Universal Agent Skill Manager (Phase 1)."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from core.config import add_target, load_config, remove_target, update_library_path
from core.git_sync import GitError, add_to_gitignore, get_git_status, git_commit_and_push
from core.linker import (
    LinkError,
    adopt_skill_to_library,
    disable_skill_on_target,
    enable_skill_on_target,
    inspect_target_migration,
)
from core.scanner import parse_frontmatter, scan_all_skills


class TestFrontmatterParser(unittest.TestCase):
    def test_single_line_and_quoted(self) -> None:
        text = '---\nname: my-skill\ndescription: "A quoted description"\n---\n# Body\n'
        fm, body, warnings = parse_frontmatter(text)
        self.assertEqual(fm["name"], "my-skill")
        self.assertEqual(fm["description"], "A quoted description")
        self.assertEqual(body.strip(), "# Body")
        self.assertEqual(warnings, [])

    def test_folded_multiline_scalar(self) -> None:
        text = "---\nname: folded-skill\ndescription: >-\n  Line one\n  line two.\n---\nHello\n"
        fm, body, warnings = parse_frontmatter(text)
        self.assertEqual(fm["name"], "folded-skill")
        self.assertEqual(fm["description"], "Line one line two.")
        self.assertEqual(warnings, [])

    def test_missing_frontmatter(self) -> None:
        fm, _, warnings = parse_frontmatter("# Just Markdown\n")
        self.assertEqual(fm, {})
        self.assertTrue(len(warnings) > 0)


class TestUniversalTargetsAndSymlinks(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cfg_file = self.root / "config.json"
        self.lib_dir = self.root / "library"
        self.target_a = self.root / "target_a"
        self.target_b = self.root / "target_b"
        self.lib_dir.mkdir()
        self.target_a.mkdir()
        self.target_b.mkdir()

        # Init git repo in Central Library
        subprocess.run(["git", "init"], cwd=self.lib_dir, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.lib_dir, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=self.lib_dir, check=True)

        # Create a skill in Central Library
        skill_dir = self.lib_dir / "alpha-skill"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text(
            "---\nname: alpha-skill\ndescription: Alpha skill\n---\n# Alpha\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "-A"], cwd=self.lib_dir, check=True)
        subprocess.run(["git", "commit", "-m", "feat: add alpha-skill"], cwd=self.lib_dir, check=True, capture_output=True)

        self.prev_cfg = os.environ.get("SKILL_MANAGER_CONFIG")
        self.prev_lib = os.environ.get("SKILL_LIBRARY_DIR")
        os.environ["SKILL_MANAGER_CONFIG"] = str(self.cfg_file)
        os.environ.pop("SKILL_LIBRARY_DIR", None)

        update_library_path(str(self.lib_dir))
        # Clear auto-detected targets and register isolated test targets
        cfg = load_config()
        for existing in list(cfg.targets):
            remove_target(existing.id)
        add_target("Agent A", str(self.target_a), target_id="agent-a")
        add_target("Agent B", str(self.target_b), target_id="agent-b")

    def tearDown(self) -> None:
        if self.prev_cfg is None:
            os.environ.pop("SKILL_MANAGER_CONFIG", None)
        else:
            os.environ["SKILL_MANAGER_CONFIG"] = self.prev_cfg
        if self.prev_lib is not None:
            os.environ["SKILL_LIBRARY_DIR"] = self.prev_lib
        self.tmp.cleanup()

    def test_symlink_enable_disable_never_dirties_git(self) -> None:
        # Enable on Agent A only
        res_on = enable_skill_on_target("alpha-skill", "agent-a")
        self.assertTrue(res_on["changed"])
        self.assertTrue((self.target_a / "alpha-skill").is_symlink())
        self.assertFalse((self.target_b / "alpha-skill").exists())

        skills = scan_all_skills()
        lib_skills = {s.folder_name: s for s in skills if s.scope == "library"}
        self.assertEqual(lib_skills["alpha-skill"].targets["agent-a"]["state"], "linked")
        self.assertEqual(lib_skills["alpha-skill"].targets["agent-b"]["state"], "unlinked")

        # Disable on Agent A
        res_off = disable_skill_on_target("alpha-skill", "agent-a")
        self.assertTrue(res_off["changed"])
        self.assertFalse((self.target_a / "alpha-skill").exists())

        # Central Library Git must remain 100% clean!
        st = get_git_status()
        self.assertTrue(st["clean"])

    def test_refuse_delete_real_dir_and_safe_adopt(self) -> None:
        # Place a real local directory in Agent B
        local_skill = self.target_b / "beta-local"
        local_skill.mkdir()
        (local_skill / "SKILL.md").write_text(
            "---\nname: beta-local\ndescription: Local only skill\n---\n# Beta\n",
            encoding="utf-8",
        )

        # Must refuse direct disable on a real directory
        with self.assertRaises(LinkError):
            disable_skill_on_target("beta-local", "agent-b")

        # Migration inspection detects it
        rep = inspect_target_migration("agent-b")
        self.assertEqual(len(rep["items"]), 1)
        self.assertEqual(rep["items"][0]["status"], "local_only")

        # Adopt imports to Central Library and converts target entry to symlink
        adopted = adopt_skill_to_library("beta-local", "agent-b")
        self.assertEqual(adopted["action"], "imported_and_linked")
        self.assertTrue((self.lib_dir / "beta-local" / "SKILL.md").is_file())
        self.assertTrue((self.target_b / "beta-local").is_symlink())


class TestGitSecretHygiene(unittest.TestCase):
    def test_blocks_sensitive_files_until_gitignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)

            (repo / "README.md").write_text("skills\n", encoding="utf-8")
            (repo / ".env").write_text("SECRET=123\n", encoding="utf-8")
            (repo / ".secrect").write_text("TOKEN=abc\n", encoding="utf-8")

            st = get_git_status(repo_dir=repo)
            self.assertIn(".env", st["sensitive_warnings"])
            self.assertIn(".secrect", st["sensitive_warnings"])

            # Commit must be blocked by secret hygiene
            with self.assertRaises(GitError):
                git_commit_and_push("should fail", push=False, repo_dir=repo)

            # Adding to .gitignore resolves warning and allows commit
            add_to_gitignore([".env", ".secrect"], repo_dir=repo)
            st2 = get_git_status(repo_dir=repo)
            self.assertEqual(st2["sensitive_warnings"], [])

            res = git_commit_and_push("chore: initial commit", push=False, repo_dir=repo)
            self.assertTrue(res["ok"])


if __name__ == "__main__":
    unittest.main()
