#!/usr/bin/env python3
"""Regression tests for the unreleased-fragments folder's placeholder (VIL-1511).

Stdlib only, no network: each test builds a scratch git repo in a temporary
directory. A dv release moves the last fragment out of
`docs/release-notes/unreleased/`, which empties the folder; an open PR that
adds a fragment and then merges main then hits `CONFLICT (file location)` from
git's directory-rename detection. The placeholder (`.gitkeep`) keeps the
folder non-empty so the detection has nothing to rename. The tests reproduce
the conflict without the placeholder and show it gone with it, and show
`read_fragments` never returns an entry for the placeholder.

    python3 tooling/test_unreleased_folder.py
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from release_plugins import read_fragments  # noqa: E402

CONFLICT_LINE = "CONFLICT (file location)"


def git_version() -> tuple[int, int]:
    out = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout
    m = re.search(r"(\d+)\.(\d+)", out)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


NEEDS_MERGE_TREE = unittest.skipUnless(
    git_version() >= (2, 38), "git merge-tree --write-tree needs git 2.38+"
)


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)


def build_scratch_repo(root: Path, *, placeholder: bool) -> None:
    """The VIL-1511 shape in a scratch repo.

    `main` holds the base commit — one fragment in `docs/release-notes/unreleased/`,
    plus the placeholder when `placeholder` — then a release commit that moves
    that last fragment out of the folder, emptying it unless the placeholder is
    there. The `pr` branch branches from the base and adds a second fragment,
    the open fragment PR. `git merge-tree --write-tree main pr` is that PR
    merging main.
    """
    git(root, "init", "-q", "-b", "main", ".")
    git(root, "config", "user.name", "test")
    git(root, "config", "user.email", "test@example.invalid")
    unreleased = root / "docs" / "release-notes" / "unreleased"
    unreleased.mkdir(parents=True)
    (unreleased / "VIL-1.md").write_text("bump: patch\nFirst fragment.\n", encoding="utf-8")
    if placeholder:
        (unreleased / ".gitkeep").touch()
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    git(root, "mv", "docs/release-notes/unreleased/VIL-1.md",
        "docs/release-notes/dv--v1.0.0.md")
    git(root, "commit", "-qm", "Release dv v1.0.0")
    git(root, "checkout", "-q", "-b", "pr", "HEAD~1")
    (unreleased / "VIL-2.md").write_text("bump: patch\nSecond fragment.\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "Add the VIL-2 fragment")


def merge_open_pr_into_main(repo: Path) -> subprocess.CompletedProcess[str]:
    """`git merge-tree --write-tree main pr` with git's default settings."""
    return subprocess.run(
        ["git", "merge-tree", "--write-tree", "main", "pr"],
        cwd=repo, capture_output=True, text=True,
    )


class UnreleasedFolderMergeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    @NEEDS_MERGE_TREE
    def test_without_placeholder_the_open_pr_merge_conflicts(self):
        build_scratch_repo(self.root, placeholder=False)
        result = merge_open_pr_into_main(self.root)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(CONFLICT_LINE, result.stdout + result.stderr)

    @NEEDS_MERGE_TREE
    def test_with_placeholder_the_open_pr_merge_is_clean(self):
        build_scratch_repo(self.root, placeholder=True)
        result = merge_open_pr_into_main(self.root)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn(CONFLICT_LINE, result.stdout + result.stderr)

    def test_read_fragments_returns_no_entry_for_the_placeholder(self):
        unreleased = self.root / "docs" / "release-notes" / "unreleased"
        unreleased.mkdir(parents=True)
        (unreleased / ".gitkeep").touch()
        (unreleased / "VIL-9.md").write_text("bump: patch\nNotes.\n", encoding="utf-8")
        fragments = read_fragments(self.root)
        self.assertEqual([f.name for f in fragments], ["VIL-9.md"])


if __name__ == "__main__":
    unittest.main()
