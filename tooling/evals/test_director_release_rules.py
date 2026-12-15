"""Keep release timing in the live Skills instructions, separate from merge authority."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class ReleaseRulesTest(unittest.TestCase):
    def test_live_rule_precedes_prepare_and_does_not_replace_approval(self):
        project = (ROOT / "AGENTS.md").read_text()
        skill = (ROOT / "plugins/dv/skills/director-mode/SKILL.md").read_text()
        release = skill.split("- **Release dv**", 1)[1].split("\n- ", 1)[0]
        timing, approval = release.split("A release reaches outside", 1)
        anchor = "**When to prepare dv**"
        self.assertEqual(project.count(anchor), 1)
        self.assertIn(anchor, timing)
        self.assertNotIn("non-draft PR", release)
        steps = [
            "repos/villavicencio/skills/commits/main -q .sha",
            "repos/villavicencio/skills/contents/AGENTS.md?ref=<main>",
            "stop and report the hold",
            "tooling/release_plugins.py prepare`",
        ]
        positions = [timing.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("My yes to that exact line", approval)
        self.assertIn("The minimum gates, whatever the line says", approval)
