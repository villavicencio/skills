#!/usr/bin/env python3
"""Focused fixture checks for Pickup's stale-In-Review lines (VIL-871).

Runs plugins/dv/skills/pickup/scripts/review_age.py on made-up get_issue JSON
with a fixed clock. Reads only, writes nothing, and uses no real Linear data.
"""

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "plugins/dv/skills/pickup/scripts/review_age.py"
SKILL = ROOT / "plugins/dv/skills/pickup/SKILL.md"
README = ROOT / "README.md"
FRAGMENT = ROOT / "docs/release-notes/unreleased/VIL-871.md"
NOW = "2026-12-15T22:00:00Z"


def issue(ident, status="In Review", history=True, attachments=None, url=None):
    item = {
        "id": ident,
        "url": url if url is not None else f"https://linear.app/villavicencio/issue/{ident}/slug",
        "status": status,
        "attachments": attachments if attachments is not None else [],
    }
    if history is True:
        item["stateHistory"] = [
            {
                "state": {"name": "In Review", "type": "started"},
                "startedAt": "2026-12-05T22:00:00Z",
                "endedAt": None,
            }
        ]
    elif history is not None:
        item["stateHistory"] = history
    return item


def entry(name, started, ended=None):
    return {"state": {"name": name, "type": "started"}, "startedAt": started, "endedAt": ended}


def run(payload, now=NOW):
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "--now", now],
        input=payload if isinstance(payload, str) else json.dumps(payload),
        text=True,
        capture_output=True,
        timeout=10,
    )


class ReviewAgeFixture(unittest.TestCase):
    def output(self, tickets, now=NOW):
        result = run(tickets, now)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_stale_ticket_line_has_links_and_days(self):
        ticket = issue(
            "VIL-460",
            attachments=[
                {"url": "https://github.com/villavicencio/mergewren/pull/241"},
                {"url": "https://example.invalid/not-a-pr"},
            ],
        )
        out = self.output([ticket])
        self.assertEqual(
            out,
            "Needs you:\n"
            "- [VIL-460](https://linear.app/villavicencio/issue/VIL-460/slug) — 10 days In Review; "
            "PR [mergewren#241](https://github.com/villavicencio/mergewren/pull/241)",
        )

    def test_multiple_linked_prs_are_all_links(self):
        ticket = issue(
            "VIL-1",
            attachments=[
                {"url": "https://github.com/o/r/pull/2"},
                {"url": "https://github.com/o/r/pull/3"},
            ],
        )
        out = self.output(ticket)
        self.assertIn(
            "PRs [r#2](https://github.com/o/r/pull/2), [r#3](https://github.com/o/r/pull/3)",
            out,
        )

    def test_no_linked_pr(self):
        out = self.output([issue("VIL-2", attachments=[{"url": "https://example.invalid"}])])
        self.assertIn("no linked PR", out)

    def test_open_entry_controls_reopened_ticket(self):
        ticket = issue(
            "VIL-259",
            history=[
                entry("In Review", "2026-09-28T22:24:17Z", "2026-11-23T03:25:44Z"),
                entry("Done", "2026-11-23T03:25:44Z", "2026-12-14T22:00:00Z"),
                entry("In Review", "2026-12-14T22:00:00Z"),
            ],
        )
        self.assertEqual(self.output([ticket]), "")

    def test_only_current_open_entry_counts(self):
        ticket = issue(
            "VIL-3",
            history=[
                entry("In Review", "2026-09-01T00:00:00Z", "2026-09-02T00:00:00Z"),
                entry("In Review", "2026-12-05T22:00:00Z"),
            ],
        )
        self.assertIn("10 days In Review", self.output([ticket]))

    def test_exactly_72_hours_is_not_flagged(self):
        ticket = issue("VIL-4", history=[entry("In Review", "2026-12-12T22:00:00Z")])
        self.assertEqual(self.output([ticket]), "")

    def test_more_than_72_hours_is_flagged_with_decimal_days(self):
        ticket = issue("VIL-5", history=[entry("In Review", "2026-12-12T21:00:00Z")])
        out = self.output([ticket])
        self.assertIn("3.1 days In Review", out)

    def test_offset_timestamp_is_parsed(self):
        ticket = issue("VIL-6", history=[entry("In Review", "2026-12-05T14:00:00-08:00")])
        self.assertIn("10 days In Review", self.output([ticket]))

    def test_not_in_review_gets_no_line_or_unverified_note(self):
        old = [entry("In Review", "2026-09-01T00:00:00Z", "2026-11-23T03:25:44Z"),
               entry("Done", "2026-11-23T03:25:44Z")]
        self.assertEqual(self.output([issue("VIL-7", status="Done", history=old)]), "")

    def test_missing_or_unclear_history_is_unverified_not_flagged(self):
        cases = {
            "no stateHistory": issue("VIL-8", history=None),
            "empty": issue("VIL-8", history=[]),
            "no open entry": issue("VIL-8", history=[entry("In Review", "2026-12-01T00:00:00Z", "2026-12-02T00:00:00Z")]),
            "two open entries": issue("VIL-8", history=[entry("In Review", "2026-12-01T00:00:00Z"), entry("In Progress", "2026-12-02T00:00:00Z")]),
            "open entry not In Review": issue("VIL-8", history=[entry("In Progress", "2026-12-01T00:00:00Z")]),
            "missing endedAt": issue("VIL-8", history=[{"state": {"name": "In Review"}, "startedAt": "2026-12-01T00:00:00Z"}]),
            "unreadable startedAt": issue("VIL-8", history=[entry("In Review", "not-a-date")]),
            "future startedAt": issue("VIL-8", history=[entry("In Review", "2026-12-16T00:00:00Z")]),
        }
        for name, ticket in cases.items():
            with self.subTest(name=name):
                out = self.output([ticket])
                self.assertNotIn("Needs you:", out)
                self.assertIn("Unverified In Review age", out)
                self.assertIn("In Review age unverified", out)

    def test_mixed_tickets_keep_needs_you_and_unverified_separate(self):
        out = self.output([
            issue("VIL-9"),
            issue("VIL-10", history=None),
            issue("VIL-11", status="In Progress", history=[entry("In Progress", "2026-12-01T00:00:00Z")]),
        ])
        needs, unverified = out.split("\n\nUnverified In Review age (not a stale flag):\n")
        self.assertIn("[VIL-9]", needs)
        self.assertNotIn("VIL-10", needs)
        self.assertIn("[VIL-10]", unverified)
        self.assertNotIn("VIL-11", out)

    def test_bad_inputs_fail_visibly(self):
        for payload in ("{not json", '"not an issue"', "42"):
            with self.subTest(payload=payload):
                result = run(payload)
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertEqual(result.stdout, "")
        self.assertEqual(self.output([]), "")

    def test_script_defaults_now_without_touching_linear(self):
        # No network or Linear client is imported: stdin JSON is the only input.
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("linear.app/graphql", source)
        self.assertNotIn("urllib", source)
        self.assertNotIn("requests", source)


class PickupInstructions(unittest.TestCase):
    def test_step_3_names_scope_threshold_and_unverified_history(self):
        text = " ".join(SKILL.read_text(encoding="utf-8").split())
        stale = text.split("**Stale In Review.**", 1)[1].split("**Any verified drift", 1)[0]
        for phrase in (
            "stateHistory",
            "vil-N",
            "at the start of the branch name or right after a `/`",
            "endedAt",
            "In Review",
            "startedAt",
            "more than 72 hours (3 days)",
            "calendar days",
            "Needs you (item 5)",
            "no linked PR",
            "unverified",
            "moves nothing",
            "get_issue",
            "scripts/review_age.py",
        ):
            self.assertIn(phrase, stale, phrase)
        self.assertIn("an earlier closed In Review entry does not count", stale)

    def test_readme_pickup_entry_names_the_line(self):
        line = next(line for line in README.read_text(encoding="utf-8").splitlines()
                    if line.startswith("- **`dv:pickup`**"))
        self.assertIn("In Review", line)
        self.assertIn("72 hours", line)
        self.assertIn("Needs you", line)

    def test_release_fragment_is_a_minor_bump(self):
        lines = FRAGMENT.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "bump: minor")
        self.assertIn("In Review", "\n".join(lines[1:]))


if __name__ == "__main__":
    unittest.main()
