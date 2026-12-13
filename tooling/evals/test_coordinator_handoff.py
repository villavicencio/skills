"""Exercise the coordinator checkpoint through its CLI using disposable state."""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
DIRECTOR = ROOT / "plugins/dv/skills/director-mode"
SCRIPT = DIRECTOR / "scripts/coordinator_handoff.py"
MARKER = "Planned Skills Director successor"


def chat(name, runtime="runtime"):
    return {"host": "host", "runtime": runtime, "route": "skills/main",
            "session": f"orca_session_id:{name}"}


class Fixture(unittest.TestCase):
    """Disposable checkpoint state and a CLI caller shared by the tests."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "director.json"
        self.old, self.launcher, self.new = map(chat, ("old", "launcher", "new"))
        self.active = self.call("initialize", role="skills-director", owner=self.old)
        self.snapshot = {
            "in_flight": ["ticket-1"], "queue": ["item-2"], "decisions": ["item-3"],
            "pull_requests": [{"key": "org/repo#1@head", "merger": self.old["session"]}],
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


class CoordinatorHandoffTest(Fixture):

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


def kickoff_template():
    """The protected kickoff template the release-reload procedure routes through."""
    text = (DIRECTOR / "references/coordinator-handoffs.md").read_text()
    match = re.search(r"```text\n((?: *)" + MARKER + r".*?)\n *```", text, re.S)
    assert match, "kickoff template missing from coordinator-handoffs.md"
    return "\n".join(line.strip() for line in match.group(1).splitlines()) + "\n"


def prepare_kickoff(path, digests):
    """Fill the template as Skills Home does before launch."""
    return (kickoff_template().replace("<absolute path on the owning host>", str(path))
            .replace("<verified pending record digest>", digests["digest"])
            .replace("<verified pending snapshot digest>", digests["snapshot_digest"]))


def inspect_kickoff(text, path, digests):
    """Skills Home's pre-launch inspection: all four values and the startup hold."""
    return (MARKER in text and f"Checkpoint path: {path}" in text
            and f"reservation_digest: {digests['digest']}" in text
            and f"snapshot_digest: {digests['snapshot_digest']}" in text
            and "Keep Director Mode off" in text)


def successor_inputs(text):
    """What a successor reads back out of its initial kickoff."""
    fields = {}
    for key in ("Checkpoint path", "reservation_digest", "snapshot_digest"):
        match = re.search(rf"^{key}: (.+)$", text, re.M)
        fields[key] = match.group(1).strip() if match else None
    return fields


class ReleaseReloadKickoffTest(Fixture):
    """A release-reload replacement passes the planned handoff gate only with its evidence."""

    def reserved(self):
        frozen = self.freeze()
        return self.call("reserve", expected=frozen["digest"], launcher=self.launcher)

    def test_procedure_routes_the_release_reload_brief_through_the_checkpoint(self):
        procedure = (DIRECTOR / "references/skills-director-restart.md").read_text()
        for step in ("coordinator-handoffs.md", MARKER, "reservation_digest", "snapshot_digest",
                     "`freeze`", "`reserve`", "`record`", "`read_successor`", "`accept`",
                     "--retry-launch", "structured"):
            self.assertIn(step, procedure)
        self.assertNotIn("Give the chat the reservation and outgoing log path in its brief",
                         procedure)
        self.assertIn(MARKER, kickoff_template())

    def test_matching_kickoff_reaches_the_active_result_after_acceptance(self):
        pending = self.reserved()
        kickoff = prepare_kickoff(self.path, pending)
        self.assertTrue(inspect_kickoff(kickoff, self.path, pending))
        inputs = successor_inputs(kickoff)
        self.assertEqual(inputs["Checkpoint path"], str(self.path))
        candidate = self.call("record", expected=pending["digest"], launcher=self.launcher,
                              candidate=self.new, receipt="structured launch receipt")
        request = {"reservation_digest": inputs["reservation_digest"],
                   "snapshot_digest": inputs["snapshot_digest"], "candidate": self.new}
        self.assertEqual(self.call("read_successor", **request)["state"]["phase"], "candidate")
        active = self.call("accept", expected=candidate["digest"], launcher=self.launcher,
                           candidate=self.new, snapshot_digest=candidate["snapshot_digest"],
                           old_owner_fenced=True, exclusive_owner_verified=True,
                           loaded_version_current=True, sources_reconciled=True)
        result = self.call("read_successor", **request)
        self.assertEqual(result, active)
        self.assertEqual(result["state"]["phase"], "active")
        self.assertEqual(result["state"]["owner"], self.new)
        self.assertEqual(result["state"]["snapshot"]["pull_requests"],
                         self.snapshot["pull_requests"])

    def test_missing_or_mismatched_evidence_keeps_the_successor_held_and_state_intact(self):
        pending = self.reserved()
        kickoff = prepare_kickoff(self.path, pending)
        other = {"digest": "0" * 64, "snapshot_digest": "1" * 64}
        for broken in (kickoff.replace(f"Checkpoint path: {self.path}\n", ""),
                       kickoff.replace(f"reservation_digest: {pending['digest']}\n", ""),
                       kickoff.replace(f"snapshot_digest: {pending['snapshot_digest']}\n", ""),
                       kickoff.replace(pending["digest"], other["digest"]),
                       kickoff.replace("Keep Director Mode off", "Enter Director Mode"),
                       "Verify loaded dv, then follow the planned handoff gate."):
            self.assertFalse(inspect_kickoff(broken, self.path, pending), broken)
        candidate = self.call("record", expected=pending["digest"], launcher=self.launcher,
                              candidate=self.new, receipt="structured launch receipt")
        good = successor_inputs(kickoff)
        request = {"reservation_digest": good["reservation_digest"],
                   "snapshot_digest": good["snapshot_digest"], "candidate": self.new}
        before = self.call("read")
        # Only the brief a planned reload used to carry: no digests, a log path instead.
        self.call("read_successor", candidate=self.new, fails=True)
        for bad in (dict(request, reservation_digest=other["digest"]),
                    dict(request, snapshot_digest=other["snapshot_digest"]),
                    dict(request, reservation_digest=candidate["digest"]),
                    dict(request, candidate=self.old),
                    dict(request, candidate=dict(self.new, route="skills/other"))):
            self.call("read_successor", **bad, fails=True)
        # Acceptance cannot be skipped: a candidate record is not an active owner.
        self.assertEqual(self.call("read_successor", **request)["state"]["phase"], "candidate")
        self.assertEqual(self.call("read_successor", **request)["state"]["owner"], self.old)
        self.call("accept", expected=candidate["digest"], launcher=self.launcher,
                  candidate=self.new, snapshot_digest=candidate["snapshot_digest"],
                  old_owner_fenced=True, exclusive_owner_verified=True,
                  loaded_version_current=False, sources_reconciled=True, fails=True)
        # Held attempts changed nothing: reservation, owner, merge owners and queue survive.
        after = self.call("read")
        self.assertEqual(before, after)
        self.assertEqual(after["state"]["reservation_digest"], pending["digest"])
        self.assertEqual(after["state"]["snapshot"], self.snapshot)
        self.assertEqual(after["state"]["owner"], self.old)


if __name__ == "__main__":
    unittest.main()
