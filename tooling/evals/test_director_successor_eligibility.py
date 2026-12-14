#!/usr/bin/env python3
"""Checks that dv:director-mode's 2c successor launch applies step 1's full ticket eligibility
check on the initial path and on the lost-reply retry (VIL-1642).

The check cuts section 2c from the shipped SKILL.md, never a copy, and asserts, for each path,
that the full Ticket state check (Blocked, unfinished blocked-by, someday, project, read with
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


# (text in 2c, what it stands for): relation reads, the someday label, project membership.
CLAUSES = (
    ("`get_issue` with `includeRelations`", "relation read (get_issue with includeRelations)"),
    ("`someday` label", "someday label exclusion"),
    ("outside this repo's project", "project membership check"),
)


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
    for need in ("Blocked ticket", "blocked-by ticket that is not Done"):
        if need not in before:
            out.append("initial path does not name: " + need)
    # Each clause of the full check, on the initial path (VIL-1610, PR 239's 13dc195#3). The
    # pre-launch recheck says "as above", so it must keep that reference to the initial path.
    for clause, what in CLAUSES:
        if clause not in before:
            out.append("initial path lacks the " + what)
    if "rerun step 1's full Ticket state check as above" not in before:
        out.append("pre-launch recheck lacks the full Ticket state check as above")
    if "Ownership lookup" not in before:
        out.append("ownership lookup missing")
    retry = flat[flat.index("After a lost reply"):]
    if "full Ticket state check with relations" not in retry:
        out.append("retry lacks the full Ticket state check")
    if "--retry-launch <operationId>" not in retry or "never retry as a fresh launch" not in retry:
        out.append("original-operation protection missing from retry")
    if "full Ticket state check" in retry and retry.index("full Ticket state check") > retry.index("--retry-launch"):
        out.append("retry runs the launch before the state check")
    return out


class SuccessorEligibility(unittest.TestCase):
    def test_shipped_section_is_whole(self):
        self.assertEqual(problems(section_2c(SKILL.read_text())), [])

    def test_control_old_narrow_check_is_caught(self):
        sec = section_2c(SKILL.read_text())
        old = sec.replace("step 1's full\n**Ticket state** check", "step 1's full")
        old += " go on only when it is not Done, Canceled or Duplicate"
        self.assertTrue(problems(old))

    def test_control_each_dropped_clause_is_caught(self):
        sec = section_2c(SKILL.read_text())
        flat_sec = re.sub(r"\s+", " ", sec)
        for clause, what in CLAUSES:
            with self.subTest(clause=what):
                self.assertEqual(flat_sec.count(clause), 1)
                self.assertTrue(problems(flat_sec.replace(clause, "")))

    def test_control_dropped_pre_launch_recheck_is_caught(self):
        sec = re.sub(r"\s+", " ", section_2c(SKILL.read_text()))
        broken = sec.replace("rerun step 1's full Ticket state check as above", "rerun the checks")
        self.assertTrue(problems(broken))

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
