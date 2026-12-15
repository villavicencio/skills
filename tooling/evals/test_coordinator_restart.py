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
BOOTSTRAP = SCRIPT.parents[3] / "scripts" / "dv_latest_check.py"
GUIDE = SCRIPT.parents[1] / "references" / "coordinator-restarts.md"
OLD, NEW, OTHER, THIRD = (f"orca_session_id:{n}"
                          for n in ("old-home", "new-home", "other", "third-home"))
DAY1 = "2026-12-13T09:00:00-08:00"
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


class HeadRestartTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.ledger = self.root / "restart.json"
        self.state_file = self.root / "STATE.md"
        self.saved = ("Queue: item 7\nIn flight: worker 4\nDecision: awaiting owner\n"
                      "Hold: no activation\nPending: Lead, message m-1, item 7\n"
                      "PR: skills#300 at exact head, existing Merger and custody link\n")
        self.state_file.write_text(self.saved)
        self.orca = self.root / "orca"
        self.home(OLD)
        gh = self.root / "gh"
        self.gh_called = self.root / "gh-called"
        gh.write_text(f'#!/bin/sh\ntouch "{self.gh_called}"\nexit 1\n')
        gh.chmod(0o700)
        codex = self.root / "codex"
        codex.write_text('#!/bin/sh\n[ "$*" = "plugin list --marketplace villavicencio-skills --json" ] || exit 1\n'
                         "printf '%s\\n' '{\"installed\":[]}'\n")
        codex.chmod(0o700)

    def home(self, *sessions):
        chats = [{"id": session.split(":")[1], "home": True, "homeOf": "owner", "closed": False}
                 for session in sessions]
        (self.root / "chats").write_text(json.dumps({"ok": True, "result": {"chats": chats}}))
        self.orca.write_text(
            '#!/bin/sh\ncase "$*" in\n'
            f'  "bot chats --bot Fixture --json") cat {shlex.quote(str(self.root / "chats"))} ;;\n'
            f'  "automations list --json") cat {shlex.quote(str(self.root / "automations"))} ;;\n'
            '  *) exit 1 ;;\nesac\n')
        self.orca.chmod(stat.S_IRWXU)

    def call(self, command, *extra, code=0):
        result = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), str(self.ledger), command, *extra],
            capture_output=True, text=True, timeout=10,
            env={**os.environ, "COORDINATOR_RESTART_ORCA": str(self.orca),
                 "PATH": f"{self.root}:{os.defpath}",
                 "DV_LATEST_CHECK_GH": str(self.root / "gh")})
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return json.loads(result.stdout) if result.stdout else result.stderr

    def init(self, *options, code=0):
        return self.call("init", "--now", DAY1, "--role", "head-of-skills",
                         "--bot", "Fixture", "--session", OLD,
                         "--state-file", str(self.state_file), *options, code=code)

    def release_init(self):
        self.init("--release-source", "dv", "--loaded", "0.108.0", "--plugin-client", "codex",
                  "--plugin-home", str(self.root))

    def attempt(self, *options, now=DAY2, session=OLD):
        attempt = self.call("begin", "--session", session, "--now", now, *options)
        self.wake(attempt, session)
        return attempt

    def wake(self, attempt, session):
        self.call("wake", "--session", session, "--attempt", attempt["id"], "--wake-id", "wake-1")

    def ready(self, attempt, *options, session=OLD, code=0):
        return self.call("ready", "--session", session, "--attempt", attempt["id"], "--now", DAY2,
                         *options, code=code)

    def resume(self, attempt, *options, session=NEW, code=0):
        return self.call("resume", "--session", session, "--attempt", attempt["id"], "--now", DAY2,
                         *options, code=code)

    def test_daily_only_lost_reply_after_reset_preserves_state_and_one_successor(self):
        self.init("--release-source", "none")
        self.call("due", "--now", "2026-12-14T04:00:00-08:00", code=3)
        self.assertEqual(self.call("due", "--now", DAY2)["trigger"],
                         {"daily": "2026-12-14", "release": None})
        attempt = self.attempt()
        self.assertTrue(self.ready(attempt)["ready"])
        self.call("begin", "--session", OLD, "--now", DAY2, code=1)
        self.assertIn("already authorized", self.ready(attempt, code=1))
        self.home(NEW)  # The reset took effect but returned no receipt.
        self.call("abort", "--attempt", attempt["id"], "--session", OLD, "--reason", "lost reply",
                  "--now", "2026-12-14T06:30:00-08:00", code=1)
        self.assertTrue(self.call("due", "--now", "2026-12-14T06:30:00-08:00")["due"])
        self.home(NEW, OTHER)
        self.assertIn("2 open", self.resume(attempt, code=1))
        self.home(NEW)
        self.state_file.write_text(self.saved.replace("message m-1", ""))
        self.assertIn("saved Head state changed", self.resume(attempt, code=1))
        self.state_file.write_text(self.saved)
        done = self.resume(attempt)
        self.assertEqual(done["owner"], NEW)
        self.assertEqual(self.state_file.read_text(), self.saved)
        self.assertEqual(self.resume(attempt), done)
        self.call("due", "--now", "2026-12-14T20:00:00-08:00", code=3)
        self.home(OTHER)
        self.resume(attempt, session=OTHER, code=1)
        self.resume(attempt, code=1)
        self.assertFalse(self.gh_called.exists())

    def test_lost_reply_with_no_reset_holds_until_outgoing_home_is_verified(self):
        self.init()
        attempt = self.attempt()
        self.ready(attempt)
        abort = ("--session", OLD, "--attempt", attempt["id"], "--reason", "incumbent still Home")
        self.call("abort", *abort, "--now", DAY2, code=1)
        later = "2026-12-14T06:30:00-08:00"
        self.home()
        self.call("abort", *abort, "--now", later, code=1)
        self.home(OLD)
        self.assertEqual(self.call("abort", *abort, "--now", later)["owner"], OLD)
        self.assertNotEqual(self.attempt(now=later)["id"], attempt["id"])

    def test_release_trigger_waits_for_install_and_repeat_rechecks_release(self):
        self.release_init()
        newer = ("--published", "0.109.0", "--installed", "0.109.0")
        self.assertIn("waiting for the install", self.call(
            "due", "--now", DAY1, "--published", "0.109.0", "--installed", "0.108.0",
            code=3)["reason"])
        self.assertIn("configured dv@villavicencio-skills install is missing",
                      self.call("due", "--now", DAY1, "--published", "0.109.0", code=2))
        attempt = self.attempt(*newer, "--loaded", "0.108.0", now=DAY1)
        self.assertEqual(attempt["trigger"], {"daily": None, "release": "0.109.0"})
        self.assertIn("waiting for the install", self.ready(
            attempt, "--published", "0.110.0", "--installed", "0.109.0", code=1))
        current = ("--published", "0.110.0", "--installed", "0.110.0")
        self.ready(attempt, *current)
        self.home(NEW)
        self.resume(attempt, "--loaded", "0.109.0", "--published", "0.110.0", code=1)
        loaded = ("--loaded", "0.110.0", "--published", "0.110.0")
        done = self.resume(attempt, *loaded)
        self.assertEqual(done["last"]["pt_date"], "2026-12-13")
        self.assertEqual(self.resume(attempt, *loaded), done)
        self.resume(attempt, "--loaded", "0.110.0", "--published", "0.111.0", code=1)
        self.resume(attempt, "--loaded", "0.110.0", code=1)
        self.assertTrue(self.gh_called.exists())
        self.assertEqual(self.call("status"), done)

    def test_daily_and_release_coalesce_after_install_catches_up(self):
        self.release_init()
        lagging = self.call("due", "--now", DAY2, "--published", "0.109.0",
                            "--installed", "0.108.0", code=3)
        self.assertFalse(lagging["due"])
        current = ("--published", "0.109.0", "--installed", "0.109.0")
        attempt = self.attempt(*current, "--loaded", "0.108.0")
        self.assertEqual(attempt["trigger"], {"daily": "2026-12-14", "release": "0.109.0"})
        self.ready(attempt, *current)
        self.home(NEW)
        self.resume(attempt, "--published", "0.109.0", "--loaded", "0.109.0")
        self.call("due", "--now", DAY2, *current, code=3)

    def test_external_home_can_adopt_unapproved_attempt_after_wake_retirement(self):
        self.init()
        attempt = self.attempt()
        adopt = ("--now", DAY2, "--session", NEW, "--attempt", attempt["id"])
        self.home(NEW)
        self.ready(attempt, code=1)
        self.resume(attempt, code=1)
        before = self.ledger.read_bytes()
        self.call("adopt", *adopt, code=1)  # Missing scheduler response.
        for rows in ([{"id": "wake-1", "name": "renamed wake"}],
                     [{"id": "unrecorded", "name": f"Resume restart {attempt['id']}"}],
                     [{"id": "unidentified"}],
                     [{"id": "repeat", "name": "one"}, {"id": "repeat", "name": "two"}]):
            (self.root / "automations").write_text(
                json.dumps({"ok": True, "result": {"automations": rows}}))
            self.call("adopt", *adopt, code=1)
        (self.root / "automations").write_text('{"ok":true,"result":{"automations":[]}}')
        for homes in ((), (OTHER,), (NEW, OTHER)):
            self.home(*homes)
            self.call("adopt", *adopt, code=1)
        self.home(NEW)
        self.call("adopt", "--session", NEW, "--now", DAY2, "--attempt", "wrong", code=1)
        self.call("adopt", *adopt, "--wake-id", "substitute", code=1)
        self.state_file.write_text("pending work missing")
        self.call("adopt", *adopt, code=1)
        self.state_file.write_text(self.saved)
        self.assertEqual(self.ledger.read_bytes(), before)
        adopted = self.call("adopt", *adopt)
        self.assertEqual(adopted["owner"], NEW)
        self.assertIsNone(adopted["attempt"])
        self.assertIsNone(adopted["last"]["attempt"])
        self.assertEqual(adopted["history"][-1]["event"], "adopt")
        self.assertEqual(self.state_file.read_text(), self.saved)
        self.ready(attempt, session=NEW, code=1)
        self.resume(attempt, code=1)
        self.call("begin", "--session", NEW, "--now", DAY2, code=1)
        self.assertFalse(self.gh_called.exists())

    def test_adopt_checks_wake_name_when_creation_precedes_recording(self):
        self.init()
        attempt = self.call("begin", "--session", OLD, "--now", DAY2)
        self.home(NEW)
        adopt = ("--session", NEW, "--attempt", attempt["id"], "--now", DAY2)
        schedule = self.root / "automations"
        schedule.write_text(json.dumps({"ok": True, "result": {"automations": [
            {"id": "unrecorded", "name": f"Resume restart {attempt['id']}"}
        ]}}))
        self.call("adopt", *adopt, code=1)
        schedule.write_text('{"ok":true,"result":{"automations":[]}}')
        self.assertEqual(self.call("adopt", *adopt)["owner"], NEW)

    def test_adopt_cannot_clear_authorized_attempt(self):
        self.init()
        attempt = self.attempt()
        self.ready(attempt)
        self.home(NEW)
        (self.root / "automations").write_text('{"ok":true,"result":{"automations":[]}}')
        self.call("adopt", "--session", NEW, "--attempt", attempt["id"], "--now", DAY2, code=1)
        self.assertEqual(self.resume(attempt)["last"]["attempt"], attempt["id"])

    def test_adopt_requires_current_published_release_even_on_replay(self):
        self.release_init()
        self.home(NEW)
        adopt = ("--now", DAY2, "--session", NEW, "--loaded", "0.109.0")
        current = ("--published", "0.109.0")
        for replay in (False, True):
            with self.subTest(replay=replay):
                before = self.ledger.read_bytes()
                self.call("adopt", *adopt, "--published", "0.110.0", code=1)
                self.call("adopt", *adopt, "--published", "0.108.0", code=1)
                self.call("adopt", *adopt, code=1)
                self.assertEqual(self.ledger.read_bytes(), before)
                adopted = self.call("adopt", *adopt, *current)
                self.assertEqual(adopted["last"]["release"], "0.109.0")
                self.assertEqual(adopted["last"]["pt_date"], "2026-12-14")
                if replay:
                    self.assertEqual(self.ledger.read_bytes(), before)
        self.assertTrue(self.gh_called.exists())
        self.call("due", "--now", DAY2, *current, code=3)

    def test_stale_successor_recovers_under_new_attempt(self):
        self.release_init()
        installed = ("--published", "0.109.0", "--installed", "0.109.0")
        attempt = self.attempt(*installed, "--loaded", "0.108.0")
        self.ready(attempt, *installed)
        self.home(NEW)
        current = ("--published", "0.110.0", "--installed", "0.110.0")
        recover = ("--attempt", attempt["id"], "--session", NEW, "--loaded", "0.109.0",
                   "--now", DAY2)
        self.home(OTHER)
        self.call("recover", *recover, *current, code=1)
        self.home(NEW)
        replacement = self.call("recover", *recover, *current)
        self.assertNotEqual(replacement["id"], attempt["id"])
        self.call("recover", *recover, *current, code=1)
        self.wake(replacement, NEW)
        self.ready(replacement, *current, session=NEW)
        self.home(THIRD)
        self.resume(attempt, "--loaded", "0.110.0", "--published", "0.110.0", session=THIRD, code=1)
        done = self.resume(replacement, "--loaded", "0.110.0", "--published", "0.110.0",
                           session=THIRD)
        self.assertEqual(done["owner"], THIRD)
        self.assertEqual(self.state_file.read_text(), self.saved)

    def test_ready_requires_same_incumbent_and_unchanged_state(self):
        self.init()
        attempt = self.attempt()
        self.home(NEW)
        self.ready(attempt, code=1)
        self.resume(attempt, code=1)
        self.home(OLD)
        self.state_file.unlink()
        self.ready(attempt, code=1)
        self.assertIsNone(self.call("status")["attempt"]["ready_at"])


if __name__ == "__main__":
    unittest.main()
