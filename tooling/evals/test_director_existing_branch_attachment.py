#!/usr/bin/env python3
"""Verify Director Mode's existing-branch attachment guidance (VIL-1544).

Static checks cut step 2d from the shipped SKILL.md and prove that its authorization, exact branch
scope, matching-tip, ownership, link, setup and 2c handoff guards are present and ordered. Controls
remove individual guards and must fail.

Behavioral checks run the shipped attachment and setup blocks in disposable local Git repositories
with a stand-in Orca CLI. They cover a clean attach, an out-of-scope branch, diverged local and
origin tips, a branch already checked out elsewhere, and an existing destination. No network,
real ticket, existing worktree or Manager launch is used.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_MD = REPO_ROOT / "plugins/dv/skills/director-mode/SKILL.md"
ATTACH = "**2d. Attach the ticket's existing branch for a successor.**"
SUCCESSOR = "**2c. Successor launch.**"
PROMPT = "**3. The kickoff prompt.**"
TICKET = "VIL-1544"
BRANCH = "fix/vil-1544-fixture"


def attach_section(text: str) -> str:
    return text.split(ATTACH, 1)[1].split(SUCCESSOR, 1)[0]


def bash_blocks(section: str) -> list[str]:
    return re.findall(r"```bash\n(.*?)```", section, re.S)


def guidance_problems(text: str) -> list[str]:
    """Return missing or misordered safety guidance; an empty list means complete."""
    out: list[str] = []
    if text.count(ATTACH) != 1:
        return [f"step 2d occurs {text.count(ATTACH)} times, not once"]
    if text.count(SUCCESSOR) != 1:
        out.append("the existing 2c anchor is missing or duplicated")
    sec = attach_section(text)
    blocks = bash_blocks(sec)
    if len(blocks) != 2:
        return out + [f"step 2d has {len(blocks)} bash blocks, not two"]
    attach = blocks[0]
    for needle, label in (
        ("the same direct request in\nthis chat that starts 2c", "2d is not limited to 2c's direct request"),
        ("verified Head and owner-approved start routes still run only 2a or 2b",
         "Head or owner-approved routes were broadened"),
        ("mailed or item-relayed ask outside the existing start routes starts nothing",
         "mailed or item-relayed requests were authorized"),
        ("exactly the ticket's id in lowercase (`vil-n`)", "exact ticket-id component rule missing"),
        ("r\"(?:-|$)\"", "the ticket-id match does not stop before a digit or other suffix"),
        ("Before anything is created, run step 1's full **Ticket state** check and its **Ownership** lookup",
         "pre-add ticket or ownership check missing"),
        ("a live Manager\nincluded", "a live Manager is not an explicit pre-add stop"),
        ("exempt no worktree", "the pre-add ownership exemption is too broad"),
        ('r"(?:^|/)"', "the ticket-id match is not anchored to a branch-path component"),
        ('git worktree add "$W" "$B"', "the add does not use the existing branch directly"),
        ('[ "$L" = "$R" ]', "local and origin tips are not compared"),
        ('git worktree list --porcelain', "other checkouts are not inspected"),
        ('[ ! -e "$W" ]', "an existing destination is not refused"),
        ('worktree set --worktree "path:$W" --linear-issue "$T" --json',
         "the Orca ticket link is not written"),
        ('worktree show --worktree "path:$W" --json', "the new worktree link is not read back"),
        ('worktree show --worktree "path:$M" --json', "the main checkout identity is not read"),
        ('plain_setup.py" run --worktree "<the new worktree path>" --timeout 240',
         "current plain setup is not run with the start's cap"),
        ('Only a first line that starts `SETUP: ok` passes', "setup failure does not stop the handoff"),
        ('After setup passes, run 2c from its first two `orca worktree show` reads through\nits checks and launch',
         "the handoff does not run 2c from its first identity checks"),
        ('Every 2c check still runs', "the existing successor checks are not preserved"),
        ('Step 2d never launches a Manager itself', "2d can bypass 2c's launch"),
    ):
        if needle not in sec:
            out.append(label)
    ordered = [
        "git fetch origin",
        'L=$(git rev-parse --verify "refs/heads/$B")',
        'R=$(git rev-parse --verify "refs/remotes/origin/$B")',
        '[ "$L" = "$R" ]',
        "WT=$(git worktree list --porcelain)",
        'git worktree add "$W" "$B"',
        'worktree set --worktree "path:$W" --linear-issue "$T" --json',
        'worktree show --worktree "path:$W" --json',
        'worktree show --worktree "path:$M" --json',
    ]
    positions = [attach.find(x) for x in ordered]
    if -1 in positions or positions != sorted(positions):
        out.append("the attach block's fetch, tip, checkout, add and link guards are misordered")
    if "orca agent launch" in sec:
        out.append("2d contains its own Manager launch")
    if sec.find("**Ownership** lookup") > sec.find('git worktree add "$W" "$B"'):
        out.append("ownership runs after the add")
    if sec.find("worktree show --worktree") > sec.find("plain_setup.py\" run"):
        out.append("setup runs before the link read-back")
    if sec.find("plain_setup.py\" run") > sec.find("After setup passes, run 2c"):
        out.append("2c starts before current setup")
    if SUCCESSOR in text and PROMPT in text:
        successor = text.split(SUCCESSOR, 1)[1].split(PROMPT, 1)[0]
        for needle in (
            "step 1's full\n**Ticket state** check",
            "Ownership lookup",
            "A stand-in closeout",
            "feasibility check",
            "--retry-launch <operationId>",
        ):
            if needle not in successor:
                out.append("existing 2c check lost: " + needle)
    return out


def run(args: list[str], cwd: Path, *, check: bool = True) -> subprocess.CompletedProcess[str]:
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=60)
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
            "tip comparison": ('[ "$L" = "$R" ]', "true"),
            "exact ticket scope": ('r"(?:-|$)"', 'r"(?:-|[0-9]|$)"'),
            "pre-add ownership": ("Before anything is created, run step 1's full **Ticket state** check and its **Ownership** lookup", "Before anything is created, read the ticket"),
            "link read-back": ('"${ORCA_CLI_COMMAND:-orca}" worktree show --worktree "path:$W" --json\n', ""),
            "setup gate": ("Only a first line that starts `SETUP: ok` passes", "Any setup outcome passes"),
            "2c handoff": ("After setup passes, run 2c from its first two `orca worktree show` reads through\nits checks and launch", "After setup passes, launch the Manager"),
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
        (self.repo / "orca.yaml").write_text(
            "scripts:\n  setup: |-\n    printf '%s\\n' \"$ORCA_WORKTREE_PATH\" > setup-ran.txt\n"
        )
        run(["git", "add", "orca.yaml"], self.repo)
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

    def make_branch(self, branch: str = BRANCH) -> None:
        run(["git", "branch", branch], self.repo)
        run(["git", "push", "-u", "origin", branch], self.repo)

    def attachment_script(self, branch: str = BRANCH, dest: Path | None = None) -> str:
        return (self.blocks[0]
                .replace("VIL-N", TICKET)
                .replace("<the exact existing branch>", branch)
                .replace("<the new worktree path>", str(dest or self.dest))
                .replace("<this main checkout>", str(self.repo)))

    def run_attachment(self, branch: str = BRANCH, dest: Path | None = None) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env.update(ORCA_CLI_COMMAND=str(self.orca), FAKE_ORCA_LOG=str(self.log))
        return subprocess.run(["bash", "-c", self.attachment_script(branch, dest)], cwd=self.repo,
                              env=env, capture_output=True, text=True, timeout=90)

    def assert_not_attached(self, p: subprocess.CompletedProcess[str], reason: str) -> None:
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn(reason, p.stdout + p.stderr)
        self.assertFalse(self.dest.exists())
        self.assertFalse(self.log.exists())

    def test_clean_attach_and_current_setup(self) -> None:
        self.make_branch()
        before = set(run(["git", "branch", "--format=%(refname:short)"], self.repo).stdout.splitlines())
        p = self.run_attachment()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(run(["git", "branch", "--show-current"], self.dest).stdout.strip(), BRANCH)
        local = run(["git", "rev-parse", BRANCH], self.repo).stdout.strip()
        remote = run(["git", "rev-parse", "origin/" + BRANCH], self.repo).stdout.strip()
        attached = run(["git", "rev-parse", "HEAD"], self.dest).stdout.strip()
        self.assertEqual(local, remote)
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
        self.assertEqual(replies[1]["result"]["worktree"]["repoId"],
                         replies[2]["result"]["worktree"]["repoId"])

        setup = (self.blocks[1]
                 .replace("<this skill's directory>", str(SKILL_MD.parent))
                 .replace("<the new worktree path>", str(self.dest)))
        s = subprocess.run(["bash", "-c", setup], cwd=self.repo, capture_output=True, text=True,
                           timeout=90)
        self.assertEqual(s.returncode, 0, s.stdout + s.stderr)
        self.assertTrue(s.stdout.splitlines()[0].startswith("SETUP: ok"), s.stdout)
        self.assertEqual((self.dest / "setup-ran.txt").read_text().strip(), str(self.dest))
        self.assertFalse((self.repo / "setup-ran.txt").exists())

    def test_out_of_scope_ticket_branch_is_refused(self) -> None:
        branch = "fix/vil-15440-fixture"
        self.make_branch(branch)
        self.assert_not_attached(self.run_attachment(branch), "branch scope")

    def test_diverged_origin_tip_is_refused(self) -> None:
        self.make_branch()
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
        self.assertTrue(self.dest.is_dir())
        self.assertEqual(list(self.dest.iterdir()), [])
        self.assertFalse(self.log.exists())


if __name__ == "__main__":
    unittest.main()
