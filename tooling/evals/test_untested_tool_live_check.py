#!/usr/bin/env python3
"""Pins dv:manager-mode's pre-handoff rule for untested external-tool behavior (VIL-1559).

The rule sits in the "The merge handoff" section of dv:manager-mode's SKILL.md, ahead of step 1
(the record): for each behavior of an external tool (Orca, GitHub, Linear) that the skill text the
PR changes relies on and that the PR or its release-notes fragment lists as not tested live, one
of two things holds before the record is posted: a live check of it has run under the start's
authority, or a live-check ticket is filed for it and named in the PR body. The handoff names
which of the two covers each behavior.

Checked (the name below is printed with ok or FAIL):
  the rule's phrases are all present, and the rule's text sits inside the "The merge handoff"
  scope ahead of step 1 ("The record"); the case fails against the pre-VIL-1559 text, which has
  no such rule.

Stdlib only, no network.

    python3 tooling/evals/test_untested_tool_live_check.py
"""
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL = REPO_ROOT / "plugins" / "dv" / "skills" / "manager-mode" / "SKILL.md"

LEAD = "**The merge handoff.**"
RECORD = "**The record.**"
PHRASES = (
    "**Untested tool behavior.**",
    "For each behavior of an external tool (Orca, GitHub, Linear)",
    "that the skill text this PR changes relies on",
    "lists as not tested live",
    "one of two things holds before the record is posted",
    "a live check of it has run under the start's authority",
    "or you file a live-check ticket for it and name it in the PR body",
    "The handoff names which of the two covers each behavior",
)


def main() -> int:
    text = SKILL.read_text()
    problems = []
    if LEAD not in text:
        problems.append("the section's lead sentence is gone")
        section = ""
    else:
        section = text.split(LEAD, 1)[1].split("\n## ", 1)[0]
    flat = " ".join(section.split())  # a line wrap hides no phrase
    missing = [phrase for phrase in PHRASES if phrase not in flat]
    if missing:
        problems.append("missing phrases: " + "; ".join(missing))
    else:
        rule_at = flat.index(PHRASES[0])
        record_at = flat.find(RECORD)
        if record_at == -1:
            problems.append("step 1 (the record) is gone from the section")
        elif rule_at > record_at:
            problems.append("the rule sits after step 1, not ahead of it")
    name = ("merge handoff (VIL-1559): the untested-tool-behavior rule sits ahead of step 1 of "
            "the handoff, with the live check or the filed ticket and the handoff naming which")
    ok = not problems
    print(("ok   " if ok else "FAIL ") + name)
    for problem in problems:
        print("     " + problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
