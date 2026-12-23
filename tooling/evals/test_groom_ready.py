#!/usr/bin/env python3
"""Static acceptance checks for dv:groom's shared ready-to-build rules (VIL-1858).

These checks read the shipped instructions, never a copy, and cover the six state and labeling
cases in the ticket without running dv:groom against a real Linear ticket.
"""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "plugins/dv/skills/groom/SKILL.md"
EDIT = ROOT / "plugins/dv/skills/groom/references/edit.md"


def flattened(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


class GroomReadyRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = flattened(SKILL)
        cls.edit = flattened(EDIT)

    def test_ready_unblocked_backlog_moves_to_todo_and_gets_groomed(self):
        self.assertIn("First move each ticket that is in Backlog, passes that test and waits on "
                      "nothing to the team's ready-to-start state", self.edit)
        self.assertIn("Do this without asking in both modes, for the groomed ticket and every "
                      "split child", self.edit)
        self.assertIn("read the state back with `get_issue` after it or an error", self.edit)
        self.assertIn("Then add `groomed` with `addLabels`", self.edit)
        self.assertIn("automatic move of a ready, unblocked Backlog ticket to Todo, which is "
                      "never a question", self.skill)
        self.assertIn("Apply the routing label first under step 7's item 4", self.skill)
        self.assertIn("File step 4 gives it: Todo when it can start now", self.skill)

    def test_missing_changed_line_count_is_worked_out_before_the_move(self):
        self.assertIn("Work out every missing field and put it in the edit list, not just in the "
                      "findings", self.skill)
        self.assertIn("put the expected changed-line and file count in Size beside the story "
                      "points", self.skill)
        self.assertIn("A missing field is an add item and a wrong one a replace item; never leave "
                      "one only in the findings", self.edit)
        self.assertLess(self.skill.index("Work out every missing field"),
                        self.skill.index("## 7. Edit"))

    def test_open_blocker_stays_in_backlog_and_is_named(self):
        self.assertIn("An open blocker or an unmet pull condition keeps the ticket in Backlog, "
                      "and the report names that blocker or condition", self.edit)
        self.assertIn("the move itself is only from Backlog when nothing blocks or holds the "
                      "ticket", self.skill)
        self.assertIn("Immediately before each state write, read that ticket again with "
                      "`get_issue`, relations included", self.edit)

    def test_multi_pr_no_split_is_not_ready_and_gets_no_groomed(self):
        self.assertIn("A ticket left whole that still needs more than one PR", self.skill)
        self.assertIn("it gets no `groomed` label and, if it is in Backlog, stays there even "
                      "when I choose not to split it", self.skill)
        self.assertIn("A Backlog ticket that still needs more than one PR stays in Backlog and "
                      "gets no `groomed` label, even when I chose not to split it", self.edit)
        self.assertNotIn("each partial PR links the ticket with `Refs`", self.skill)
        self.assertNotIn("a ticket left whole closes on its first PR's merge", self.skill)
        self.assertIn("Remove an existing `groomed` label from that ticket with `removeLabels`",
                      self.edit)

    def test_someday_state_is_unchanged(self):
        self.assertIn("The state also stays unchanged for a `someday` ticket", self.edit)

    def test_in_progress_state_is_unchanged(self):
        self.assertIn("any state other than Backlog, including In Progress", self.edit)
        self.assertIn("A started, finished or canceled ticket is not ready to start", self.skill)

    def test_ready_requires_one_pr_fields_and_one_routing_label(self):
        self.assertIn("Choose exactly one routing label: `dispatch-qwen` for a small ticket, `dispatch-not-small` otherwise", self.skill)
        self.assertIn("It also means the ticket fits one PR, names the files or area it touches, "
                      "and has an expected changed-line count, an acceptance test and exactly one "
                      "correct routing label", self.skill)
        self.assertIn("expected change under 150 lines across five files or fewer and an "
                      "acceptance test stated", self.skill)
        self.assertIn("leaves deploy gates, sign-in, secrets, data migrations and releases "
                      "untouched", self.skill)
        self.assertIn("`dispatch-not-small` names no model; the `dispatch-model` lookup decides",
                      self.skill)
        self.assertIn("Neither routing label is the `model` credit label set at Done", self.skill)
        self.assertIn("remove it with `removeLabels`, then add the right one with `addLabels`",
                      self.edit)

    def test_report_states_todo_result_and_reason(self):
        self.assertIn("whether the ticket moved to Todo, and if not, why", self.skill)
        self.assertIn("an open blocker or pull condition named, a `someday` label, a state other "
                      "than Backlog, or a failed or unconfirmed write", self.skill)
        self.assertIn("including whether each moved to Todo and if not, why", self.edit)


if __name__ == "__main__":
    unittest.main()
