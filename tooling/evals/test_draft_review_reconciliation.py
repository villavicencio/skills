#!/usr/bin/env python3
"""Checks that dv:director-mode's startup sweep reconciles only a verified draft review (VIL-1078).

The rule in the shipped SKILL.md is cut out, never copied, and checked against synthetic fixtures
in draft-review-reconciliation.md. The checks require the sweep to:

  - move only a positively verified In Review ticket whose sole open linked PR is a draft back to
    In Progress, with a one-line comment naming the PR
  - leave every other state and every explicit hold unchanged, including someday/Backlog, owned
    tickets, unknown owners, lookup failures and unrelated open or draft PRs
  - validate exact ticket and PR identity and treat missing, mismatched or failed evidence as
    incomplete, moving nothing and naming the ticket
  - keep the existing no-open-PR Done/Todo behavior and pre-change recheck intact
  - keep pagination, incomplete-scan and comment-failure safeguards unchanged

Controls rebuild the old sweep or widen its facts and must fail, so the check is load-bearing.

Stdlib only, no network. No live Linear reads or writes.
    python3 tooling/evals/test_draft_review_reconciliation.py
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "plugins/dv/skills/director-mode/SKILL.md"
FIXTURE = ROOT / "tooling/evals/draft-review-reconciliation.md"
START = "- **At the start of the session only, sweep for stale states.**"
END = "### Recommend which worktree sessions to start next"


def rule(text: str) -> str:
    start = text.index(START)
    end = text.index(END, start)
    return " ".join(text[start:end].split())


def problems(sec: str) -> list[str]:
    out: list[str] = []
    required = [
        "Flag only these two cases, leaving every other state unchanged:",
        "Skip a ticket labeled `someday` and a ticket in Backlog.",
        "The list is complete only when a reply says `hasNextPage: false`.",
        "A page that fails gets one retry with the same cursor; if it fails again, the scan is incomplete: move nothing and report an incomplete scan.",
        "read that exact ticket with `get_issue`",
        "Require the `get_issue` result's id to match the listed ticket and its status name to be the team's In Review name or In Progress name",
        "https://github.com/<owner>/<repo>/pull/<N>",
        "gh pr view <url> --json url,state,isDraft,body",
        "require the reply's `url` to equal that attachment URL with `state` and `isDraft` present",
        "fails, returns a different ticket or URL, omits `state` or `isDraft`, or an attachment contains a GitHub pull-request link not in that exact URL form, the ticket's evidence is incomplete: leave it and name it.",
        "a ticket that has at least one linked PR and no open PR, a draft counting as open;",
        "an In Review ticket whose only open linked PR is a draft: exactly one linked PR reads open and `isDraft: true`, and no other linked PR reads open.",
        "The ticket's status name must be positively read as In Review; never infer it from a status type, label or PR.",
        "A non-draft open PR leaves the ticket in In Review; more than one open linked PR is left unflagged and named.",
        "A ticket with no linked PR is named in the report and not moved",
        "run the Ownership lookup in `dv:manager-mode`'s \"Before the first brief: check the ticket\"",
        "Leave an owned ticket as it is and name its owner.",
        "for the no-open-PR flag, if they include an open or draft PR, leave the ticket and name that PR, even when it is not an attachment",
        "for the draft-only flag, if they include an open or draft PR other than that exact verified linked draft PR (same repository and number), leave the ticket and name that PR, even when it is not an attachment",
        "A lookup result does not flag or move a ticket.",
        "If a lookup fails or cannot run, or this session cannot see other sessions",
        "the owner is unknown: leave the ticket and say so.",
        "For a Skills stretch target, apply \"Keep ticket states true\" below before any ordinary Done or Todo move.",
        "A draft-only flagged ticket moves from In Review to In Progress, with no closing-word test.",
        "Every other flagged ticket has no open PR",
        "It goes to Done when a merged linked PR's description closes it",
        "Any other flagged ticket goes to Todo",
        "Just before either state change, read the exact ticket's state, labels and attached PRs again with `get_issue`, re-read its attached PRs with `gh pr view` under step 2's exact-identity and completeness requirements, and run the Ownership lookup again.",
        "a PR opened, closed, merged, went to draft or became ready for review, or the state moved",
        "a read fails or is incomplete",
        "for the draft-only flag, an open or draft PR other than that exact verified draft PR",
        "or cannot run, leave the ticket and name it.",
        "This guard covers the state change only.",
        "write one line as a comment on the ticket saying why, naming the PR",
        "Moved to In Progress: PR #12 is a draft and no other PR is open.",
        "If the comment write fails, leave the state as moved and name the ticket in the report as \"moved, comment not written\".",
        "Report one line per moved ticket: its id as a link, the old and new state, and the PR.",
        "unreadable or incomplete evidence, multiple open PRs, changed before the state change",
    ]
    for item in required:
        if item not in sec:
            out.append("missing: " + item)
    if sec.count("other than that exact verified") < 2:
        out.append("draft-only lookup/recheck must exclude every other open or draft PR")
    return out


class DraftReviewReconciliation(unittest.TestCase):
    def test_shipped_sweep_is_narrow_and_complete(self):
        self.assertEqual(problems(rule(SKILL.read_text())), [])

    def test_fixtures_cover_required_cases(self):
        fixtures = " ".join(FIXTURE.read_text().split())
        for case in (
            "## Sole open draft PR on an In Review ticket — move to In Progress",
            "## Open non-draft PR — leave In Review",
            "## More than one open linked PR — leave and name",
            "## No open PR — existing Done and Todo behavior preserved",
            "## Other states and no linked PR — preserved",
            "## Explicit holds — preserved",
            "## Exact identity and incomplete evidence — leave and name",
            "## Changed before the state change — leave and name",
            "## Comment failure — state stays moved",
            "Moved to In Progress: PR #101 is a draft and no other PR is open.",
            "moved, comment not written",
            "No test runs a live Linear query or mutation.",
        ):
            self.assertIn(case, fixtures)

    def test_control_old_sweep_without_draft_move_is_caught(self):
        sec = rule(SKILL.read_text())
        old = sec.replace(
            "an In Review ticket whose only open linked PR is a draft: exactly one linked PR reads open and `isDraft: true`, and no other linked PR reads open.",
            "no open PR, a draft counting as open.",
        )
        self.assertNotEqual(problems(old), [])

    def test_control_widened_facts_and_weakened_holds_are_caught(self):
        sec = rule(SKILL.read_text())
        self.assertNotEqual(
            problems(sec.replace("exactly one linked PR reads open and `isDraft: true`",
                                 "at least one linked PR reads open")),
            [],
        )
        self.assertNotEqual(
            problems(sec.replace("other than that exact verified linked draft PR", "open or draft PR")),
            [],
        )
        self.assertNotEqual(
            problems(sec.replace("fails, returns a different ticket or URL, omits `state` or "
                                 "`isDraft`, or an attachment contains a GitHub pull-request link "
                                 "not in that exact URL form, the ticket's evidence is incomplete: "
                                 "leave it and name it.",
                                 "fails, leave it.")),
            [],
        )

    def test_control_dropping_recheck_or_comment_guard_is_caught(self):
        sec = rule(SKILL.read_text())
        self.assertNotEqual(
            problems(sec.replace("Just before either state change, read the exact ticket's state, "
                                 "labels and attached PRs again with `get_issue`, re-read its attached "
                                 "PRs with `gh pr view` under step 2's exact-identity and completeness "
                                 "requirements, and run the Ownership lookup again.",
                                 "Move each flagged ticket.")),
            [],
        )
        self.assertNotEqual(
            problems(sec.replace("If the comment write fails, leave the state as moved and name "
                                 "the ticket in the report as \"moved, comment not written\".",
                                 "If the comment write fails, undo the state change.")),
            [],
        )


if __name__ == "__main__":
    unittest.main()
