#!/usr/bin/env python3
"""Verify Director Mode's existing-branch attachment guidance (VIL-1544).

Static checks cut steps 2d and 2c from the shipped SKILL.md and prove authorization, exact branch
scope, live-origin, ownership, link, current-setup, pending-recovery and launch guards. Mutation
controls remove individual guards and must fail.

Behavioral checks execute the shipped blocks in disposable local Git repositories with a fake Orca
CLI and an allowlisted environment. They cover clean attachment and setup, valid branch forms,
missing and advanced live refs, occupied branches and destinations, old or missing setup, and a
failed setup followed by a setup-only retry. No network, real ticket, existing ticket workspace or
Manager launch is used.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_MD = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO_ROOT / "plugins/dv/skills/director-mode/SKILL.md"
ATTACH = "**2d. Attach the ticket's existing branch for a successor.**"
SUCCESSOR = "**2c. Successor launch.**"
PROMPT = "**3. The kickoff prompt.**"
TICKET = "VIL-1544"
BRANCH = "fix/vil-1544-fixture"


def attach_section(text: str) -> str:
    return text.split(ATTACH, 1)[1].split(SUCCESSOR, 1)[0]


def successor_section(text: str) -> str:
    return text.split(SUCCESSOR, 1)[1].split(PROMPT, 1)[0]


def bash_blocks(section: str) -> list[str]:
    return re.findall(r"```bash\n(.*?)```", section, re.S)


def guidance_problems(text: str) -> list[str]:
    out: list[str] = []
    if text.count(ATTACH) != 1:
        return [f"step 2d occurs {text.count(ATTACH)} times, not once"]
    sec = attach_section(text)
    blocks = bash_blocks(sec)
    if len(blocks) != 2:
        return out + [f"step 2d has {len(blocks)} bash blocks, not two"]
    attach, setup = blocks
    for needle, label in (
        ("the same direct request in\nthis chat that starts 2c", "2d is not limited to 2c's direct request"),
        ("verified Head and owner-approved start routes still run only 2a or 2b", "start routes broadened"),
        ("mailed or item-relayed ask outside the existing start routes starts nothing", "relayed request authorized"),
        ("component.lower() == ticket or component.lower().startswith(ticket + \"-\")", "exact component matcher missing"),
        ("Before anything is created, run step 1's full **Ticket state** check and its **Ownership** lookup", "pre-add eligibility missing"),
        ("a live Manager\nincluded", "live Manager is not a pre-add stop"),
        ("exempt no worktree", "pre-add exemption too broad"),
        ('git worktree add "$W" "$B"', "existing-branch add missing"),
        ('git ls-remote origin "refs/heads/$B"', "exact live origin read missing"),
        ('rows = os.environ["LS_REMOTE"].splitlines()', "live origin output is not read"),
        ('if len(rows) != 1', "missing or ambiguous live origin ref is not refused"),
        ('[ "$L" = "$R" ]', "local and live origin tips are not compared"),
        ('git worktree list --porcelain', "other checkouts not inspected"),
        ('[ ! -e "$W" ]', "existing destination not refused"),
        ('"dv-setup"', "pending setup directory missing"),
        ('"attach.json"', "pending setup record missing"),
        ('ATTACH: setup pending', "pending state is not recorded"),
        ('worktree set --worktree "path:$W" --linear-issue "$T" --json', "ticket link not written"),
        ('worktree show --worktree "path:$W" --json', "ticket link not read back"),
        ('worktree show --worktree "path:$M" --json', "main identity not read"),
        ('all three Orca replies have `"ok":true`', "Orca success not verified"),
        ('result.worktree.path', "linked path not verified"),
        ('linkedLinearIssue', "linked ticket not verified"),
        ('same non-empty `repoId`', "repository identity not verified"),
        ('attached orca.yaml differs from current main', "current setup content not enforced"),
        ('.worktreeinclude', "local setup inputs not restored"),
        ('check-ignore', "included input ignore rule not checked"),
        ('"run", "--worktree", w, "--timeout", "240"', "current setup does not use the start cap"),
        ('result.json', "saved setup result not read"),
        ('expected_hash', "current script hash not checked"),
        ('saved.get("scriptSha256") == expected_hash', "saved script hash not compared"),
        ('saved.get("timeoutSeconds") == 240', "saved setup timeout not checked"),
        ('if not valid', "invalid setup result not rejected"),
        ('plain.write_json_atomic(marker', "verified setup proof not retained"),
        ('ATTACH: setup complete', "verified setup success marker missing"),
        ('never 2b\'s\n`plain_setup.py resume`', "launching resume is not excluded"),
        ('After setup passes, run 2c from its first two', "complete 2c handoff missing"),
        ('never launches a Manager itself', "2d can bypass 2c"),
    ):
        if needle not in sec:
            out.append(label)
    ordered = [
        'L=$(git rev-parse --verify "refs/heads/$B")',
        'LS=$(git ls-remote origin "refs/heads/$B")',
        '[ "$L" = "$R" ]',
        'WT=$(git worktree list --porcelain)',
        'git worktree add "$W" "$B"',
        '"attach.json"',
        'worktree set --worktree "path:$W" --linear-issue "$T" --json',
        'worktree show --worktree "path:$W" --json',
        'worktree show --worktree "path:$M" --json',
    ]
    positions = [attach.find(x) for x in ordered]
    if -1 in positions or positions != sorted(positions):
        out.append("live-ref, checkout, add, pending-record and link guards are misordered")
    if "refs/remotes/origin" in attach or "git fetch origin" in attach:
        out.append("cached origin ref is still authoritative")
    setup_ordered = [
        'with open(marker, encoding="utf-8")',
        'attached orca.yaml differs from current main',
        'inputs(True)',
        '"run", "--worktree", w, "--timeout", "240"',
        'with open(os.path.join(rdir, "result.json")',
        'if not valid',
        'plain.write_json_atomic(marker',
        'ATTACH: setup complete',
    ]
    positions = [setup.find(x) for x in setup_ordered]
    if -1 in positions or positions != sorted(positions):
        out.append("pending, current-input, run, result-validation and proof steps are misordered")
    if "orca agent launch" in sec:
        out.append("2d contains its own Manager launch")
    successor = successor_section(text)
    for needle, label in (
        ("step 1's full\n**Ticket state** check", "2c full ticket check lost"),
        ("A stand-in closeout", "2c stand-in closeout lost"),
        ("Ownership lookup", "2c ownership lost"),
        ("dv-setup/attach.json", "2c ignores pending attachment"),
        ("never launch while it remains", "pending attachment can launch"),
        ("run 2d's setup-only block", "2c does not require setup-only recovery"),
        ("Never use 2b's\nlaunching `plain_setup.py resume`", "2c permits a launching recovery"),
        ("Then rerun the full Ticket state check, Ownership lookup and no-session scan", "post-retry checks missing"),
        ("same block in `verify` mode", "successor proof missing"),
        ("absence of a session and the 2d attachment proof check", "lost-reply proof missing"),
        ("--retry-launch <operationId>", "original-operation retry protection lost"),
    ):
        if needle not in successor:
            out.append(label)
    if successor.find("dv-setup/attach.json") > successor.find("With those checks passed, run step 1's feasibility check"):
        out.append("pending setup is checked only after feasibility")
    return out


def fixture_env(home: Path) -> dict[str, str]:
    """Keep Git, hooks, signing and caller paths out of disposable repositories."""
    return {
        "HOME": str(home),
        "TMPDIR": str(home),
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "LC_ALL": "C",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_ALLOW_PROTOCOL": "file",
        "GIT_CEILING_DIRECTORIES": str(home),
        "GIT_CONFIG_COUNT": "2",
        "GIT_CONFIG_KEY_0": "commit.gpgsign",
        "GIT_CONFIG_VALUE_0": "false",
        "GIT_CONFIG_KEY_1": "core.hooksPath",
        "GIT_CONFIG_VALUE_1": str(home / "no-hooks"),
    }


def run(args: list[str], cwd: Path, *, check: bool = True,
        extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = fixture_env(cwd)
    if extra_env:
        env.update(extra_env)
    p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=60)
    if check and p.returncode:
        raise AssertionError(f"{args!r} failed ({p.returncode})\nstdout: {p.stdout}\nstderr: {p.stderr}")
    return p


class ExistingBranchGuidance(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SKILL_MD.read_text()

    def test_shipped_guidance_is_complete(self) -> None:
        self.assertEqual(guidance_problems(self.text), [])

    def test_done_means_has_exactly_one_2d_heading(self) -> None:
        self.assertEqual(len(re.findall(r"^\*\*2d\. ", self.text, re.M)), 1)

    def test_controls_are_load_bearing(self) -> None:
        controls = {
            "live origin": ('LS=$(git ls-remote origin "refs/heads/$B")', 'LS=$(git rev-parse --verify "refs/remotes/origin/$B")'),
            "tip comparison": ('[ "$L" = "$R" ]', "true"),
            "exact ticket scope": ('component.lower() == ticket or component.lower().startswith(ticket + "-")', 'ticket in b'),
            "pre-add ownership": ("Before anything is created, run step 1's full **Ticket state** check and its **Ownership** lookup", "Before anything is created, read the ticket"),
            "link verification": ("all three Orca replies have `\"ok\":true`", "the Orca replies are available"),
            "pending record": ('ATTACH: setup pending', 'ATTACH: setup optional'),
            "current setup": ('attached orca.yaml differs from current main', 'attached orca.yaml is used'),
            "result hash": ('saved.get("scriptSha256") == expected_hash', 'saved.get("scriptSha256") is not None'),
            "retry gate": ('never launch while it remains', 'launch after reading it'),
        }
        for name, (old, new) in controls.items():
            with self.subTest(control=name):
                self.assertIn(old, self.text)
                self.assertTrue(guidance_problems(self.text.replace(old, new, 1)), name)


class DisposableAttachmentFixtures(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="director-attach-")
        self.root = Path(self.tmp.name).resolve()
        self.remote = self.root / "remote.git"
        self.repo = self.root / "main checkout"
        self.dest = self.root / "attached worktree"
        self.log = self.root / "orca.jsonl"
        self.orca = self.root / "orca"
        run(["git", "init", "--bare", str(self.remote)], self.root)
        run(["git", "init", "-b", "main", str(self.repo)], self.root)
        run(["git", "config", "user.name", "Fixture"], self.repo)
        run(["git", "config", "user.email", "fixture@example.invalid"], self.repo)
        self.write_setup(
            "    test -f fixture-local.txt\n"
            "    printf '%s\\n' \"$ORCA_WORKTREE_PATH\" > setup-ran.txt\n"
        )
        (self.repo / ".gitignore").write_text("fixture-local.txt\nretry-ok.txt\n")
        (self.repo / ".worktreeinclude").write_text("fixture-local.txt\n")
        (self.repo / "fixture-local.txt").write_text("disposable local input\n")
        run(["git", "add", "orca.yaml", ".gitignore", ".worktreeinclude"], self.repo)
        run(["git", "commit", "-m", "fixture"], self.repo)
        run(["git", "remote", "add", "origin", str(self.remote)], self.repo)
        run(["git", "push", "-u", "origin", "main"], self.repo)
        self.orca.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "with open(os.environ['FAKE_ORCA_LOG'], 'a') as f:\n"
            "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
            "args = sys.argv[1:]\n"
            "path = args[args.index('--worktree') + 1].split(':', 1)[1]\n"
            "ticket = os.environ.get('FAKE_ORCA_TICKET', 'VIL-1544')\n"
            "print(json.dumps({'ok': True, 'result': {'worktree': {\n"
            "    'path': path, 'repoId': 'disposable-repo', 'linkedLinearIssue': ticket}}}))\n"
        )
        self.orca.chmod(0o755)
        self.blocks = bash_blocks(attach_section(SKILL_MD.read_text()))
        self.assertEqual(len(self.blocks), 2)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_setup(self, body: str) -> None:
        (self.repo / "orca.yaml").write_text("scripts:\n  setup: |-\n" + body)

    def make_branch(self, branch: str = BRANCH) -> None:
        run(["git", "branch", branch], self.repo)
        run(["git", "push", "-u", "origin", branch], self.repo)

    def marker(self, worktree: Path | None = None) -> Path:
        worktree = worktree or self.dest
        gd = run(["git", "rev-parse", "--absolute-git-dir"], worktree).stdout.strip()
        return Path(gd) / "dv-setup" / "attach.json"

    def attachment_script(self, branch: str = BRANCH, dest: Path | None = None) -> str:
        return (self.blocks[0]
                .replace("VIL-N", TICKET)
                .replace("<the exact existing branch>", branch)
                .replace("<the new worktree path>", str(dest or self.dest))
                .replace("<this main checkout>", str(self.repo)))

    def run_attachment(self, branch: str = BRANCH, dest: Path | None = None) -> subprocess.CompletedProcess[str]:
        return run(["bash", "-c", self.attachment_script(branch, dest)], self.repo, check=False,
                   extra_env={"ORCA_CLI_COMMAND": str(self.orca), "FAKE_ORCA_LOG": str(self.log)})

    def run_setup(self, branch: str = BRANCH, dest: Path | None = None, *, mode: str = "prepare") -> subprocess.CompletedProcess[str]:
        dest = dest or self.dest
        tip = run(["git", "rev-parse", branch], self.repo).stdout.strip()
        script = (self.blocks[1]
                  .replace("VIL-N", TICKET)
                  .replace("<the exact existing branch>", branch)
                  .replace("<the new worktree path>", str(dest))
                  .replace("<this main checkout>", str(self.repo))
                  .replace("<prepare or verify>", mode)
                  .replace("<the matching local and origin tip>", tip)
                  .replace("<this skill's directory>/scripts/plain_setup.py",
                           str(SKILL_MD.parent / "scripts" / "plain_setup.py")))
        return run(["bash", "-c", script], self.repo, check=False)

    def assert_not_attached(self, p: subprocess.CompletedProcess[str], reason: str) -> None:
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn(reason, p.stdout + p.stderr)
        self.assertFalse(self.dest.exists())
        self.assertFalse(self.log.exists())

    def assert_clean_attachment(self, branch: str = BRANCH) -> None:
        before = set(run(["git", "branch", "--format=%(refname:short)"], self.repo).stdout.splitlines())
        p = self.run_attachment(branch)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue(self.marker().is_file())
        local = run(["git", "rev-parse", branch], self.repo).stdout.strip()
        live = run(["git", "ls-remote", "origin", "refs/heads/" + branch], self.repo).stdout.split("\t")[0]
        attached = run(["git", "rev-parse", "HEAD"], self.dest).stdout.strip()
        self.assertEqual(local, live)
        self.assertEqual(attached, local)
        after = set(run(["git", "branch", "--format=%(refname:short)"], self.repo).stdout.splitlines())
        self.assertEqual(after, before, "the attachment created a branch")
        calls = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual([call[:2] for call in calls],
                         [["worktree", "set"], ["worktree", "show"], ["worktree", "show"]])
        replies = [json.loads(line) for line in p.stdout.splitlines() if line.startswith("{")]
        self.assertEqual(len(replies), 3)
        self.assertTrue(all(reply["ok"] for reply in replies))
        self.assertEqual(replies[1]["result"]["worktree"]["linkedLinearIssue"], TICKET)
        self.assertEqual(replies[1]["result"]["worktree"]["repoId"], replies[2]["result"]["worktree"]["repoId"])

    def assert_setup_passes(self, branch: str = BRANCH) -> None:
        s = self.run_setup(branch)
        self.assertEqual(s.returncode, 0, s.stdout + s.stderr)
        self.assertIn("ATTACH: setup complete", s.stdout)
        self.assertIn("resultSha256", json.loads(self.marker().read_text()))
        result = self.marker().with_name("result.json")
        before = result.read_bytes()
        verified = self.run_setup(branch, mode="verify")
        self.assertEqual(verified.returncode, 0, verified.stdout + verified.stderr)
        self.assertEqual(result.read_bytes(), before)
        self.assertEqual((self.dest / "fixture-local.txt").read_text(), "disposable local input\n")
        self.assertEqual((self.dest / "setup-ran.txt").read_text().strip(), str(self.dest))
        self.assertFalse((self.repo / "setup-ran.txt").exists())

    def test_clean_attach_current_inputs_and_verified_setup(self) -> None:
        self.make_branch()
        self.assert_clean_attachment()
        self.assert_setup_passes()

    def test_exact_ticket_component_followed_by_slash(self) -> None:
        branch = "fix/vil-1544/resume"
        self.make_branch(branch)
        self.assert_clean_attachment(branch)
        self.assert_setup_passes(branch)

    def test_valid_punctuation_in_ticket_suffix(self) -> None:
        branch = "fix/vil-1544-c++"
        self.make_branch(branch)
        self.assert_clean_attachment(branch)
        self.assert_setup_passes(branch)

    def test_out_of_scope_ticket_branch_is_refused(self) -> None:
        branch = "fix/vil-15440-fixture"
        self.make_branch(branch)
        self.assert_not_attached(self.run_attachment(branch), "branch scope")

    def test_diverged_live_tip_with_restricted_fetch_refspec_is_refused(self) -> None:
        self.make_branch()
        run(["git", "config", "remote.origin.fetch", "+refs/heads/main:refs/remotes/origin/main"], self.repo)
        other = self.root / "other"
        run(["git", "clone", str(self.remote), str(other)], self.root)
        run(["git", "checkout", BRANCH], other)
        run(["git", "config", "user.name", "Other fixture"], other)
        run(["git", "config", "user.email", "other@example.invalid"], other)
        (other / "remote-change.txt").write_text("remote moved\n")
        run(["git", "add", "remote-change.txt"], other)
        run(["git", "commit", "-m", "move remote"], other)
        run(["git", "push", "origin", BRANCH], other)
        self.assert_not_attached(self.run_attachment(), "tips:")

    def test_deleted_origin_branch_with_stale_tracking_ref_is_refused(self) -> None:
        self.make_branch()
        tip = run(["git", "rev-parse", BRANCH], self.repo).stdout.strip()
        run(["git", "push", "origin", "--delete", BRANCH], self.repo)
        run(["git", "update-ref", "refs/remotes/origin/" + BRANCH, tip], self.repo)
        self.assertTrue(run(["git", "rev-parse", "--verify", "refs/remotes/origin/" + BRANCH], self.repo).stdout.strip())
        self.assert_not_attached(self.run_attachment(), "live origin branch")

    def test_branch_checked_out_elsewhere_is_refused(self) -> None:
        self.make_branch()
        occupied = self.root / "occupied"
        run(["git", "worktree", "add", str(occupied), BRANCH], self.repo)
        self.assert_not_attached(self.run_attachment(), "branch checked out")
        self.assertTrue(occupied.exists())

    def test_existing_destination_is_refused(self) -> None:
        self.make_branch()
        self.dest.mkdir()
        p = self.run_attachment()
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("destination exists", p.stdout + p.stderr)
        self.assertEqual(list(self.dest.iterdir()), [])
        self.assertFalse(self.log.exists())

    def test_old_branch_with_different_setup_is_held_pending(self) -> None:
        self.make_branch()
        self.write_setup("    printf '%s\\n' 'current setup changed' > changed-setup.txt\n")
        run(["git", "add", "orca.yaml"], self.repo)
        run(["git", "commit", "-m", "change current setup"], self.repo)
        run(["git", "push", "origin", "main"], self.repo)
        self.assert_clean_attachment()
        s = self.run_setup()
        self.assertNotEqual(s.returncode, 0, s.stdout + s.stderr)
        self.assertIn("attached orca.yaml differs from current main", s.stdout + s.stderr)
        self.assertTrue(self.marker().is_file())
        self.assertFalse((self.dest / "setup-ran.txt").exists())
        self.assertFalse((self.dest / "changed-setup.txt").exists())

    def test_old_branch_without_current_setup_is_held_pending(self) -> None:
        self.make_branch()
        other = self.root / "old clone"
        run(["git", "clone", str(self.remote), str(other)], self.root)
        run(["git", "checkout", BRANCH], other)
        run(["git", "config", "user.name", "Old fixture"], other)
        run(["git", "config", "user.email", "old@example.invalid"], other)
        run(["git", "rm", "orca.yaml"], other)
        run(["git", "commit", "-m", "remove old setup"], other)
        run(["git", "push", "origin", BRANCH], other)
        run(["git", "fetch", "origin", "+refs/heads/" + BRANCH + ":refs/heads/" + BRANCH], self.repo)
        self.assert_clean_attachment()
        s = self.run_setup()
        self.assertNotEqual(s.returncode, 0, s.stdout + s.stderr)
        self.assertIn("attached orca.yaml differs from current main", s.stdout + s.stderr)
        self.assertTrue(self.marker().is_file())
        self.assertFalse((self.dest / "setup-ran.txt").exists())

    def test_failed_setup_stays_pending_and_setup_only_retry_records_proof(self) -> None:
        self.write_setup(
            "    if [ ! -f retry-ok.txt ]; then\n"
            "      printf 'retry\\n' > retry-ok.txt\n"
            "      exit 1\n"
            "    fi\n"
            "    test -f fixture-local.txt\n"
            "    printf '%s\\n' \"$ORCA_WORKTREE_PATH\" > setup-ran.txt\n"
        )
        run(["git", "add", "orca.yaml"], self.repo)
        run(["git", "commit", "-m", "fail setup once"], self.repo)
        run(["git", "push", "origin", "main"], self.repo)
        self.make_branch()
        self.assert_clean_attachment()
        first = self.run_setup()
        self.assertNotEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertIn("SETUP: FAILED", first.stdout)
        self.assertTrue(self.marker().is_file())
        self.assertFalse((self.dest / "setup-ran.txt").exists())
        self.assert_setup_passes()

    def test_stale_main_stops_before_running_setup(self) -> None:
        self.make_branch()
        self.assert_clean_attachment()
        run(["git", "commit", "--allow-empty", "-m", "unpublished main"], self.repo)
        self.assertIn("main checkout is not current", self.run_setup().stdout)
        self.assertFalse((self.dest / "setup-ran.txt").exists())

    def test_included_input_cannot_follow_a_link_outside_the_checkout(self) -> None:
        self.make_branch()
        self.assert_clean_attachment()
        outside = self.root / "outside"
        (self.dest / "fixture-local.txt").symlink_to(outside)
        self.assertIn("symbolic link", self.run_setup().stdout)
        self.assertFalse(outside.exists())
        self.assertFalse((self.dest / "setup-ran.txt").exists())

    def test_successor_rechecks_result_inputs_and_live_ref(self) -> None:
        self.make_branch()
        self.assert_clean_attachment()
        self.assertNotEqual(self.run_setup(mode="verify").returncode, 0)
        self.assert_setup_passes()
        result = self.marker().with_name("result.json")
        original = result.read_bytes()
        for key, value in (("note", "nothing to run: no orca.yaml"), ("scriptSha256", None), ("attempt", 99)):
            with self.subTest(key=key):
                result.write_text(json.dumps(dict(json.loads(original), **{key: value})))
                self.assertNotEqual(self.run_setup(mode="verify").returncode, 0)
        result.write_bytes(original)
        local = self.dest / "fixture-local.txt"
        local.unlink()
        self.assertNotEqual(self.run_setup(mode="verify").returncode, 0)
        self.assertFalse(local.exists())
        local.write_bytes((self.repo / local.name).read_bytes())
        run(["git", "push", "origin", "--delete", BRANCH], self.repo)
        self.assertIn("live origin branch changed", self.run_setup(mode="verify").stdout)
        self.assertEqual(result.read_bytes(), original)

    def test_setup_requires_the_pending_record(self) -> None:
        self.make_branch()
        self.assert_clean_attachment()
        self.marker().unlink()
        s = self.run_setup()
        self.assertNotEqual(s.returncode, 0, s.stdout + s.stderr)
        self.assertIn("pending record can't be read", s.stdout + s.stderr)
        self.assertFalse((self.dest / "setup-ran.txt").exists())


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
