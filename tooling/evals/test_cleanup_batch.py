"""Static checks of skill instructions for the cases in cleanup-batch.md."""
from pathlib import Path
import unittest


SKILLS = Path(__file__).resolve().parents[2] / "plugins/dv/skills"


def read(path):
    return " ".join((SKILLS / path).read_text().split())


class CleanupBatch(unittest.TestCase):
    def test_covered_losses_and_suggestions_need_a_current_reply(self):
        note = read("closeout/references/parent-note.md")
        self.assertIn("Worktree and Standing yes for lines", note)
        self.assertIn("independent future suggestions in NOTICED, NOT FILED", note)
        rule = read("manager-mode/references/supervised-session.md")
        repair = rule.split("If a note puts covered losses", 1)[1].split(
            "If the work ends any other way", 1)[0]
        self.assertLess(repair.index("Run `dv:closeout` again"),
                        repair.index("wait for a fresh reply to that copy"))
        for hold in ("pending decision", "unreadable decision record", "uncovered loss"):
            self.assertIn(hold, repair)

    def test_director_cannot_fall_back_on_a_stale_note(self):
        director = read("director-mode/SKILL.md")
        self.assertIn("separate suggestions under `WAITING ON` fail this check", director)
        self.assertIn("before any ordinary fallback", director)
        self.assertIn("full `Saved at:` path (including any collision suffix)", director)
        self.assertIn("same session’s idle notice after that reply", director)
        for result in ("refused: …", "not released (retained)"):
            action = director.split(f"**`RESULT: {result}`", 1)[1].split("- **", 1)[0]
            self.assertLess(action.index("supervised note check passes again"),
                            action.index("check 4"))

    def test_first_remote_read_unavailable(self):
        director = read("director-mode/SKILL.md")
        self.assertIn("record `OWED PR discovery` as specified below before any further remote read", director)
        self.assertIn("write and verify an `OWED PR discovery` line", director)
        self.assertIn("At every seam and at startup after copying forward owed lines, "
                      "resume each pending `OWED PR discovery`", director)
        self.assertIn("Keep discovery open through any incomplete read, unavailable attachment", director)

    def test_state_drift_on_normal_and_recovered_removal(self):
        rule = read("director-mode/SKILL.md").split("**Clear a PR prerequisite.**", 1)[1]
        normal, recovery = rule.split("5. After interruption", 1)
        self.assertLess(normal.index("W’s exact status name and status type"),
                        normal.index("removeBlockedBy"))
        self.assertIn("W’s status name and type equal to the snapshot", normal)
        self.assertIn("even with an absent edge, compare against the original snapshot, "
                      "including W’s status name and type", recovery)
        self.assertIn("final read-back matching W’s original status name and type", recovery)

    def test_headingless_fallback(self):
        rule = read("groom/references/edit.md").split("**Headingless text", 1)[1].split(
            "**Whole-description replacement", 1)[0]
        self.assertIn("applicable nonempty sections", rule)
        self.assertIn("always include Why and Done means", rule)
        self.assertIn("Omit Scope for one step and include Scope for multiple steps", rule)
        self.assertIn("Only an explicit yes", rule)


if __name__ == "__main__":
    unittest.main()
