#!/usr/bin/env python3
"""Checks that dv:director-mode's 2c successor launch applies step 1's full ticket eligibility
check on the initial path and on the lost-reply retry (VIL-1642).

The check cuts section 2c from the shipped SKILL.md, never a copy, and asserts, for each path,
that the full Ticket state check (Blocked, blocker clearance, someday, project, read with
relations) runs before the guarded launch, that ownership and the original-operation protections
are still there, and that the launch block itself is reached only after them. Controls rebuild
the old narrow wording and a retry with no state check, and the asserts must fail on both.
"""
import re
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "plugins/dv/skills/director-mode/SKILL.md"


def section_2c(text):
    start = text.index("**2c. Successor launch.**")
    end = text.index("**3. The kickoff prompt.**")
    return text[start:end]


def problems(sec):
    """Return a list of what is missing from a 2c section."""
    out = []
    flat = re.sub(r"\s+", " ", sec)
    launch = flat.index("orca agent launch") if "orca agent launch" in flat else len(flat)
    before = flat[:launch]
    if "step 1's full **Ticket state** check" not in before:
        out.append("initial path lacks the full Ticket state check")
    if "go on only when it is not Done, Canceled or Duplicate" in flat:
        out.append("narrow Done/Canceled/Duplicate-only check still present")
    for need in ("Blocked ticket", 'failure of "Blocker clearance"'):
        if need not in before:
            out.append("initial path does not name: " + need)
    if "rerun step 1's full Ticket state check" not in before:
        out.append("pre-launch recheck lacks the full Ticket state check")
    if "Ownership lookup" not in before:
        out.append("ownership lookup missing")
    retry = flat[flat.index("After a lost reply"):]
    if "full Ticket state check with relations" not in retry:
        out.append("retry lacks the full Ticket state check")
    if 'failure of "Blocker clearance"' not in retry.split("--retry-launch")[0]:
        out.append("retry lacks blocker clearance")
    if "--retry-launch <operationId>" not in retry or "never retry as a fresh launch" not in retry:
        out.append("original-operation protection missing from retry")
    if "full Ticket state check" in retry and retry.index("full Ticket state check") > retry.index("--retry-launch"):
        out.append("retry runs the launch before the state check")
    return out


class SuccessorEligibility(unittest.TestCase):
    def test_shared_blocker_rule(self):
        text = re.sub(r"\s+", " ", SKILL.read_text())
        rule = text.split("### Blocker clearance")[1].split("###")[0]
        self.assertIn("Done, Canceled, or Duplicate with a verified Done original", rule)
        self.assertIn("read that ticket directly", rule)
        self.assertIn("incomplete or failed read keeps the dependency blocked", rule)
        self.assertIn("All blockers must clear", rule)
        seam = text.split("- At each seam, check open tickets", 1)[1].split(" - ", 1)[0]
        self.assertLess(seam.index("list_issues"), seam.index("get_issue"))
        self.assertIn("cursor and one-retry rules", seam)
        self.assertIn("report an incomplete scan", seam)
        for start in ("- At each seam, check open tickets", "**The candidates:**", "**Ticket state:**"):
            with self.subTest(start=start):
                self.assertIn('"Blocker clearance"', text.split(start, 1)[1].split(" - ", 1)[0])
        self.assertNotIn("ticket that is not Done", text)
        self.assertNotIn("blocked by is Done", text)

    def test_shipped_section_is_whole(self):
        self.assertEqual(problems(section_2c(SKILL.read_text())), [])

    def test_control_old_narrow_check_is_caught(self):
        sec = section_2c(SKILL.read_text())
        old = sec.replace("step 1's full\n**Ticket state** check", "step 1's full")
        old += " go on only when it is not Done, Canceled or Duplicate"
        self.assertTrue(problems(old))

    def test_control_retry_without_state_check_is_caught(self):
        sec = section_2c(SKILL.read_text())
        broken = sec.replace("full Ticket state check with relations", "ownership")
        self.assertTrue(problems(broken))

    def test_ready_ticket_still_reaches_guarded_launch(self):
        flat = re.sub(r"\s+", " ", section_2c(SKILL.read_text()))
        self.assertIn("With those checks passed, run this from the main checkout", flat)
        self.assertIn("Stop without launching if feasibility fails", flat)


if __name__ == "__main__":
    unittest.main()
