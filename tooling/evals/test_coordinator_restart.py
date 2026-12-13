"""Exercise the unattended coordinator restart ledger through its CLI with disposable state."""

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest


SCRIPT = (Path(__file__).resolve().parents[2] /
          "plugins/dv/skills/director-mode/scripts/coordinator_restart.py")
OLD, NEW, OTHER = (f"orca_session_id:{n}" for n in ("old-home", "new-home", "other"))
DAY1 = "2026-12-13T09:00:00-08:00"
DAY1_EARLY = "2026-12-13T03:00:00-08:00"
DAY2 = "2026-12-14T06:00:00-08:00"


class CoordinatorRestartTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dir = Path(directory.name)
        self.ledger = self.dir / "restart.json"
        self.orca = self.dir / "orca"
        self.home(NEW)
        self.init("head-of-skills")

    def init(self, role, *extra, loaded="0.108.0", session=OLD, code=0):
        return self.run_cli("init", "--role", role, "--session", session, "--now", DAY1,
                            "--plugin-home", str(self.dir / "no-home"), "--loaded", loaded,
                            *extra, code=code)

    def home(self, session, extra=()):
        chats = [{"id": session.split(":", 1)[1], "home": True, "homeOf": "owner",
                  "closed": False}, *extra]
        self.orca.write_text("#!/bin/sh\ncat <<'EOF'\n" + json.dumps({"chats": chats}) + "\nEOF\n")
        self.orca.chmod(self.orca.stat().st_mode | stat.S_IEXEC)

    def run_cli(self, command, *args, code=0):
        env = dict(os.environ, COORDINATOR_RESTART_ORCA=str(self.orca))
        result = subprocess.run([sys.executable, "-I", str(SCRIPT), str(self.ledger), command,
                                 *args], text=True, capture_output=True, timeout=10, env=env)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return json.loads(result.stdout) if result.stdout.strip() else result.stderr

    def due(self, now, published="0.108.0", installed="0.108.0", code=0, *extra):
        return self.run_cli("due", "--now", now, "--published", published,
                            "--installed", installed, *extra, code=code)

    def begin(self, now, session=OLD, published="0.108.0", installed="0.108.0", code=0):
        return self.run_cli("begin", "--session", session, "--now", now, "--published",
                            published, "--installed", installed, code=code)

    def resume(self, attempt, now, session=NEW, loaded="0.108.0", code=0, verify=("--bot", "H")):
        return self.run_cli("resume", "--attempt", attempt, "--session", session,
                            "--loaded", loaded, "--now", now, *verify, code=code)

    def test_init_is_a_baseline_and_not_due_the_same_day(self):
        self.assertFalse(self.due(DAY1, code=3)["due"])
        self.init("head-of-skills", code=1)

    def test_daily_restart_waits_for_the_morning_and_runs_once(self):
        self.assertEqual(self.due("2026-12-14T03:00:00-08:00", code=3)["reason"], "not due")
        report = self.due(DAY2)
        self.assertEqual(report["trigger"], {"daily": "2026-12-14", "release": None})
        attempt = self.begin(DAY2)
        self.assertEqual(attempt["outgoing"], OLD)
        # A repeated wake before the successor's wake is due holds; a second begin is the same attempt.
        self.assertIn("wake is due", self.due("2026-12-14T06:05:00-08:00", code=3)["reason"])
        self.assertEqual(self.begin("2026-12-14T06:05:00-08:00"), attempt)
        self.begin("2026-12-14T06:05:00-08:00", session=OTHER, code=1)
        self.run_cli("wake", "--attempt", attempt["id"], "--by", OLD, "--wake-id", "w1",
                     "--now", DAY2)
        self.run_cli("wake", "--attempt", attempt["id"], "--by", OLD, "--wake-id", "w2",
                     "--now", DAY2, code=1)
        done = self.resume(attempt["id"], "2026-12-14T06:03:00-08:00")
        self.assertEqual(done["owner"], NEW)
        self.assertEqual(done["last"]["pt_date"], "2026-12-14")
        # The handover notice and the one-time wake both reach the successor: the second is a no-op.
        self.assertEqual(self.resume(attempt["id"], "2026-12-14T06:04:00-08:00"), done)
        self.assertIn("another chat", self.resume(attempt["id"], DAY2, session=OTHER, code=1))
        self.assertFalse(self.due("2026-12-14T20:00:00-08:00", code=3)["due"])
        # A delayed or replayed wake for the old trigger cannot restart the new owner.
        self.begin("2026-12-14T20:00:00-08:00", session=NEW, code=1)

    def test_successor_must_be_the_one_open_home_chat(self):
        attempt = self.begin(DAY2)
        self.home(OTHER)
        self.resume(attempt["id"], DAY2, code=1)
        self.home(NEW, extra=[{"id": "x", "home": True, "homeOf": "owner", "closed": False}])
        self.resume(attempt["id"], DAY2, code=1)
        self.home(NEW, extra=[{"id": "x", "home": True, "homeOf": "owner", "closed": True}])
        self.resume(attempt["id"], DAY2, session=OLD, code=1)
        self.resume(attempt["id"], DAY2, verify=(), code=1)
        self.resume("wrong", DAY2, code=1)
        self.assertEqual(self.resume(attempt["id"], DAY2)["owner"], NEW)

    def test_release_restart_waits_for_the_install_and_coalesces_with_daily(self):
        report = self.due(DAY1, "0.109.0", "0.108.0", code=3)
        self.assertIn("waiting for the install", report["reason"])
        self.assertEqual(self.due(DAY1, "0.109.0", "0.109.0")["trigger"],
                         {"daily": None, "release": "0.109.0"})
        both = self.due(DAY2, "0.109.0", "0.109.0")
        self.assertEqual(both["trigger"], {"daily": "2026-12-14", "release": "0.109.0"})
        attempt = self.begin(DAY2, published="0.109.0", installed="0.109.0")
        self.resume(attempt["id"], DAY2, loaded="0.108.0", code=1)
        done = self.resume(attempt["id"], DAY2, loaded="0.109.0")
        self.assertEqual(done["last"]["release"], "0.109.0")
        self.assertFalse(self.due("2026-12-14T09:00:00-08:00", "0.109.0", "0.109.0", code=3)["due"])

    def test_lost_reset_is_reconciled_by_the_outgoing_chat_without_a_second_owner(self):
        attempt = self.begin(DAY2)
        # The wake fired back in the old Home Chat: the reset never happened.
        self.assertTrue(self.due("2026-12-14T06:30:00-08:00")["due"])
        self.run_cli("abort", "--attempt", attempt["id"], "--by", NEW, "--reason", "x",
                     code=1)
        self.run_cli("abort", "--attempt", attempt["id"], "--by", OLD, "--reason", "", code=1)
        aborted = self.run_cli("abort", "--attempt", attempt["id"], "--by", OLD, "--reason",
                               "old Home Chat still open after the wake")
        self.assertEqual(aborted["owner"], OLD)
        self.resume(attempt["id"], DAY2, code=1)
        retry = self.begin("2026-12-14T06:40:00-08:00")
        self.assertNotEqual(retry["id"], attempt["id"])
        self.resume(attempt["id"], DAY2, code=1)

    def test_director_rotation_needs_the_active_checkpoint_and_holds_head_restart(self):
        checkpoint = self.dir / "checkpoint.json"
        director = self.dir / "director.json"
        self.ledger = director
        self.init("skills-director", code=1)  # the Director names its checkpoint
        self.init("skills-director", "--handoff-ledger", str(checkpoint))
        head = self.dir / "head.json"
        self.ledger = head
        self.init("head-of-code-review", "--hold-while-director", str(director), code=1)
        self.init("head-of-skills", "--hold-while-director", str(director), session=OTHER)
        # A missing checkpoint holds the Head instead of passing.
        self.assertIn("unreadable", self.due(DAY2, code=2))
        checkpoint.write_text(json.dumps({"phase": "active", "owner": {"session": OLD}}))
        self.assertTrue(self.due(DAY2)["due"])
        self.ledger = director
        attempt = self.run_cli("begin", "--session", OLD, "--by", OTHER, "--now", DAY2,
                               "--published", "0.108.0", "--installed", "0.108.0")
        self.assertEqual(attempt["by"], OTHER)
        # Asked but not yet frozen: the checkpoint is still active, the pending attempt holds.
        self.ledger = head
        self.assertIn("rotation", self.due(DAY2, code=3)["reason"])
        for phase in ("frozen", "candidate"):
            checkpoint.write_text(json.dumps({"phase": phase, "owner": {"session": OLD}}))
            self.assertIn("rotation", self.due(DAY2, code=3)["reason"])
        self.ledger = director
        by = ("--by", OTHER)
        self.resume(attempt["id"], DAY2, verify=by, code=1)
        self.resume(attempt["id"], DAY2, verify=by + ("--handoff-ledger", str(checkpoint)),
                    code=1)
        # Accepted but not yet recorded in the restart ledger: still held.
        checkpoint.write_text(json.dumps({"phase": "active", "owner": {"session": NEW}}))
        self.ledger = head
        self.assertIn("rotation", self.due(DAY2, code=3)["reason"])
        self.ledger = director
        self.assertEqual(self.resume(attempt["id"], DAY2, verify=by)["owner"], NEW)
        self.ledger = head
        self.assertTrue(self.due(DAY2)["due"])

    def test_settings_live_in_the_ledger(self):
        self.run_cli("due", "--now", DAY2, "--release-source", "none", code=2)
        self.run_cli("begin", "--session", OLD, "--now", DAY2, "--plugin-home", "x", code=1)
        self.ledger = self.dir / "review.json"
        self.run_cli("init", "--role", "head-of-code-review", "--session", OLD, "--now", DAY1,
                     "--release-source", "none")
        # A newer dv release means nothing to a role without dv releases, and no install is read.
        self.assertEqual(self.run_cli("due", "--now", DAY1, "--published", "9.0.0",
                                      code=3)["reason"], "not due")
        report = self.run_cli("due", "--now", DAY2, "--published", "9.0.0")
        self.assertEqual(report["trigger"], {"daily": "2026-12-14", "release": None})
        attempt = self.run_cli("begin", "--session", OLD, "--now", DAY2, "--published", "9.0.0")
        self.assertEqual(self.resume(attempt["id"], DAY2, loaded="0.1.0")
                         ["last"]["release"], "0.0.0")

    def test_baseline_is_the_loaded_release_and_release_only_restarts_keep_the_daily_date(self):
        self.ledger = self.dir / "behind.json"
        self.init("head-of-skills", loaded="0.107.0")
        # Published 0.108.0 was not loaded at init: it restarts once the install has it.
        self.assertIn("waiting for the install", self.due(DAY1, "0.108.0", "0.107.0", 3)["reason"])
        early = "2026-12-14T03:00:00-08:00"
        attempt = self.begin(early, published="0.108.0", installed="0.108.0")
        self.assertEqual(attempt["trigger"], {"daily": None, "release": "0.108.0"})
        done = self.resume(attempt["id"], early)
        self.assertEqual(done["last"]["pt_date"], "2026-12-13")
        self.assertEqual(self.due(DAY2)["trigger"], {"daily": "2026-12-14", "release": None})

    def test_adopt_a_manual_replacement_and_refuse_while_pending(self):
        adopted = self.run_cli("adopt", "--session", NEW, "--bot", "H", "--now", DAY1)
        self.assertEqual(adopted["owner"], NEW)
        self.begin(DAY2, session=OLD, code=1)
        attempt = self.begin(DAY2, session=NEW)
        self.run_cli("adopt", "--session", NEW, "--bot", "H", "--now", DAY2, code=1)
        self.assertEqual(attempt["outgoing"], NEW)

    def test_errors_hold_without_writing(self):
        before = self.ledger.read_text()
        self.run_cli("due", "--now", DAY2, "--published", "0.109.0", code=2)  # no install source
        self.run_cli("begin", "--session", "not-a-session", "--now", DAY2, code=1)
        self.run_cli("resume", "--attempt", "x", "--session", NEW, "--role", "skills-director",
                     code=1)
        self.assertEqual(before, self.ledger.read_text())
        self.ledger = self.dir / "missing.json"
        self.assertIn("no ledger", self.run_cli("due", "--now", DAY2, code=2))


if __name__ == "__main__":
    unittest.main()
