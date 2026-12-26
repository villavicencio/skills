#!/usr/bin/env python3
"""Static acceptance checks for dv:groom's readiness rule (VIL-1858, VIL-1880)."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


def read(*parts):
    return " ".join(ROOT.joinpath(*parts).read_text(encoding="utf-8").split())


class GroomReadyRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = read("plugins/dv/skills/groom/SKILL.md")
        cls.edit = read("plugins/dv/skills/groom/references/edit.md")
        cls.readme = read("README.md")
        cls.note = read("docs/release-notes/unreleased/VIL-1858.md")

    def assertPhrases(self, phrases, text):
        for phrase in phrases:
            self.assertIn(phrase, text)

    def test_routing_labels_set_from_what_is_there(self):
        remove = "remove only the wrong label with `removeLabels`"
        keep = "keep a correct one"
        add = "add the chosen label with `addLabels` only when missing"
        for start, phrases in {"none": (add,), "one correct": (keep, add), "one wrong": (remove, add), "both": (remove, keep)}.items():
            with self.subTest(start=start):
                self.assertPhrases(phrases, self.edit)
        self.assertNotIn("Stop on an unexpected or unverifiable intermediate result", self.edit)
        self.assertIn("remove only the wrong one, keep a correct one, add the chosen one only when missing", self.skill)

    def test_multi_pr_groomed_without_routing_loses_groomed(self):
        self.assertPhrases(("A multi-PR ticket is not ready even when I chose not to split it, and it loses `groomed` in any state", "never waiting on the routing label or another write", "list its removal as a separate `removeLabels` item"), self.edit)
        self.assertNotIn("require exactly one correct routing label before any state or `groomed` write", self.edit)
        self.assertPhrases(("A ticket left whole that still needs more than one PR", "it gets no new `groomed` label and, if it is in Backlog, stays there even when I choose not to split it", "proposes removing any existing `groomed` label"), self.skill)
        self.assertNotIn("each partial PR links the ticket with `Refs`", self.skill)
        self.assertNotIn("a ticket left whole closes on its first PR's merge", self.skill)

    def test_ready_not_ready_and_report(self):
        self.assertPhrases((
            "**Ready** means exactly one correct routing label, `groomed` on, in Todo",
            "move it to the team's ready-to-start state (Todo as `list_issue_statuses` names it) without asking in both modes",
            "Only a ticket whose final state is Todo (already there, or read back as Todo after the move) is eligible for `groomed`",
            "**Not ready** means `groomed` off, in Backlog, with the reason",
            "An open blocker or an unmet pull condition keeps the ticket in Backlog and the report names it",
            "A ticket already outside Backlog (a started, finished or canceled ticket, including In Progress, `someday`, or one already in Todo) keeps its state",
            "including whether each moved to Todo and if not, why",
        ), self.edit)
        self.assertPhrases((
            "automatic move of a ready, unblocked Backlog ticket to Todo, which is never a question",
            "the move itself is only from Backlog when nothing blocks or holds the ticket",
            "A started, finished or canceled ticket is not ready to start",
            "whether the ticket moved to Todo, and if not, why",
        ), self.skill)

    def test_fields_write_order_override_and_public_docs(self):
        self.assertPhrases(("Work out every missing field and put it in the edit list, not just in the findings", "put the expected changed-line and file count in Size beside the story points", "working out an acceptance test never overrides step 3's rule that a target or an unclear outcome is asked", "Choose exactly one routing label: `dispatch-qwen` for a small ticket, `dispatch-not-small` otherwise"), self.skill)
        self.assertIn("A missing field is an add item and a wrong one a replace item; never leave one only in the findings", self.edit)
        self.assertNotIn("not asked as interview questions.", self.skill)
        order = ("Send all approved description patches", "Apply the approved routing labels", "work out whether each ticket is ready", "move it to the team's ready-to-start state", "is eligible for `groomed`", "After the label writes")
        positions = [self.edit.index(phrase) for phrase in order]
        self.assertEqual(positions, sorted(positions))
        self.assertPhrases(("not ready, gets no new `groomed` label", "an existing `groomed` label is proposed for removal and reported if it does not land"), self.readme)
        self.assertPhrases(("not ready and gets no new `groomed` label", "an existing `groomed` label is removed with approval"), self.note)


if __name__ == "__main__":
    unittest.main()
