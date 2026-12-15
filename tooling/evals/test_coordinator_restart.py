"""Exercise the unattended coordinator restart ledger through its CLI with disposable state."""

import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import unittest


SCRIPT = (Path(__file__).resolve().parents[2] /
          "plugins/dv/skills/director-mode/scripts/coordinator_restart.py")
HANDOFF = SCRIPT.with_name("coordinator_handoff.py")
BOOTSTRAP = SCRIPT.parents[3] / "scripts" / "dv_latest_check.py"
GUIDE = SCRIPT.parents[1] / "references" / "coordinator-restarts.md"
OLD, NEW, OTHER, THIRD = (f"orca_session_id:{n}"
                          for n in ("old-home", "new-home", "other", "third-home"))
DAY1 = "2026-12-13T09:00:00-08:00"
DAY1_EARLY = "2026-12-13T03:00:00-08:00"
DAY2 = "2026-12-14T06:00:00-08:00"


class CoordinatorPrecheckTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dir = Path(directory.name)
        self.home = self.dir / "client home"
        self.project = self.dir / "role directory"
        self.project.mkdir()
        self.marker = self.dir / "invoked"
        self.marketplace = "villavicencio-skills"
        self.plugin = f"dv@{self.marketplace}"
        self.low = self.fake_install("0.108.0")
        self.high = self.fake_install("0.109.0")
        self.manifest = self.home / "plugins" / "installed_plugins.json"
        self.listing = self.dir / "listing.json"
        for name in ("claude", "codex"):
            cli = self.dir / name
            cli.write_text(f"#!/bin/sh\ncat {shlex.quote(str(self.listing))}\n")
            cli.chmod(0o700)
        line = re.search(r"--precheck '([^']+)'", GUIDE.read_text())
        self.command = line.group(1).replace("/opt/homebrew/bin/python3", shlex.quote(sys.executable))
        for placeholder, path in (("<role-directory>", self.project),
                                  ("<precheck-script>", BOOTSTRAP),
                                  ("<ledger>", self.dir / "ledger.json")):
            self.command = self.command.replace(placeholder, str(path))

    def fake_install(self, version):
        root = self.home / "plugins" / "cache" / self.marketplace / "dv" / version
        script = root / "skills" / "director-mode" / "scripts" / SCRIPT.name
        script.parent.mkdir(parents=True)
        script.write_text("import sys\nfrom pathlib import Path\n"
                          "assert sys.argv[2:] == ['due']\n"
                          f"Path({str(self.marker)!r}).write_text({version!r})\n")
        return root

    def configure(self, client):
        if client == "claude":
            selected = dict(installPath=str(self.low), version="0.108.0",
                            scope="project", projectPath=str(self.project))
            user = dict(installPath=str(self.high), version="0.109.0", scope="user")
            self.manifest.write_text(json.dumps({"plugins": {self.plugin: [selected, user]}}))
            return [dict(entry, id=self.plugin, enabled=True) for entry in (selected, user)]
        return {"installed": [dict(pluginId=self.plugin, version="0.108.0",
                                   installed=True, enabled=True)]}

    def run_precheck(self, client):
        command = self.command.replace('codex "$HOME/.codex"', f'{client} "{self.home}"')
        return subprocess.run(["/bin/sh", "-c", command], text=True, capture_output=True,
                              timeout=10, env=dict(os.environ, PATH=f"{self.dir}:{os.defpath}"))

    def test_documented_precheck_executes_only_the_selected_lower_version(self):
        for client in ("claude", "codex"):
            with self.subTest(client=client):
                self.listing.write_text(json.dumps(self.configure(client)))
                result = self.run_precheck(client)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.marker.read_text(), "0.108.0")
                self.marker.unlink()

    def test_documented_precheck_holds_on_missing_ambiguous_or_unreadable_install(self):
        for client in ("claude", "codex"):
            for failure in ("missing", "ambiguous", "unreadable", "disabled"):
                with self.subTest(client=client, failure=failure):
                    listing = self.configure(client)
                    entries = listing if client == "claude" else listing["installed"]
                    if failure == "missing":
                        entries.clear()
                    elif failure == "ambiguous":
                        entries.append(entries[0])
                    elif failure == "disabled":
                        entries[0]["enabled"] = False
                    self.listing.write_text("{" if failure == "unreadable" else json.dumps(listing))
                    result = self.run_precheck(client)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn(failure, result.stderr)
                    self.assertFalse(self.marker.exists())

    def test_documented_precheck_holds_on_missing_script_without_trying_another_install(self):
        (self.low / "skills" / "director-mode" / "scripts" / SCRIPT.name).unlink()
        for client in ("claude", "codex"):
            with self.subTest(client=client):
                self.listing.write_text(json.dumps(self.configure(client)))
                result = self.run_precheck(client)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(f"restart script is missing: {self.low}", result.stderr)
                self.assertFalse(self.marker.exists())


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

    def begin(self, now, session=OLD, published="0.108.0", installed="0.108.0", code=0,
              loaded=None):
        # The chat running begin says which dv it loaded; by default it is current.
        return self.run_cli("begin", "--session", session, "--now", now, "--published",
                            published, "--installed", installed, "--loaded", loaded or published,
                            code=code)

    def director_begin(self, now, launcher_loaded, published, installed=None, code=0):
        return self.run_cli("begin", "--session", OLD, "--by", OTHER, "--now", now,
                            "--published", published, "--installed", installed or published,
                            "--loaded", launcher_loaded, code=code)

    def ready(self, attempt, now, by=OLD, published="0.109.0", installed="0.109.0", loaded=None,
              code=0):
        extra = ("--loaded", loaded) if loaded else ()
        return self.run_cli("ready", "--attempt", attempt, "--by", by, "--now", now,
                            "--published", published, "--installed", installed, *extra,
                            code=code)

    def handoff(self, path, action, **request):
        result = subprocess.run([sys.executable, "-I", str(HANDOFF), str(path)],
                                input=json.dumps(dict(action=action, **request)), text=True,
                                capture_output=True, timeout=10)
        if result.returncode:
            return None
        return json.loads(result.stdout)

    def resume(self, attempt, now, session=NEW, loaded="0.108.0", code=0, verify=("--bot", "H"),
               published=None):
        # Resume reads the published list, so a fixture always names it; by default the loaded dv is current.
        extra = ("--published", published or loaded)
        return self.run_cli("resume", "--attempt", attempt, "--session", session,
                            "--loaded", loaded, "--now", now, *verify, *extra, code=code)

    def recover(self, attempt, now, session=NEW, loaded="0.108.0", published="0.109.0",
                installed="0.109.0", code=0, verify=("--bot", "H")):
        return self.run_cli("recover", "--attempt", attempt, "--session", session,
                            "--loaded", loaded, "--now", now, "--published", published,
                            "--installed", installed, *verify, code=code)

    def state(self):
        return json.loads(self.ledger.read_text())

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
        attempt = self.director_begin(DAY2, "0.108.0", "0.108.0")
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
        self.run_cli("adopt", "--session", NEW, "--bot", "H", "--now", DAY1, code=1)  # no --loaded
        adopted = self.run_cli("adopt", "--session", NEW, "--bot", "H", "--now", DAY1,
                               "--loaded", "0.108.0")
        self.assertEqual(adopted["owner"], NEW)
        self.begin(DAY2, session=OLD, code=1)
        attempt = self.begin(DAY2, session=NEW)
        self.run_cli("adopt", "--session", NEW, "--bot", "H", "--now", DAY2, code=1)
        self.assertEqual(attempt["outgoing"], NEW)

    def test_adopt_records_the_replacements_own_baseline(self):
        # The old owner's baseline is a day and a release behind; the manual replacement loaded
        # 0.109.0 this morning, so adopting it must not restart it for either.
        self.assertTrue(self.due(DAY2, "0.109.0", "0.109.0")["due"])
        adopted = self.run_cli("adopt", "--session", NEW, "--bot", "H", "--now", DAY2,
                               "--loaded", "0.109.0")
        self.assertEqual(adopted["owner"], NEW)
        self.assertEqual({k: adopted["last"][k] for k in ("pt_date", "release", "session")},
                         {"pt_date": "2026-12-14", "release": "0.109.0", "session": NEW})
        self.assertEqual(self.due(DAY2, "0.109.0", "0.109.0", code=3)["reason"], "not due")
        self.assertEqual(self.due("2026-12-14T20:00:00-08:00", "0.109.0", "0.109.0", code=3)
                         ["reason"], "not due")
        # A replacement that loaded an older dv is behind its own baseline and restarts for it.
        self.ledger.unlink()
        self.init("head-of-skills")
        self.run_cli("adopt", "--session", NEW, "--bot", "H", "--now", DAY2, "--loaded", "0.108.0")
        self.assertEqual(self.due(DAY2, "0.109.0", "0.109.0")["trigger"],
                         {"daily": None, "release": "0.109.0"})
        # A role without dv releases needs no dv to adopt and keeps its placeholder release.
        self.ledger = self.dir / "review.json"
        self.run_cli("init", "--role", "head-of-code-review", "--session", OLD, "--now", DAY1,
                     "--release-source", "none")
        adopted = self.run_cli("adopt", "--session", NEW, "--bot", "H", "--now", DAY2)
        self.assertEqual((adopted["last"]["release"], adopted["last"]["pt_date"]),
                         ("0.0.0", "2026-12-14"))

    def test_install_lag_holds_every_trigger_until_the_install_catches_up(self):
        # Daily time and a new release arrive together while the install is still behind.
        lag = self.due(DAY2, "0.109.0", "0.108.0", code=3)
        self.assertIn("waiting for the install", lag["reason"])
        self.begin(DAY2, published="0.109.0", installed="0.108.0", code=1)
        self.assertIsNone(self.state()["attempt"])
        # A daily trigger alone is held the same way when the install is behind the published dv.
        self.assertIn("waiting for the install", self.due(DAY2, "0.108.0", "0.107.0", code=3)["reason"])
        # An install ahead of the published list cannot be verified either.
        self.assertIn("ahead", self.due(DAY2, "0.108.0", "0.109.0", code=3)["reason"])
        # Once it catches up, one restart covers both and the successor must load that release.
        both = self.due(DAY2, "0.109.0", "0.109.0")
        self.assertEqual(both["requires"], "0.109.0")
        attempt = self.begin(DAY2, published="0.109.0", installed="0.109.0")
        self.assertEqual((attempt["requires"], attempt["trigger"]),
                         ("0.109.0", {"daily": "2026-12-14", "release": "0.109.0"}))
        self.assertEqual(self.begin(DAY2, published="0.109.0", installed="0.109.0"), attempt)
        self.begin(DAY2, session=OTHER, published="0.109.0", installed="0.109.0", code=1)
        self.assertEqual(self.resume(attempt["id"], DAY2, loaded="0.109.0")["owner"], NEW)
        self.assertEqual(self.state()["owner"], NEW)

    def test_release_source_none_ignores_the_install(self):
        self.ledger = self.dir / "review.json"
        self.run_cli("init", "--role", "head-of-code-review", "--session", OLD, "--now", DAY1,
                     "--release-source", "none")
        attempt = self.run_cli("begin", "--session", OLD, "--now", DAY2, "--published", "9.0.0",
                               "--installed", "0.1.0")
        self.assertEqual((attempt["requires"], attempt["trigger"]),
                         (None, {"daily": "2026-12-14", "release": None}))
        self.run_cli("recover", "--attempt", attempt["id"], "--session", NEW, "--loaded", "0.1.0",
                     "--bot", "H", "--now", DAY2, "--published", "9.0.0", "--installed", "9.0.0",
                     code=1)
        self.assertEqual(self.resume(attempt["id"], DAY2, loaded="0.1.0")["owner"], NEW)

    def test_a_newer_stable_release_finishes_the_attempt_and_an_unverified_one_does_not(self):
        attempt = self.begin(DAY2, published="0.109.0", installed="0.109.0")
        # 0.110.0 was published and installed after begin; the successor loaded it.
        unverified = self.resume(attempt["id"], DAY2, loaded="0.110.0", published="0.109.0", code=1)
        self.assertIn("not a published stable", unverified)
        self.resume(attempt["id"], DAY2, loaded="0.108.0", published="0.110.0", code=1)
        self.assertIsNotNone(self.state()["attempt"])
        done = self.resume(attempt["id"], DAY2, loaded="0.110.0", published="0.110.0")
        self.assertEqual((done["owner"], done["last"]["release"], done["last"]["pt_date"]),
                         (NEW, "0.110.0", "2026-12-14"))
        self.assertIsNone(done["attempt"])
        # The loaded 0.110.0 is the baseline: nothing is due for it again.
        self.assertEqual(self.due("2026-12-14T20:00:00-08:00", "0.110.0", "0.110.0", code=3)
                         ["reason"], "not due")

    def test_successor_that_met_the_original_requires_but_is_behind_current_is_stale(self):
        # Pending release X=0.109.0; Y=0.110.0 was published during the handoff; the successor
        # still loaded X. The current-release check holds it, whatever the original requires.
        attempt = self.begin(DAY2, published="0.109.0", installed="0.109.0")
        before = self.state()
        refusal = self.resume(attempt["id"], DAY2, loaded="0.109.0", published="0.110.0", code=1)
        self.assertIn("current release is 0.110.0", refusal)
        self.assertIn("recover", refusal)
        self.assertEqual(self.state(), before)
        # Y published but not installed yet: it cannot recover either, so nothing changes.
        self.recover(attempt["id"], DAY2, loaded="0.109.0", published="0.110.0",
                     installed="0.109.0", code=1)
        self.assertEqual(self.state(), before)
        # A chat that is already current is told to resume, never to recover.
        self.recover(attempt["id"], DAY2, loaded="0.110.0", published="0.110.0",
                     installed="0.110.0", code=1)
        # Once Y is installed, the same verified Home chat recovers under one fresh attempt.
        self.home(NEW)
        again = self.recover(attempt["id"], DAY2, loaded="0.109.0", published="0.110.0",
                             installed="0.110.0")
        self.assertEqual((again["requires"], again["outgoing"], again["recovers"]),
                         ("0.110.0", NEW, attempt["id"]))
        state = self.state()
        self.assertEqual((state["owner"], state["last"], state["attempt"]["id"]),
                         (NEW, before["last"], again["id"]))
        # The old attempt cannot resume for anyone; the stale chat is still not a successor.
        self.resume(attempt["id"], DAY2, loaded="0.110.0", published="0.110.0", code=1)
        self.resume(again["id"], DAY2, loaded="0.110.0", published="0.110.0", code=1)
        # A successor that actually loaded the current release Y finishes the recovered attempt.
        self.home(THIRD)
        done = self.resume(again["id"], DAY2, session=THIRD, loaded="0.110.0",
                           published="0.110.0")
        self.assertEqual((done["owner"], done["last"]["release"], done["attempt"]),
                         (THIRD, "0.110.0", None))

    def test_successor_that_loaded_the_newer_current_release_resumes_the_original_attempt(self):
        attempt = self.begin(DAY2, published="0.109.0", installed="0.109.0")
        done = self.resume(attempt["id"], DAY2, loaded="0.110.0", published="0.110.0")
        self.assertEqual((done["owner"], done["last"]["release"], done["last"]["attempt"]),
                         (NEW, "0.110.0", attempt["id"]))

    def test_resume_holds_when_the_published_list_cannot_be_read(self):
        attempt = self.begin(DAY2)
        gh = self.dir / "bin" / "gh"
        gh.parent.mkdir()
        gh.write_text("#!/bin/sh\necho 'rate limited' >&2\nexit 1\n")
        gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
        env = dict(os.environ, COORDINATOR_RESTART_ORCA=str(self.orca),
                   PATH=f"{gh.parent}:{os.environ['PATH']}")  # a gh that always fails first
        result = subprocess.run([sys.executable, "-I", str(SCRIPT), str(self.ledger), "resume",
                                 "--attempt", attempt["id"], "--session", NEW, "--loaded",
                                 "0.108.0", "--now", DAY2, "--bot", "H"], text=True,
                                capture_output=True, timeout=10, env=env)
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.assertIn("published release unreadable", result.stderr)
        self.assertIsNotNone(self.state()["attempt"])

    def test_daily_only_attempt_needs_the_install_it_began_with(self):
        attempt = self.begin(DAY2)
        self.assertEqual((attempt["requires"], attempt["trigger"]["release"]), ("0.108.0", None))
        self.resume(attempt["id"], DAY2, loaded="0.107.0", code=1)
        self.assertEqual(self.resume(attempt["id"], DAY2, loaded="0.108.0")["owner"], NEW)

    def test_pending_stale_successor_recovers_without_a_second_owner(self):
        attempt = self.begin(DAY2, published="0.109.0", installed="0.109.0")
        before = self.state()
        # The new Home Chat loaded 0.108.0: it cannot resume, and no one else owns the role.
        refusal = self.resume(attempt["id"], DAY2, loaded="0.108.0", published="0.109.0", code=1)
        self.assertIn("recover", refusal)
        self.assertEqual(self.state(), before)
        # Recover is held while the install is behind, for a chat that is not the one Home Chat,
        # for a chat that loaded enough to resume, and for the outgoing chat.
        self.recover(attempt["id"], DAY2, installed="0.108.0", code=1)
        self.home(OTHER)
        self.recover(attempt["id"], DAY2, code=1)
        self.home(NEW)
        self.recover(attempt["id"], DAY2, loaded="0.109.0", code=1)
        self.recover(attempt["id"], DAY2, session=OLD, code=1)
        self.recover("wrong", DAY2, code=1)
        self.assertEqual(self.state(), before)
        # Once the install matches, the stale chat becomes the one owner under a fresh attempt.
        again = self.recover(attempt["id"], "2026-12-14T07:00:00-08:00")
        self.assertNotEqual(again["id"], attempt["id"])
        self.assertEqual((again["recovers"], again["outgoing"], again["by"], again["wake"],
                          again["requires"], again["trigger"]),
                         (attempt["id"], NEW, NEW, None, "0.109.0", attempt["trigger"]))
        state = self.state()
        self.assertEqual((state["owner"], state["last"]), (NEW, before["last"]))
        # The old attempt's receipt can no longer complete, for the stale chat or any other.
        self.resume(attempt["id"], DAY2, loaded="0.109.0", code=1)
        self.begin("2026-12-14T07:00:00-08:00", session=OLD, published="0.109.0",
                   installed="0.109.0", code=1)
        # The stale chat replaced itself; the successor loaded 0.109.0 and resumes the new attempt.
        self.home(THIRD)
        self.resume(again["id"], DAY2, session=NEW, loaded="0.109.0", code=1)
        done = self.resume(again["id"], DAY2, session=THIRD, loaded="0.109.0")
        self.assertEqual((done["owner"], done["last"]["session"], done["last"]["attempt"]),
                         (THIRD, THIRD, again["id"]))
        self.assertEqual(done["last"]["pt_date"], "2026-12-14")
        self.assertEqual(done["last"]["release"], "0.109.0")
        self.assertIsNone(done["attempt"])

    def test_recovered_attempt_that_never_replaces_the_chat_aborts_to_that_chat(self):
        attempt = self.begin(DAY2, published="0.109.0", installed="0.109.0")
        again = self.recover(attempt["id"], DAY2)
        aborted = self.run_cli("abort", "--attempt", again["id"], "--by", NEW, "--reason",
                               "stale Home Chat still open", "--now", DAY2)
        self.assertEqual((aborted["owner"], aborted["attempt"]), (NEW, None))

    def test_recover_waits_for_a_director_rotation_and_never_serves_the_director(self):
        director = self.dir / "director.json"
        checkpoint = self.dir / "checkpoint.json"
        checkpoint.write_text(json.dumps({"phase": "frozen", "owner": {"session": OLD}}))
        self.ledger = director
        self.init("skills-director", "--handoff-ledger", str(checkpoint))
        self.director_begin(DAY2, "0.108.0", "0.108.0")
        self.ledger = self.dir / "head.json"
        self.init("head-of-skills", "--hold-while-director", str(director), session=OLD)
        # The Director's rotation is open: Skills Home cannot even begin, so nothing to recover.
        self.begin(DAY2, published="0.109.0", installed="0.109.0", code=1)
        # A pending Home attempt made before that rotation still cannot recover during it.
        self.ledger.unlink()
        self.init("head-of-skills", session=OLD)
        attempt = self.begin(DAY2, published="0.109.0", installed="0.109.0")
        state = self.state()
        state["config"]["hold_while_director"] = str(director)
        self.ledger.write_text(json.dumps(state))
        self.recover(attempt["id"], DAY2, code=1)
        # The Director itself is refused: its planned handoff owns recovery.
        self.ledger = director
        pending = self.state()["attempt"]
        self.run_cli("recover", "--attempt", pending["id"], "--session", NEW, "--loaded", "0.107.0",
                     "--now", DAY2, "--published", "0.108.0", "--installed", "0.108.0", code=1)

    def test_repeated_resume_proves_the_current_owner_each_time(self):
        attempt = self.begin(DAY2)
        done = self.resume(attempt["id"], DAY2)
        self.assertEqual(self.resume(attempt["id"], DAY2), done)
        before = self.state()
        # Orca now shows another chat as the one Home Chat: the receipt no longer proves anything.
        self.home(OTHER)
        self.resume(attempt["id"], DAY2, code=1)
        self.resume(attempt["id"], DAY2, verify=(), code=1)
        # A manual adoption moved the owner on: the old receipt cannot be presented as current.
        self.run_cli("adopt", "--session", OTHER, "--bot", "H", "--now", DAY2, "--loaded",
                     "0.108.0")
        self.home(NEW)
        self.assertIn("no such attempt", self.resume(attempt["id"], DAY2, code=1))
        self.assertEqual(self.state()["owner"], OTHER)
        self.assertNotEqual(before["owner"], self.state()["owner"])

    def test_repeated_resume_after_a_recovery_cannot_present_the_old_owner(self):
        first = self.begin(DAY2, published="0.109.0", installed="0.109.0")
        self.resume(first["id"], DAY2, loaded="0.109.0")
        day3 = "2026-12-15T06:00:00-08:00"
        second = self.begin(day3, session=NEW, published="0.109.0", installed="0.109.0")
        # THIRD loaded an older dv, so it recovers and is the one owner; the ledger still names the
        # first attempt as the last completed one, by NEW.
        self.home(THIRD)
        again = self.recover(second["id"], day3, session=THIRD, loaded="0.108.0")
        self.assertEqual((self.state()["owner"], self.state()["last"]["session"]), (THIRD, NEW))
        self.run_cli("abort", "--attempt", again["id"], "--by", THIRD, "--reason", "still open",
                     "--now", day3)
        # Even if Orca showed NEW as Home again, the repeated receipt is not the current owner's.
        self.home(NEW)
        self.assertIn("no longer the role's owner", self.resume(first["id"], day3, code=1))

    def test_marketplace_is_a_saved_setting(self):
        self.ledger = self.dir / "market.json"
        self.init("head-of-skills", "--marketplace", "other-market")
        self.assertEqual(self.state()["config"]["marketplace"], "other-market")
        self.run_cli("due", "--now", DAY2, "--marketplace", "villavicencio-skills", code=2)
        self.assertEqual(self.dir.joinpath("restart.json").exists(), True)
        default = json.loads((self.dir / "restart.json").read_text())
        self.assertEqual(default["config"]["marketplace"], "villavicencio-skills")

    def test_begin_records_the_runner_dv_and_refuses_an_unpublished_one(self):
        self.begin(DAY2, published="0.109.0", installed="0.109.0", loaded="0.110.0", code=1)
        self.run_cli("begin", "--session", OLD, "--now", DAY2, "--published", "0.109.0",
                     "--installed", "0.109.0", code=1)  # a dv role says what it loaded
        self.assertIsNone(self.state()["attempt"])
        attempt = self.begin(DAY2, published="0.109.0", installed="0.109.0")
        self.assertEqual(attempt["runner_loaded"], "0.109.0")

    def test_stale_head_hands_off_after_a_release_to_one_current_successor(self):
        # Home loaded 0.108.0; 0.109.0 is published and installed, so Home is stale and the
        # release restart is due. Begin is its handoff route: it is allowed and recorded.
        self.assertEqual(self.due(DAY1, "0.109.0", "0.109.0")["trigger"],
                         {"daily": None, "release": "0.109.0"})
        attempt = self.begin(DAY1, published="0.109.0", installed="0.109.0", loaded="0.108.0")
        self.assertEqual((attempt["runner_loaded"], attempt["requires"], attempt["outgoing"]),
                         ("0.108.0", "0.109.0", OLD))
        # A repeated trigger or lost reply gets the same attempt; another chat cannot begin.
        self.assertEqual(self.begin(DAY1, published="0.109.0", installed="0.109.0",
                                    loaded="0.108.0"), attempt)
        self.begin(DAY1, session=OTHER, published="0.109.0", installed="0.109.0",
                   loaded="0.109.0", code=1)
        # Just before new-chat: only the chat that began it, and only while the install is current.
        self.ready(attempt["id"], DAY1, by=OTHER, code=1)
        before = self.state()
        self.assertIn("waiting for the install",
                      self.ready(attempt["id"], DAY1, published="0.110.0", code=1))
        self.assertEqual(self.state(), before)
        self.assertTrue(self.ready(attempt["id"], DAY1)["ready"])
        # The successor loaded the current release and becomes the one owner.
        self.resume(attempt["id"], DAY1, loaded="0.108.0", published="0.109.0", code=1)
        done = self.resume(attempt["id"], DAY1, loaded="0.109.0")
        self.assertEqual((done["owner"], done["last"]["release"], done["attempt"]),
                         (NEW, "0.109.0", None))
        self.ready(attempt["id"], DAY1, code=1)  # nothing pending any more
        self.begin(DAY1, session=OLD, published="0.109.0", installed="0.109.0",
                   loaded="0.108.0", code=1)

    def test_stale_launcher_never_begins_a_director_rotation(self):
        checkpoint = self.dir / "checkpoint.json"
        checkpoint.write_text(json.dumps({"phase": "active", "owner": {"session": OLD}}))
        self.ledger = self.dir / "director.json"
        self.init("skills-director", "--handoff-ledger", str(checkpoint))
        refusal = self.director_begin(DAY1, "0.108.0", "0.109.0", code=1)
        self.assertIn("restarts itself first", refusal)
        self.assertIsNone(self.state()["attempt"])
        attempt = self.director_begin(DAY1, "0.109.0", "0.109.0")
        self.assertEqual(attempt["runner_loaded"], "0.109.0")
        # The launcher names its dv just before the launch.
        self.ready(attempt["id"], DAY1, by=OTHER, code=1)
        self.assertTrue(self.ready(attempt["id"], DAY1, by=OTHER, loaded="0.109.0")["ready"])
        # 0.110.0 came out and is installed: before reservation the stale launcher holds.
        checkpoint.write_text(json.dumps({"phase": "frozen", "owner": {"session": OLD}}))
        held = self.ready(attempt["id"], DAY1, by=OTHER, loaded="0.109.0", published="0.110.0",
                          installed="0.110.0", code=1)
        self.assertIn("restart Skills Home first", held)
        # After reservation it finishes that one attempt, only once the install is current.
        checkpoint.write_text(json.dumps({"phase": "pending", "owner": {"session": OLD}}))
        self.ready(attempt["id"], DAY1, by=OTHER, loaded="0.109.0", published="0.110.0",
                   installed="0.109.0", code=1)
        finish = self.ready(attempt["id"], DAY1, by=OTHER, loaded="0.109.0",
                            published="0.110.0", installed="0.110.0")
        self.assertEqual(finish["finishing_reserved_attempt"], "pending")

    def test_stale_director_hands_off_through_the_checkpoint_to_one_current_successor(self):
        # End to end with the shipped checkpoint script. The Director loaded 0.108.0; 0.109.0 is
        # published and installed; current Skills Home (0.109.0) runs the rotation.
        def chat(session):
            return {"host": "hal", "runtime": "rt", "route": "skills/main", "session": session}
        old, home, new, other = chat(OLD), chat(OTHER), chat(NEW), chat(THIRD)
        checkpoint = self.dir / "checkpoint.json"
        active = self.handoff(checkpoint, "initialize", role="skills-director", owner=old)
        self.ledger = self.dir / "director.json"
        self.init("skills-director", "--handoff-ledger", str(checkpoint))
        attempt = self.director_begin(DAY1, "0.109.0", "0.109.0")
        self.assertEqual(attempt["trigger"], {"daily": None, "release": "0.109.0"})
        # VIL-1684: the stale Director still owes the merge of PR 300 (its custody record names
        # this Director). The freeze is refused, so nothing is fenced or reserved, and Skills
        # Home may abort before reservation; owner, record and messages are untouched.
        owed = {"key": "villavicencio/skills#300@" + "a" * 40, "merger": OLD,
                "custody": "comment 123"}
        snapshot = {"in_flight": ["VIL-1 dispatch d1"], "queue": ["item 7"],
                    "decisions": ["item 9 awaiting David"], "pull_requests": [owed],
                    "messages": [{"id": "m-1", "from": "Lead", "status": "unread"}]}
        trigger = f"release:dv--v0.109.0:{attempt['id']}"
        self.assertIsNone(self.handoff(checkpoint, "freeze", expected=active["digest"],
                                       owner=old, snapshot=snapshot, trigger=trigger))
        self.assertIsNone(self.handoff(checkpoint, "reserve", expected=active["digest"],
                                       launcher=home))
        self.assertEqual(self.handoff(checkpoint, "read"), active)
        self.ready(attempt["id"], DAY1, by=OTHER, loaded="0.109.0")  # a hold is recoverable
        # The record's authorized disposition handed PR 300 to another Director's record (the
        # existing transfer route, not this tool); the Director records it unchanged and freezes.
        snapshot["pull_requests"] = [dict(owed, merger=THIRD, custody="comment 456")]
        frozen = self.handoff(checkpoint, "freeze", expected=active["digest"], owner=old,
                              snapshot=snapshot, trigger=trigger)
        self.assertIsNotNone(frozen)
        self.assertTrue(self.ready(attempt["id"], DAY1, by=OTHER, loaded="0.109.0")["ready"])
        pending = self.handoff(checkpoint, "reserve", expected=frozen["digest"], launcher=home)
        # A lost launch reply: a second reservation or a repeated begin starts nothing new.
        self.assertIsNone(self.handoff(checkpoint, "reserve", expected=frozen["digest"],
                                       launcher=home))
        self.assertEqual(self.director_begin(DAY1, "0.109.0", "0.109.0"), attempt)
        # Until the checkpoint names the successor active, the restart cannot complete.
        self.resume(attempt["id"], DAY1, loaded="0.109.0",
                    verify=("--by", OTHER), code=1)
        candidate = self.handoff(checkpoint, "record", expected=pending["digest"],
                                 launcher=home, candidate=new, receipt="launch op-1")
        self.assertIsNone(self.handoff(checkpoint, "record", expected=pending["digest"],
                                       launcher=home, candidate=other, receipt="launch op-2"))
        self.resume(attempt["id"], DAY1, loaded="0.109.0", verify=("--by", OTHER), code=1)
        accepted = self.handoff(checkpoint, "accept", expected=candidate["digest"],
                                launcher=home, candidate=new,
                                snapshot_digest=candidate["snapshot_digest"],
                                old_owner_fenced=True, exclusive_owner_verified=True,
                                loaded_version_current=True, sources_reconciled=True)
        self.assertEqual(accepted["state"]["owner"], new)
        # The successor must be on the current release; the stale one is refused.
        self.resume(attempt["id"], DAY1, loaded="0.108.0", published="0.109.0",
                    verify=("--by", OTHER), code=1)
        done = self.resume(attempt["id"], DAY1, loaded="0.109.0", verify=("--by", OTHER))
        self.assertEqual((done["owner"], done["attempt"], done["last"]["release"]),
                         (NEW, None, "0.109.0"))
        # Queue, messages and the exact merge record came through unchanged, with the record's
        # own Merger still named: nothing gave the successor or the stale Director that merge.
        self.assertEqual(accepted["state"]["snapshot"], snapshot)
        self.assertEqual(accepted["state"]["snapshot"]["pull_requests"][0]["merger"], THIRD)
        # A replayed trigger for the old Director cannot rotate the role again.
        self.assertIn("recorded owner", self.director_begin(DAY1, "0.109.0", "0.109.0", code=1))

    def test_incomplete_director_checkpoint_holds_the_attempt(self):
        def chat(session):
            return {"host": "hal", "runtime": "rt", "route": "skills/main", "session": session}
        checkpoint = self.dir / "checkpoint.json"
        active = self.handoff(checkpoint, "initialize", role="skills-director", owner=chat(OLD))
        self.ledger = self.dir / "director.json"
        self.init("skills-director", "--handoff-ledger", str(checkpoint))
        attempt = self.director_begin(DAY1, "0.109.0", "0.109.0")
        # A snapshot missing a field is refused; nothing can be reserved, nothing resumes.
        self.assertIsNone(self.handoff(checkpoint, "freeze", expected=active["digest"],
                                       owner=chat(OLD), snapshot={"queue": []}, trigger="t"))
        self.assertIsNone(self.handoff(checkpoint, "reserve", expected=active["digest"],
                                       launcher=chat(OTHER)))
        self.resume(attempt["id"], DAY1, loaded="0.109.0", verify=("--by", OTHER), code=1)
        self.assertEqual(self.state()["attempt"]["id"], attempt["id"])
        # Before reservation the launcher may abort; the incumbent stays the owner.
        aborted = self.run_cli("abort", "--attempt", attempt["id"], "--by", OTHER, "--reason",
                               "checkpoint incomplete", "--now", DAY1)
        self.assertEqual((aborted["owner"], aborted["attempt"]), (OLD, None))

    def broken_gh(self):
        """A gh that fails and leaves a mark, to prove a command reads no dv release."""
        gh = self.dir / "bin" / "gh"
        gh.parent.mkdir(exist_ok=True)
        mark = self.dir / "gh-called"
        gh.write_text(f"#!/bin/sh\ntouch '{mark}'\necho 'rate limited' >&2\nexit 1\n")
        gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
        return dict(PATH=f"{gh.parent}:{os.environ['PATH']}"), mark

    def run_env(self, env, command, *args):
        full = dict(os.environ, COORDINATOR_RESTART_ORCA=str(self.orca), **env)
        return subprocess.run([sys.executable, "-I", str(SCRIPT), str(self.ledger), command,
                               *args], text=True, capture_output=True, timeout=10, env=full)

    def test_f101737_7_release_source_none_head_resumes_daily_without_dv(self):
        # Head of Code Review: daily only, no dv anywhere. Every step runs with a gh that fails,
        # no --published, --installed or --loaded, and must never read a dv release.
        env, mark = self.broken_gh()
        self.ledger = self.dir / "review.json"
        self.run_cli("init", "--role", "head-of-code-review", "--session", OLD, "--now", DAY1,
                     "--release-source", "none")
        due = self.run_env(env, "due", "--now", DAY2)
        self.assertEqual(due.returncode, 0, due.stderr)
        begin = self.run_env(env, "begin", "--session", OLD, "--now", DAY2)
        self.assertEqual(begin.returncode, 0, begin.stderr)
        attempt = json.loads(begin.stdout)
        ready = self.run_env(env, "ready", "--attempt", attempt["id"], "--by", OLD, "--now", DAY2)
        self.assertEqual(ready.returncode, 0, ready.stderr)
        # Home ownership is still verified: another chat as Home is refused.
        self.home(OTHER)
        wrong = self.run_env(env, "resume", "--attempt", attempt["id"], "--session", NEW,
                             "--bot", "H", "--now", DAY2)
        self.assertEqual(wrong.returncode, 1)
        self.home(NEW)
        done = self.run_env(env, "resume", "--attempt", attempt["id"], "--session", NEW,
                            "--bot", "H", "--now", DAY2)
        self.assertEqual(done.returncode, 0, done.stderr)
        record = json.loads(done.stdout)
        self.assertEqual((record["owner"], record["last"]["pt_date"], record["last"]["release"]),
                         (NEW, "2026-12-14", "0.0.0"))
        again = self.run_env(env, "resume", "--attempt", attempt["id"], "--session", NEW,
                             "--bot", "H", "--now", DAY2)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertFalse(mark.exists(), "a release-source-none role read a dv release")
        # The guide gives that role its own successor branch with no dv step.
        guide = " ".join(GUIDE.read_text().split())
        self.assertIn("A role without dv releases (Head of Code Review) skips the dv check", guide)

    def test_f101737_4_director_abort_only_before_reservation(self):
        checkpoint = self.dir / "checkpoint.json"
        checkpoint.write_text(json.dumps({"phase": "active", "owner": {"session": OLD}}))
        self.ledger = self.dir / "director.json"
        self.init("skills-director", "--handoff-ledger", str(checkpoint))
        attempt = self.director_begin(DAY1, "0.109.0", "0.109.0")
        before = self.state()
        refused = [
            json.dumps({"phase": "pending", "owner": {"session": OLD}}),
            json.dumps({"phase": "candidate", "owner": {"session": OLD}}),
            json.dumps({"phase": "active", "owner": {"session": NEW}}),  # accepted successor
            json.dumps({"phase": "frozen", "owner": {"session": THIRD}}),  # another incumbent
            json.dumps({"owner": {"session": OLD}}),  # no phase
            "not json",
        ]
        for text in refused + [None]:
            if text is None:
                checkpoint.unlink()
            else:
                checkpoint.write_text(text)
            out = self.run_cli("abort", "--attempt", attempt["id"], "--by", OTHER, "--reason",
                               "x", "--now", DAY1, code=1)
            self.assertTrue("reconcile under this attempt" in out or "unreadable" in out, out)
            self.assertEqual(self.state(), before)
        # Reserved: reconciliation goes on under the same attempt; no second begin is possible.
        checkpoint.write_text(json.dumps({"phase": "pending", "owner": {"session": OLD}}))
        self.assertEqual(self.director_begin(DAY1, "0.109.0", "0.109.0"), attempt)
        self.assertTrue(self.due("2026-12-13T10:00:00-08:00", "0.109.0", "0.109.0")["due"])
        # Before reservation (active or frozen, still the outgoing Director) abort is allowed.
        for phase in ("frozen", "active"):
            checkpoint.write_text(json.dumps({"phase": phase, "owner": {"session": OLD}}))
            if self.state()["attempt"] is None:
                attempt = self.director_begin("2026-12-13T10:00:00-08:00", "0.109.0", "0.109.0")
            aborted = self.run_cli("abort", "--attempt", attempt["id"], "--by", OTHER,
                                   "--reason", "rolled back before reservation", "--now", DAY1)
            self.assertEqual((aborted["owner"], aborted["attempt"]), (OLD, None))

    def test_f101737_5_repeated_resume_rechecks_the_current_release(self):
        attempt = self.begin(DAY2, published="0.109.0", installed="0.109.0")
        done = self.resume(attempt["id"], DAY2, loaded="0.109.0")
        before = self.state()
        self.assertEqual(self.resume(attempt["id"], DAY2, loaded="0.109.0"), done)
        # A release published since the first receipt makes the repeat stale.
        stale = self.resume(attempt["id"], DAY2, loaded="0.109.0", published="0.110.0", code=1)
        self.assertIn("current release is 0.110.0", stale)
        # An unpublished or unknown version is not success either.
        self.assertIn("not a published stable",
                      self.resume(attempt["id"], DAY2, loaded="0.110.0", published="0.109.0",
                                  code=1))
        self.run_cli("resume", "--attempt", attempt["id"], "--session", NEW, "--bot", "H",
                     "--now", DAY2, "--published", "0.109.0", code=1)  # no --loaded
        env, _ = self.broken_gh()
        unreadable = self.run_env(env, "resume", "--attempt", attempt["id"], "--session", NEW,
                                  "--loaded", "0.109.0", "--bot", "H", "--now", DAY2)
        self.assertEqual(unreadable.returncode, 1)
        self.assertIn("published release unreadable", unreadable.stderr)
        self.assertEqual(self.state(), before)

    def test_f101737_1_pending_home_attempt_held_when_director_rotation_starts_after_begin(self):
        checkpoint = self.dir / "checkpoint.json"
        checkpoint.write_text(json.dumps({"phase": "active", "owner": {"session": THIRD}}))
        director = self.dir / "director.json"
        self.ledger = director
        self.init("skills-director", "--handoff-ledger", str(checkpoint), session=THIRD)
        head = self.dir / "head.json"
        self.ledger = head
        self.init("head-of-skills", "--hold-while-director", str(director))
        attempt = self.begin(DAY2)
        self.assertTrue(self.ready(attempt["id"], DAY2, published="0.108.0",
                                   installed="0.108.0")["ready"])
        # The Director rotation begins after the Home attempt did.
        self.ledger = director
        rotation = self.run_cli("begin", "--session", THIRD, "--by", OLD, "--now", DAY2,
                                "--published", "0.108.0", "--installed", "0.108.0",
                                "--loaded", "0.108.0")
        self.ledger = head
        before = self.state()
        held = self.ready(attempt["id"], DAY2, published="0.108.0", installed="0.108.0", code=1)
        self.assertIn(rotation["id"], held)
        # Evaluation still reports the attempt for reconciling, marked not to replace.
        report = self.due("2026-12-14T06:30:00-08:00")
        self.assertTrue(report["due"])
        self.assertIn("do not replace", report["reason"])
        self.assertEqual(self.state(), before)
        # Reconciliation is preserved: a successor already in place resumes...
        done = self.resume(attempt["id"], DAY2)
        self.assertEqual(done["owner"], NEW)
        # ...and an outgoing chat that never replaced itself aborts and keeps the role.
        second = self.begin("2026-12-15T06:00:00-08:00", session=NEW, code=1)
        self.assertIn("rotation", second)
        # An unreadable Director ledger also holds the replacement.
        self.ledger = self.dir / "head2.json"
        self.init("head-of-skills", "--hold-while-director", str(director))
        state = self.state()
        state["attempt"] = dict(attempt, outgoing=OLD, by=OLD)
        self.ledger.write_text(json.dumps(state))
        aborted = self.run_cli("abort", "--attempt", attempt["id"], "--by", OLD, "--reason",
                               "Director rotation began before new-chat", "--now", DAY2)
        self.assertEqual((aborted["owner"], aborted["attempt"]), (OLD, None))
        state["attempt"] = dict(attempt, outgoing=OLD, by=OLD)
        self.ledger.write_text(json.dumps(state))
        director.write_text("not json")
        self.assertIn("unreadable", self.ready(attempt["id"], DAY2, published="0.108.0",
                                               installed="0.108.0", code=1))
        self.assertIn("do not replace", self.due("2026-12-14T06:30:00-08:00")["reason"])

    def test_errors_hold_without_writing(self):
        before = self.ledger.read_text()
        self.run_cli("due", "--now", DAY2, "--published", "0.109.0", code=2)  # no install source
        self.run_cli("begin", "--session", "not-a-session", "--now", DAY2, code=1)
        self.run_cli("resume", "--attempt", "x", "--session", NEW, "--role", "skills-director",
                     code=1)
        self.assertEqual(before, self.ledger.read_text())
        self.ledger = self.dir / "missing.json"
        self.assertIn("no ledger", self.run_cli("due", "--now", DAY2, code=2))


GUIDE = SCRIPT.parents[1] / "references/coordinator-restarts.md"
DIRECTOR = SCRIPT.parents[1] / "SKILL.md"


def stale_route_problems(guide, director):
    """What is missing from the stale-incumbent restart route (VIL-1663)."""
    out = []
    flat = " ".join(guide.split())
    if "## A stale incumbent" not in guide:
        return ["the restart guide has no stale-incumbent section"]
    section = " ".join(guide.split("## A stale incumbent", 1)[1].split())
    for need in ("a fresh session picks up the update", "`not verified`",
                 "answers no question or handoff", "recorded in the snapshot's "
                 "`pull_requests` unchanged", "does not freeze: it replies that the rotation is "
                 "held on that PR", "never begins a rotation while stale",
                 "Everything else stays held"):
        if need not in section:
            out.append("stale section lacks: " + need)
    if "`ready --attempt <attempt> --by <this chat>`" not in flat:
        out.append("the Head does not run ready before new-chat")
    dflat = " ".join(director.split())
    if ('"A stale incumbent", and nothing beyond them' not in dflat
            or 'limited to the restart guide\'s "A stale incumbent"' not in dflat):
        out.append("director-mode does not point a stale chat at the limited route")
    return out


class StaleRouteText(unittest.TestCase):
    def test_shipped_text_is_whole(self):
        self.assertEqual(stale_route_problems(GUIDE.read_text(), DIRECTOR.read_text()), [])

    def test_control_without_the_section_or_the_limit_is_caught(self):
        guide, director = GUIDE.read_text(), DIRECTOR.read_text()
        self.assertTrue(stale_route_problems(guide.replace("## A stale incumbent", "## Other"),
                                             director))
        self.assertTrue(stale_route_problems(guide.replace("Everything else stays held", "Also"),
                                             director))
        self.assertTrue(stale_route_problems(guide, director.replace("and\nnothing beyond them",
                                                                     "and more")))


if __name__ == "__main__":
    unittest.main()
