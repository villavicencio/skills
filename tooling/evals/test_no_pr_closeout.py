"""Check the shipped prompt and its linked instructions without launching a worker."""
from pathlib import Path
import unittest


SKILLS = Path(__file__).resolve().parents[2] / "plugins/dv/skills"
DIRECTOR = SKILLS / "director-mode"
MANAGER = SKILLS / "manager-mode"


class NoPrCloseout(unittest.TestCase):
    def test_both_briefs_reach_the_same_rule(self):
        prompt = (DIRECTOR / "SKILL.md").read_text().split(
            "You are the worktree session for VIL-N:", 1)[1].split("```", 1)[0]
        lead = (DIRECTOR / "references/skills-lead-review.md").read_text().split(
            "```text", 1)[1].split("```", 1)[0]
        self.assertIn("After the Director reports the PR merged, run dv:closeout", prompt)
        for brief in (prompt, lead):
            self.assertIn("needs no PR", brief)
            self.assertIn('dv:manager-mode\'s "Finishing without a PR"', brief)

    def test_done_precedes_closeout_and_does_not_release_the_worker(self):
        rule = (MANAGER / "SKILL.md").read_text().split(
            "## Finishing without a PR", 1)[1].split("\n## ", 1)[0]
        self.assertLess(rule.index("Read back Done"), rule.index("run `dv:closeout`"))
        self.assertIn("unreadable check never qualifies", rule)
        supervised = (MANAGER / "references/supervised-session.md").read_text()
        gate = supervised.split("only when all of these hold", 1)[1].split("Never earlier", 1)[0]
        for condition in ("Director reported the PR merged", 'or you reverified Done',
                          "note sent and replied", "REPLY NEEDED: no", "agent you hired"):
            self.assertIn(condition, gate)


if __name__ == "__main__":
    unittest.main()
