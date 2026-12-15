"""Exercise the coordinator checkpoint through its CLI using disposable state."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = (Path(__file__).resolve().parents[2] /
          "plugins/dv/skills/director-mode/scripts/coordinator_handoff.py")


def chat(name, runtime="runtime"):
    return {"host": "host", "runtime": runtime, "route": "skills/main",
            "session": f"orca_session_id:{name}"}


class CoordinatorHandoffTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "director.json"
        self.old, self.launcher, self.new = map(chat, ("old", "launcher", "new"))
        self.active = self.call("initialize", role="skills-director", owner=self.old)
        self.snapshot = {
            "in_flight": ["ticket-1"], "queue": ["item-2"], "decisions": ["item-3"],
            # Another Director's custody record holds this PR; the incumbent owes no merge.
            "pull_requests": [{"key": "org/repo#1@head", "merger": "orca_session_id:other"}],
            "messages": ["msg-1"],
        }

    def call(self, action, fails=False, **kwargs):
        result = subprocess.run([sys.executable, "-I", str(SCRIPT), str(self.path)],
                                input=json.dumps(dict(action=action, **kwargs)), text=True,
                                capture_output=True, check=False, timeout=5)
        if fails:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("held", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def freeze(self):
        return self.call("freeze", expected=self.active["digest"], owner=self.old,
                         snapshot=self.snapshot, trigger="release:dv--v0.1.0")

    def test_home_roles_cannot_open_a_director_ledger(self):
        self.path = self.path.with_name("home.json")
        for role in ("skills-head", "code-review-head"):
            self.call("initialize", role=role, owner=self.old, fails=True)
        self.assertFalse(self.path.exists())

    def test_handoff_holds_duplicate_and_delayed_events(self):
        frozen = self.freeze()
        pending = self.call("reserve", expected=frozen["digest"], launcher=self.launcher)
        prelaunch = self.call("read")
        self.assertEqual(prelaunch, pending)
        self.assertEqual(prelaunch["state"]["launcher"], self.launcher)
        self.assertEqual(prelaunch["state"]["owner"], self.old)
        self.assertEqual(prelaunch["state"]["phase"], "pending")
        self.assertNotEqual(prelaunch["digest"], frozen["digest"])
        self.assertEqual(prelaunch["snapshot_digest"], frozen["snapshot_digest"])
        kickoff = {
            "reservation_digest": prelaunch["digest"],
            "snapshot_digest": prelaunch["snapshot_digest"],
            "candidate": self.new,
        }
        self.call("read_successor", **kickoff, fails=True)
        self.call("reserve", expected=frozen["digest"], launcher=self.launcher, fails=True)
        self.call("reserve", expected=pending["digest"], launcher=self.launcher, fails=True)
        self.call("rollback", expected=pending["digest"], owner=self.old, fails=True)
        self.call("record", expected=pending["digest"], launcher=self.launcher,
                  candidate=chat("new", runtime="other"), receipt="launch-1", fails=True)
        self.call("record", expected=pending["digest"], launcher=chat("other"),
                  candidate=self.new, receipt="launch-1", fails=True)
        candidate = self.call("record", expected=pending["digest"], launcher=self.launcher,
                              candidate=self.new, receipt="launch-1")
        self.call("record", expected=pending["digest"], launcher=self.launcher,
                  candidate=self.new, receipt="launch-1", fails=True)
        self.assertEqual(candidate, self.call("read_successor", **kickoff))
        self.assertEqual(candidate["state"]["phase"], "candidate")
        self.assertNotEqual(candidate["digest"], kickoff["reservation_digest"])
        self.assertEqual(candidate["state"]["reservation_digest"], kickoff["reservation_digest"])
        self.call("read_successor", **dict(kickoff, reservation_digest=candidate["digest"]),
                  fails=True)
        self.call("read_successor", **dict(kickoff, snapshot_digest="wrong"), fails=True)
        self.call("read_successor", **dict(kickoff, candidate=self.old), fails=True)
        self.call("read_successor", snapshot_digest=kickoff["snapshot_digest"],
                  candidate=self.new, fails=True)
        accept = {
            "expected": candidate["digest"], "launcher": self.launcher,
            "candidate": self.new, "snapshot_digest": candidate["snapshot_digest"],
            "old_owner_fenced": True, "exclusive_owner_verified": True,
            "loaded_version_current": True, "sources_reconciled": True,
        }
        for check in ("exclusive_owner_verified", "loaded_version_current", "sources_reconciled"):
            self.call("accept", **dict(accept, **{check: False}), fails=True)
        self.call("accept", **dict(accept, snapshot_digest="outdated"), fails=True)
        new_active = self.call("accept", **accept)
        self.call("accept", **accept, fails=True)
        self.assertEqual(new_active, self.call("read_successor", **kickoff))
        self.assertNotEqual(new_active["digest"], candidate["digest"])
        self.call("read_successor", **dict(kickoff, reservation_digest=new_active["digest"]),
                  fails=True)
        self.call("freeze", expected=new_active["digest"], owner=self.old,
                  snapshot=self.snapshot, trigger="delayed", fails=True)
        self.assertEqual(new_active, self.call("read"))
        self.assertEqual(new_active["state"]["phase"], "active")
        self.assertEqual(new_active["state"]["owner"], self.new)
        self.assertEqual(new_active["state"]["snapshot"], self.snapshot)

    def test_rollback_before_reservation_preserves_state_and_fences_stale_digest(self):
        frozen = self.freeze()
        self.call("reserve", expected=frozen["digest"], launcher=self.old, fails=True)
        self.call("rollback", expected=frozen["digest"], owner=self.new, fails=True)
        restored = self.call("rollback", expected=frozen["digest"], owner=self.old)
        self.call("reserve", expected=frozen["digest"], launcher=self.launcher, fails=True)
        self.assertEqual(restored, self.call("read"))
        self.assertEqual(restored["state"]["phase"], "active")
        self.active = restored
        fresh_freeze = self.freeze()
        self.assertNotEqual(frozen["digest"], fresh_freeze["digest"])
        self.call("reserve", expected=frozen["digest"], launcher=self.launcher, fails=True)


    def freeze_with(self, pull_requests, fails=False):
        snapshot = dict(self.snapshot, pull_requests=pull_requests)
        return self.call("freeze", expected=self.active["digest"], owner=self.old,
                         snapshot=snapshot, trigger="release:dv--v0.1.0", fails=fails)

    def test_vil_1684_owed_merge_holds_before_fencing(self):
        # The incumbent is the only authorized Merger of a pending PR: no freeze, so no fence,
        # reservation or successor; owner, record and messages stay exactly as they were.
        before = self.call("read")
        for merger in (self.old["session"], self.old["session"].upper(), "old"):
            self.freeze_with([{"key": "org/repo#7@" + "a" * 40, "merger": merger,
                               "custody": "comment 1"}], fails=True)
        self.call("reserve", expected=before["digest"], launcher=self.launcher, fails=True)
        self.assertEqual(self.call("read"), before)
        self.assertEqual(before["state"]["phase"], "active")
        self.assertEqual(before["state"]["owner"], self.old)

    def test_vil_1684_settled_obligation_rotates_to_one_successor(self):
        # Merged through the existing route: the PR is no longer pending and drops out, or its
        # record's authorized disposition named another Merger, recorded unchanged.
        for pull_requests in ([], [{"key": "org/repo#7@" + "a" * 40,
                                    "merger": "orca_session_id:other", "custody": "comment 2"}],
                              [{"key": "org/repo#8@" + "b" * 40, "merger": "none"}]):
            self.path.unlink()
            self.path.with_suffix(".json.lock").unlink(missing_ok=True)
            self.active = self.call("initialize", role="skills-director", owner=self.old)
            frozen = self.freeze_with(pull_requests)
            pending = self.call("reserve", expected=frozen["digest"], launcher=self.launcher)
            candidate = self.call("record", expected=pending["digest"], launcher=self.launcher,
                                  candidate=self.new, receipt="launch-1")
            self.call("record", expected=pending["digest"], launcher=self.launcher,
                      candidate=chat("second"), receipt="launch-2", fails=True)
            active = self.call("accept", expected=candidate["digest"], launcher=self.launcher,
                               candidate=self.new, snapshot_digest=candidate["snapshot_digest"],
                               old_owner_fenced=True, exclusive_owner_verified=True,
                               loaded_version_current=True, sources_reconciled=True)
            self.assertEqual(active["state"]["owner"], self.new)
            # The successor inherits the records unchanged: no entry names it as Merger.
            self.assertEqual(active["state"]["snapshot"]["pull_requests"], pull_requests)
            self.assertNotIn(self.new["session"],
                             [e["merger"] for e in active["state"]["snapshot"]["pull_requests"]])

    def test_vil_1684_unreadable_or_conflicting_ownership_holds(self):
        before = self.call("read")
        key = "org/repo#7@" + "a" * 40
        for pull_requests in (
            [{"key": key}],                                   # no Merger
            [{"key": key, "merger": ""}],                     # empty
            [{"key": key, "merger": "unknown"}],              # unreadable record
            [{"key": key, "merger": None}],                   # not text
            [{"merger": "orca_session_id:other"}],            # no PR key
            ["org/repo#7 merged by old"],                     # not a record
            [{"key": key, "merger": "orca_session_id:other"},  # one PR, two Mergers
             {"key": "org/repo#7@" + "c" * 40, "merger": "orca_session_id:third"}],
        ):
            self.freeze_with(pull_requests, fails=True)
            self.assertEqual(self.call("read"), before)

if __name__ == "__main__":
    unittest.main()
