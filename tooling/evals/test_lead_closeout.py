"""Check the shipped instructions for lead_closeout.md without invoking a merge."""
from pathlib import Path
import unittest


SKILLS = Path(__file__).resolve().parents[2] / "plugins/dv/skills"


def read(path):
    return " ".join((SKILLS / path).read_text().split())


class LeadCloseout(unittest.TestCase):
    def test_authority_before_director_default(self):
        manager = read("manager-mode/SKILL.md")
        self.assertLess(manager.index("references/lead-merge.md"),
                        manager.index("never merge it yourself"))
        rule = read("manager-mode/references/lead-merge.md")
        for gate in ("live GitHub default branch", "Head line alone leaves the Director path unchanged",
                     "authenticated Orca coordinator", "exclusive custody", "last push",
                     "another writer", "full SHA", "Never choose a merger by fallback"):
            self.assertIn(gate, rule)

    def test_policy_refusals_at_entry_and_final_check(self):
        authority, merge = read("manager-mode/references/lead-merge.md").split("### Merge")
        for proof in ("workflow-rules.md", "complete root tree at that SHA",
                      "both `AGENTS.md` and `CLAUDE.md`", "Only a missing entry proves absence",
                      "Read every present file in full by its blob ID"):
            self.assertIn(proof, authority)
        holds = authority.split("Hold on ", 1)[1].split(".", 1)[0]
        for reason in ("incomplete lookup", "unreadable content", "conflicting merge authority",
                       "conflicting Home identity"):
            self.assertIn(reason, holds)
        final = merge.split("Immediately before merging")[1].split("--match-head-commit")[0]
        self.assertIn("Repeat the full two-file lookup", final)
        self.assertIn("same branch and SHA", final)
        self.assertIn("tip still matches after both reads", final)

    def test_recheck_before_pinned_merge(self):
        rule = read("manager-mode/references/lead-merge.md").split("### Merge")[1]
        for gate in ("serialization", "required_checks.py", "--success-only", "every required check",
                     "mergewren_review", "zero critical and zero high", "no unresolved threads",
                     "recheck authority", "including base tip"):
            self.assertLess(rule.index(gate), rule.index("--match-head-commit"))

    def test_receipt_keeps_supervision(self):
        self.assertIn("references/lead-home.md", read("closeout/SKILL.md"))
        session = read("manager-mode/references/supervised-session.md")
        self.assertIn("lead-home.md", session)
        self.assertNotIn("its orchestration channel for the note", session)
        self.assertIn("waited for the Director's reply", session)
        home = read("closeout/references/lead-home.md")
        for gate in ("lead-merge.md", "authenticated Home session", "exact message ID",
                     "Saved at path", "replacement needs a new reply", "settles no decision",
                     "All other worker_done conditions remain", "sender process proof",
                     "notify_when_idle: true", "worker-show", "worker-keep-open",
                     "user_requested", "blocks worker_done on either transport",
                     "Supervised note check", "terminal checks and postchecks", "No removal authority changes"):
            self.assertIn(gate, home)


if __name__ == "__main__":
    unittest.main()
