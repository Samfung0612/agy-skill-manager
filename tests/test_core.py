"""Unit tests for Antigravity Skill Manager core modules."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from core.git_sync import get_git_status, git_commit_and_push
from core.scanner import parse_frontmatter, scan_all_skills
from core.toggler import ToggleError, set_skill_enabled, toggle_skill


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


class TestScannerAndToggler(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.global_dir = self.root / "global_skills"
        self.ws_dir = self.root / "workspace"

        # Create a global skill
        g_skill = self.global_dir / "demo-global"
        g_skill.mkdir(parents=True)
        (g_skill / "SKILL.md").write_text(
            "---\nname: demo-global\ndescription: Demo global skill\n---\n# Demo\n",
            encoding="utf-8",
        )
        (g_skill / "scripts").mkdir()
        (g_skill / "scripts" / "run.sh").write_text("#!/bin/sh\necho hi\n", encoding="utf-8")

        # Create a workspace skill
        w_skill = self.ws_dir / ".agents" / "skills" / "demo-ws"
        w_skill.mkdir(parents=True)
        (w_skill / "SKILL.md").write_text(
            "---\nname: demo-ws\ndescription: Demo workspace skill\n---\n# WS\n",
            encoding="utf-8",
        )

        self.prev_env = os.environ.get("AGY_SKILLS_DIR")
        os.environ["AGY_SKILLS_DIR"] = str(self.global_dir)

    def tearDown(self) -> None:
        if self.prev_env is None:
            os.environ.pop("AGY_SKILLS_DIR", None)
        else:
            os.environ["AGY_SKILLS_DIR"] = self.prev_env
        self.tmp.cleanup()

    def test_scan_and_toggle_global_and_workspace(self) -> None:
        skills = scan_all_skills(workspace=str(self.ws_dir))
        by_name = {s.name: s for s in skills}
        self.assertIn("demo-global", by_name)
        self.assertIn("demo-ws", by_name)
        self.assertEqual(by_name["demo-global"].assets["scripts"], ["scripts/run.sh"])
        self.assertTrue(by_name["demo-global"].enabled)

        # Disable global skill
        updated, changed = set_skill_enabled("demo-global", False, workspace=str(self.ws_dir))
        self.assertTrue(changed)
        self.assertFalse(updated.enabled)
        self.assertTrue((self.global_dir / "demo-global" / "SKILL.md.disabled").is_file())
        self.assertFalse((self.global_dir / "demo-global" / "SKILL.md").exists())

        # Toggle back on
        re_enabled, changed2 = toggle_skill("demo-global", workspace=str(self.ws_dir))
        self.assertTrue(changed2)
        self.assertTrue(re_enabled.enabled)
        self.assertTrue((self.global_dir / "demo-global" / "SKILL.md").is_file())

    def test_builtin_is_not_toggleable(self) -> None:
        skills = scan_all_skills()
        builtins = [s for s in skills if s.scope == "builtin"]
        if builtins:
            with self.assertRaises(ToggleError):
                set_skill_enabled(builtins[0].id, False)


class TestGitSync(unittest.TestCase):
    def test_git_status_and_local_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)

            (repo / "README.md").write_text("hello\n", encoding="utf-8")
            st1 = get_git_status(repo_dir=repo)
            self.assertTrue(st1["is_repo"])
            self.assertFalse(st1["clean"])
            self.assertEqual(len(st1["changes"]), 1)

            res = git_commit_and_push("initial commit", push=False, repo_dir=repo)
            self.assertTrue(res["ok"])

            st2 = get_git_status(repo_dir=repo)
            self.assertTrue(st2["clean"])


if __name__ == "__main__":
    unittest.main()
