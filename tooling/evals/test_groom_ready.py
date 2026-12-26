#!/usr/bin/env python3
"""Static acceptance checks for dv:groom's readiness rule (VIL-1858, VIL-1880)."""
from pathlib import Path
import unittest
ROOT = Path(__file__).resolve().parents[2]
def read(*parts): return " ".join(ROOT.joinpath(*parts).read_text(encoding="utf-8").split())
class GroomReadyRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = read("plugins/dv/skills/groom/SKILL.md")
        cls.edit = read("plugins/dv/skills/groom/references/edit.md")
        cls.readme = read("README.md")
        fragment = ROOT / "docs/release-notes/unreleased/VIL-1858.md"
        cls.note = " ".join(fragment.read_text(encoding="utf-8").split()) if fragment.is_file() else ""
    def has(self, text, *phrases):
        for phrase in phrases:
            self.assertIn(phrase, text)
    def test_routing_labels_set_from_what_is_there(self):
        self.has(self.edit, "from no routing label, add the chosen one; from one correct label, keep it and add nothing; from one wrong label, remove it with `removeLabels` and add the chosen one with `addLabels`; from both, remove only the wrong one and keep the correct one.", "Never remove a correct label, never add one already present, and create no label.")
        self.has(self.skill, "remove only the wrong one, keep a correct one, add the chosen one only when missing")
    def test_multi_pr_groomed_without_routing_loses_groomed(self):
        self.has(self.edit, "A multi-PR ticket is not ready even when I chose not to split it, and it loses `groomed` in any state", "never waiting on the routing label or another write", "the approved reason for removing it still holds (for a multi-PR ticket, it still needs more than one PR)", "after its own fresh `get_issue` confirms the label is present and the ticket still needs more than one PR", "skip and report if that read is incomplete, changed or the reason no longer holds")
        self.assertNotIn("require exactly one correct routing label before any state or `groomed` write", self.edit)
        self.has(self.skill, "A ticket left whole that still needs more than one PR", "gets no new `groomed` label and, if it is in Backlog, stays there even when I choose not to split it", "proposes removing any existing `groomed` label")
        self.assertNotIn("each partial PR links the ticket with `Refs`", self.skill)
        self.assertNotIn("a ticket left whole closes on its first PR's merge", self.skill)
    def test_ready_not_ready_and_report(self):
        self.has(self.edit, "it is in Backlog or Todo", "has no `someday` label", "has no open blocker", "no unmet pull condition", "is not a split parent that stays the parent with its work in its children", "has every required field (files or area, expected changed-line and file count, acceptance test, and points Linear stored)", "**Ready** means the final verified ticket is in Todo, has `groomed` on, exactly one correct routing label, every required field and no gap or wait.", "A declined, failed or unconfirmed Todo move or `groomed` write is **Not ready**", "A Backlog ticket stays in Backlog; a ticket already outside Backlog (a started, finished or canceled ticket, including In Progress, or one already in Todo) keeps its state; a `someday` ticket keeps its state and gets no `groomed`.", "including whether each moved to Todo and if not, why")
        self.assertNotIn("setting aside", self.edit)
        self.has(self.skill, "Ready is the final verified state: the ticket is in Todo with `groomed` on, exactly one correct routing label, and every required field (files or area, expected changed-line and file count, acceptance test, points Linear stored)", "A failed, declined or unconfirmed Todo move or `groomed` write is not ready.", "makes the automatic Todo move only from Backlog when nothing blocks or holds an eligible ticket, and adds `groomed` only to an eligible ticket verified in Todo")
        self.assertNotIn("setting aside", self.skill)
    def test_fields_write_order_override_and_public_docs(self):
        self.has(self.skill, "Work out every missing field and put it in the edit list, not just in the findings", "put the expected changed-line and file count in Size beside the story points", "working out an acceptance test never overrides step 3's rule that a target or an unclear outcome is asked")
        self.assertNotIn("not asked as interview questions.", self.skill)
        order = ("Send all approved description patches", "Apply the approved routing labels", "A ticket is **eligible**", "move it to the team's ready-to-start state", "only add `groomed` with `addLabels`", "After the label writes")
        positions = [self.edit.index(phrase) for phrase in order]
        self.assertEqual(positions, sorted(positions))
        self.has(self.readme, "applies only the edits you approve (patches by default, a whole-description replacement on request), plus the automatic Todo move below", "not ready, gets no new `groomed` label", "is proposed for removal, removed with approval after its own fresh read independently of the routing label or any other write, and reported if it does not land")
        if self.note:
            self.has(self.note, "A ticket that still needs more than one PR is not ready and gets no new `groomed` label", "an existing `groomed` label is proposed for removal, removed with approval after its own fresh read and reported if it does not land.")
if __name__ == "__main__":
    unittest.main()
