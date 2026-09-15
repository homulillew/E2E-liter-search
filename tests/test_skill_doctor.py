"""Doctor must detect incomplete or crossed Wiki roles in an installed project."""

from __future__ import annotations

import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

import harness_support as support


class SkillDoctorTests(unittest.TestCase):
    def setUp(self) -> None:
        spec = importlib.util.spec_from_file_location(
            "skill_doctor", support._SKILL / "scripts" / "doctor.py"
        )
        self.doctor = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.doctor)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Path(self.tmp.name)
        shutil.copy2(support._REPO_ROOT / ".mcp.json", self.project / ".mcp.json")
        shutil.copytree(
            support._REPO_ROOT / ".claude" / "agents",
            self.project / ".claude" / "agents",
        )
        launcher = self.project / ".claude/skills/literature-research/scripts/mcp_launcher.js"
        launcher.parent.mkdir(parents=True)
        shutil.copy2(support._SKILL / "scripts/mcp_launcher.js", launcher)

    def check(self) -> dict:
        return self.doctor._host_integration_checks(self.project, support._SKILL)

    def test_complete_installation_and_missing_validator(self) -> None:
        self.assertTrue(self.check()["ok"])
        (self.project / ".claude/agents/wiki-validator.md").unlink()
        result = self.check()
        self.assertFalse(result["ok"])
        self.assertFalse(result["agents_present"]["wiki-validator"])

    def test_builder_cannot_gain_validator_tool(self) -> None:
        path = self.project / ".claude/agents/wiki-builder.md"
        body = path.read_text(encoding="utf-8").replace(
            "tools:\n",
            "tools:\n  - mcp__literature_research__submit_wiki_semantic_validation\n",
        )
        path.write_text(body, encoding="utf-8")
        result = self.check()
        self.assertFalse(result["ok"])
        self.assertTrue(
            any("wiki-builder" in issue for issue in result["over_privilege"])
        )
