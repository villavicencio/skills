"""Check the direct task brief and its merge instructions without dispatch or merge."""
from pathlib import Path
import shlex
import unittest


RULE = (Path(__file__).resolve().parents[2] / "AGENTS.md").read_text().split(
    "## Direct Skills Lead launch\n", 1)[1].split("\n## ", 1)[0]
START, BRIEF, GATES = RULE.split("```")


class DirectSkillsLead(unittest.TestCase):
    def test_home_spec(self):
        self.assertIn("orca orchestration worker-start", START)
        self.assertIn("explicitly authorized", START)
        self.assertIn("Direct Skills Lead launch", BRIEF)
        self.assertIn("trusted main", BRIEF)
        self.assertIn("only your own", BRIEF)
        self.assertNotRegex(BRIEF, r"(?i)director|manager-mode|hand.?off")

    def test_gates_before_exact_squash(self):
        gates, command = " ".join(GATES.split()).split("`gh pr merge ")
        for gate in ("already on main", "original dispatch", "another writer", "release PR",
                     "both that tip and the exact reviewed SHA", "`AGENTS.md` and `CLAUDE.md`",
                     "incomplete reads", "conflicting rules", "never grant permission",
                     "zero critical and zero high", "no unresolved threads",
                     "--require validate --require dry-run", "release-notes-gate.yml=pr-check",
                     "both concluded `success`", "exact head", "unchanged base tip"):
            self.assertIn(gate, gates)
        self.assertEqual(shlex.split(command.split("`")[0]), [
            "<N>", "-R", "villavicencio/skills", "--squash", "--match-head-commit", "<reviewed-sha>"])


if __name__ == "__main__":
    unittest.main()
