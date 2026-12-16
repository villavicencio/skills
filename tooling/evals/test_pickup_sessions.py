#!/usr/bin/env python3
"""Run Pickup's shipped Step 1b in disposable worktrees with a fixture gh.

Run python3 tooling/evals/test_pickup_sessions.py [path/to/SKILL.md].
The optional path lets a mutation check run without editing the shipped skill.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "plugins/dv/skills/pickup/SKILL.md"


def sessions_block(skill):
    section = re.search(r"^### Step 1b\b.*?(?=^#{1,3} |\Z)", skill.read_text(), re.M | re.S)
    if not section:
        raise ValueError("Missing Pickup Step 1b")
    block, = re.findall(r"^```bash\n(.*?)^```$", section.group(), re.M | re.S)
    return block


class PickupSessions(unittest.TestCase):
    def test_sessions(self):
        block = sessions_block(SKILL)
        for shell in ["bash"] + (["zsh"] if shutil.which("zsh") else []):
            with self.subTest(shell=shell), tempfile.TemporaryDirectory() as tmp:
                self.check_sessions(Path(tmp).resolve(), shell, block)

    def check_sessions(self, root, shell, block):
        # Start clean so inherited Git paths, config and shell startup files cannot
        # redirect the fixture to the caller's repository or real gh credentials.
        env = {
            "HOME": str(root), "TMPDIR": str(root),
            "PATH": f"{root}:{os.environ['PATH']}",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file",
            "GIT_CEILING_DIRECTORIES": str(root),
        }
        repo = root / "repo"
        repo.mkdir()

        def git(*args, cwd=repo):
            return subprocess.check_output(
                ["git", *args], cwd=cwd, env=env, text=True, timeout=15
            ).strip()

        git("init", "-q", "-b", "no-pr")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "fixture@example.invalid")
        git("commit", "-qm", "base", "--allow-empty")
        base = git("rev-parse", "HEAD")
        trees = {"no-pr": repo}
        for branch in ("own/session", "merged", "reused", "new"):
            trees[branch] = root / branch.replace("/", "-")
            git("worktree", "add", "-q", "-b", branch, str(trees[branch]))
        git("commit", "-qm", "after merge", "--allow-empty", cwd=trees["reused"])

        store = repo / ".git/handoffs"
        store.mkdir()
        copies = {}
        for branch, tree in trees.items():
            if branch == "new":
                continue
            path = store / (branch.replace("/", "%2F") + ".md")
            copies[branch] = (
                f'---\nbranch: "{branch}"\nhead: "{base}"\nworktree: "{tree}"\n---\n{branch}\n'
            ).encode()
            path.write_bytes(copies[branch])

        # Return gh's queried number and head, or its empty result for no match.
        gh = root / "gh"
        gh.write_text("""#!/bin/sh
echo "$4" >> "$HOME/queries"
[ "$1 $2 $3 $5 $6" = "pr list --head --state merged" ] || exit 1
case "$4" in
  merged) echo "41 $BASE" ;;
  reused) echo "42 $BASE" ;;
  no-pr) echo "null null" ;;
  *) exit 1 ;;
esac
""")
        gh.chmod(0o755)
        result = subprocess.run(
            [shell, "-f", "-c", block] if shell == "zsh" else [shell, "-c", block],
            cwd=trees["own/session"], env=dict(env, BASE=base),
            text=True, capture_output=True, timeout=30,
        )
        out = result.stdout
        self.assertEqual(result.returncode, 0, result.stderr + out)
        self.assertFalse((store / "merged.md").exists(), "merged handoff still live\n" + out)
        archives = list((store / "_done").iterdir())
        self.assertEqual(len(archives), 1)
        self.assertRegex(archives[0].name, r"^merged\.\d{8}T\d{6}Z\.md$")
        self.assertEqual(archives[0].read_bytes(), copies.pop("merged"))
        self.assertEqual(
            {p.name: p.read_bytes() for p in store.glob("*.md")},
            {b.replace("/", "%2F") + ".md": data for b, data in copies.items()},
        )
        self.assertCountEqual((root / "queries").read_text().splitlines(),
                              ["merged", "reused", "no-pr"])
        self.assertNotIn("own/session", out)
        self.assertNotIn("merged @", out)
        self.assertRegex(out, r"reused @ .*PR #42 merged, but the branch has commits since")
        self.assertIn(f"no-pr @ {repo} — handoff", out)
        self.assertIn(f"new @ {trees['new']} — no handoff yet", out)

    def test_preparing_worktrees(self):
        block = sessions_block(SKILL)
        for shell in ["bash"] + (["zsh"] if shutil.which("zsh") else []):
            with self.subTest(shell=shell), tempfile.TemporaryDirectory() as tmp:
                self.check_preparing(Path(tmp).resolve(), shell, block)

    def check_preparing(self, root, shell, block):
        env = {
            "HOME": str(root), "TMPDIR": str(root),
            "PATH": f"{root}:{os.environ['PATH']}",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file",
            "GIT_CEILING_DIRECTORIES": str(root),
        }
        repo = root / "repo"
        repo.mkdir()

        def git(*args, cwd=repo):
            return subprocess.check_output(
                ["git", *args], cwd=cwd, env=env, text=True, timeout=15
            ).strip()

        def run():
            return subprocess.run(
                [shell, "-f", "-c", block] if shell == "zsh" else [shell, "-c", block],
                cwd=repo, env=env, text=True, capture_output=True, timeout=30,
            )

        git("init", "-q", "-b", "main")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "fixture@example.invalid")
        git("commit", "-qm", "base", "--allow-empty")

        def add(name, branch=None, locked=False):
            tree = root / name
            tree.parent.mkdir(parents=True, exist_ok=True)
            if branch:
                git("worktree", "add", "-q", "-b", branch, str(tree))
            else:
                git("worktree", "add", "-q", "--detach", str(tree))
            if locked:
                git("worktree", "lock", str(tree))
            return tree

        preparing = add(".orca-preparing/28111-eacea951", locked=True)
        result = run()
        out = result.stdout
        self.assertEqual(result.returncode, 0, result.stderr + out)
        self.assertIn("(none — this is the only session)", out)
        self.assertNotIn("no handoff yet", out)
        self.assertNotIn(str(preparing), out)

        # Only a path under .orca-preparing that is both locked and detached is skipped.
        unlocked = add(".orca-preparing/28112-unlocked")
        branch = add(".orca-preparing/28113-branch", branch="locked-branch", locked=True)
        outside = add("locked-real", locked=True)
        similar = add(".orca-preparing-backup/28114-similar", branch="similar", locked=True)
        result = run()
        out = result.stdout
        self.assertEqual(result.returncode, 0, result.stderr + out)
        self.assertNotIn("(none — this is the only session)", out)
        self.assertNotIn(str(preparing), out)
        self.assertIn(f" @ {unlocked} — no handoff yet", out)
        self.assertIn(f"locked-branch @ {branch} — no handoff yet", out)
        self.assertIn(f" @ {outside} — no handoff yet", out)
        self.assertIn(f"similar @ {similar} — no handoff yet", out)


if __name__ == "__main__":
    if len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
        SKILL = Path(sys.argv.pop())
    unittest.main()
