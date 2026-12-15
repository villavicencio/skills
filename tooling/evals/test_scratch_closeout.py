#!/usr/bin/env python3
"""Checks that dv:director-mode's merged-PR scratch closeout stays narrow (VIL-1075).

The rule in the shipped SKILL.md is cut out, never copied, and checked against synthetic
fixtures in scratch-closeout.md. The checks require the rule to:

  - handle only the exact merged PR, at its reviewed head and merge commit
  - accept only two exact links: the PR body naming a ticket's id as its live-check scratch
    ticket, or a ticket title `[scratch VIL-N]` naming that PR's single unambiguous ticket
  - require open status, a scratch title marker, and a description that proves the ticket is
    disposable live-check scratch work, not real work
  - write only the Linear state to Canceled, retain all other fields and the record itself,
    and read it back; never delete, archive, blind-retry, or touch another ticket
  - leave ambiguous, unrelated, unreadable, or not-clearly-disposable tickets alone, and keep
    every other approval unchanged
  - report every canceled ticket in the merge highlight and every candidate left open with why

Controls rebuild broader or weaker rules and must fail, so the check is load-bearing.

Stdlib only, no network. Run from the repository root:
    python3 tooling/evals/test_scratch_closeout.py
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "plugins/dv/skills/director-mode/SKILL.md"
FIXTURE = ROOT / "tooling/evals/scratch-closeout.md"
MARKER = "- **Cancel a merged PR's disposable scratch tickets.**"
END = "- **Clear a PR prerequisite.**"


def rule(text: str) -> str:
    start = text.index(MARKER)
    end = text.index(END, start)
    return " ".join(text[start:end].split())


def problems(sec: str) -> list[str]:
    out: list[str] = []
    required = [
        "exact PR you merged",
        "`MERGED`, the reviewed head and a nonempty merge commit",
        "its own live-check scratch ticket",
        "`[scratch VIL-N]`, with `N` the PR's single unambiguous ticket",
        "Only two links count:",
        "A mention in a comment, label, project, another PR or a similar title is not a link",
        "a link is missing, ambiguous or conflicts with another fact",
        "its state open (not Done, Canceled, Duplicate or archived)",
        "its title to start `[scratch]` or `[scratch VIL-N]`",
        "its description to say it is a scratch ticket for a live check or test, not real work, to be canceled after the check",
        "never infer disposability from its title or project alone",
        "leave it open and name it in the highlight with the reason",
        'Call only `save_issue(id: T.id, state: "Canceled")`',
        "Never delete or archive the ticket",
        "never change its title, description, comments, labels, attachments or relations",
        "state's name and type to be Canceled and those other fields unchanged",
        "do not blind-retry",
        "Name each canceled ticket id as a markdown link in that merge's highlight",
        "every candidate left open and why",
        "An unrelated or eligible-looking `[scratch]` ticket stays open unless it passes every step above; no other ticket is touched",
        "changes no other approval, gate or guard",
        "left as it is under this rule and any approval that governs it",
    ]
    for item in required:
        if item not in sec:
            out.append("missing: " + item)
    if "blind-retry" in sec and "do not blind-retry" not in sec:
        out.append("allows blind retry")
    write = sec.find('save_issue(id: T.id, state: "Canceled")')
    for later in ("Re-read it afterwards", "Name each canceled ticket id"):
        if write != -1 and later in sec and sec.index(later) < write:
            out.append("runs before the state write: " + later)
    if "save_issue(" in sec and 'save_issue(id: T.id, state: "Canceled")' not in sec:
        out.append("broader save_issue call present")
    return out


class ScratchCloseout(unittest.TestCase):
    def test_shipped_rule_is_narrow_and_complete(self):
        self.assertEqual(problems(rule(SKILL.read_text())), [])

    def test_fixtures_cover_the_required_cases(self):
        fixtures = " ".join(FIXTURE.read_text().split())
        for case in (
            "## PR-body link — cancel",
            "## Title link — cancel",
            "## Unrelated scratch ticket — leave open",
            "## Ambiguous or incomplete proof — leave open",
            "## Existing approvals — preserved",
            "state: \"Canceled\"",
            "never cancel it",
            "without a blind retry",
            "touch no other ticket",
        ):
            self.assertIn(case, fixtures)

    def test_control_broad_cancel_is_caught(self):
        sec = rule(SKILL.read_text())
        broad = sec.replace(
            "Only two links count:",
            "Any scratch ticket seen nearby may be canceled:",
        )
        self.assertNotEqual(problems(broad), [])

    def test_control_delete_or_widen_is_caught(self):
        sec = rule(SKILL.read_text())
        self.assertNotEqual(problems(sec.replace("Never delete or archive", "Delete")), [])
        self.assertNotEqual(
            problems(sec.replace('Call only `save_issue(id: T.id, state: "Canceled")`',
                                 'Call `save_issue(id: T.id, state: "Canceled", title: T.title)`')),
            [],
        )

    def test_control_ambiguous_or_approval_loss_is_caught(self):
        sec = rule(SKILL.read_text())
        self.assertNotEqual(problems(sec.replace("ambiguous or conflicts", "present")), [])
        self.assertNotEqual(problems(sec.replace("changes no other approval, gate or guard", "")), [])


if __name__ == "__main__":
    unittest.main()
