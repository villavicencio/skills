#!/usr/bin/env python3
"""Runs dv:closeout's Step 4 blocks and dv:director-mode's handoff check on an inherited
HANDOFF.md (VIL-1276, VIL-1335).

In a repo that tracks HANDOFF.md, `/handoff` commits it only on the default branch, so every new
worktree checks out the default branch's copy, which names the default branch and the main
checkout. Closeout's Step 4 used to refuse any HANDOFF.md that did not name this branch and
worktree, so a finished worktree that only inherited that file was kept forever. Step 4 now
leaves such a file in place when it proves the default branch had it, and the Director's
recheck makes the same proof on its own reads. Since VIL-1335 the proof accepts the file's mode
and bytes at any commit on the first-parent line of the tip origin names for its default branch,
not only at that tip, so a newer HANDOFF.md the home session committed after the worktree
branched no longer keeps it. These checks run the fenced bash blocks the skills ship (closeout's
read-only block and archive block, the first two blocks under "### Step 4", and the first block
after director-mode's "**The handoff check.**"), never a copy, against a scratch origin, main
checkout and linked worktree made here, the worktree's ticket work merged into main and pushed:

  1. pass: the inherited file is the same regular file, mode 100644, with the same bytes in the
     worktree, the index, HEAD and main at origin's tip. Step 4 prints `left in place:`, naming
     the root commit that had the file and origin's tip, leaves the file, its mode and the index
     untouched, moves the branch's own handoff from the store into _done exactly once and ends
     `archive complete`; a rerun archives nothing more and ends the same way; the handoff check
     passes on it
  2. the same proof with no branch handoff in the store: Step 4 ends `(no handoff for this
     session — nothing to archive)` and makes no _done copy, on the first run and a rerun
  3. a worktree's own branch-named HANDOFF.md (a tracked file `/handoff` rewrote, with and
     without its store copy) still archives normally, once, and the handoff check passes on the
     archived copy, not on the inherited proof
  4. keep: an unstaged change, a staged change, bytes main's first-parent line never had at
     HANDOFF.md (bytes only this branch committed; bytes only a side branch merged into main had,
     its merge taking other bytes; the same bytes on main only at mode 100755, or only as a
     symlink; bytes main had only below this repository's shallow boundary), main's tip on origin
     not fetched here, the owner-execute bit, a conflicted index, a skip-worktree flag, no index
     entry, an origin that cannot be read, origin making a branch whose history never had the file
     its default while main keeps it (with origin/HEAD here stale, still naming main, and with no
     origin/HEAD here), a detached HEAD on origin, and a failed ls-files, hash-object, ls-remote,
     rev-list or diff-tree, a failed ls-tree of the commit found, or an ls-tree there that gives
     another file, each end both Step 4 blocks in ARCHIVE INCOMPLETE with the reason and leave the
     file untouched, and the handoff check prints `HANDOFF: KEEP:` with the same reason on the
     same tree; a symlink in the worktree is refused by Step 4 before anything moves, and the
     handoff check keeps the worktree
  5. the other checks still apply: an untracked file elsewhere still stops Step 4 with
     `uncommitted changes` and moves nothing, and a symlinked _done still fails both
  6. drift after closeout: after Step 4 and the handoff check both passed, a change to the file,
     the index or its mode, a symlink in its place, origin's tip moving past what is fetched here,
     an origin that can no longer be read, or origin making a branch whose history never had the
     file its default (origin/HEAD here still naming main) makes the handoff check KEEP and a
     Step 4 rerun ARCHIVE INCOMPLETE; an unrelated commit on main, or main's copy changed or
     removed, fetched, keeps the proof, and the check's pass line names the commit that had the
     file and the new tip it read itself
  7. no HANDOFF.md in the worktree passes the handoff check
  8. the function every block runs, dv_inherited_handoff, is the same text in closeout's two
     Step 4 blocks and in the handoff check, and the recheck's other bullets are still there
  9. no run leaves a file behind in TMPDIR
 10. the proof follows the default branch origin names, not the local origin/HEAD: with
     origin/HEAD here naming a branch whose history never had HANDOFF.md, or with no origin/HEAD
     here, while origin's default is main, which keeps the file, Step 4's archive block and the
     handoff check pass and name main
 11. pass after main moved on (VIL-1335): with the branch merged, main committing a newer
     HANDOFF.md, removing it, making it a symlink or mode 100755, or changing it and then going
     back to these bytes, and bytes main got in a merge from a side branch, each make both Step 4
     blocks end with a success line (with no handoff of this session's, and with one in the store,
     found, archived, then archive complete) and the handoff check pass; each names the newest
     commit on main's first-parent line that left the file (the root commit, the commit going
     back, the merge, never the side branch's own commit)

The blocks run under bash, and under zsh when it is installed. A git shim makes one chosen
subcommand fail (or, for ls-tree, give another answer, sparing the read of HEAD) for the
failed-read cases. Every repo is made in a temp dir created and removed here.

Stdlib only, no network.

    python3 tooling/evals/test_closeout_inherited_handoff.py [closeout SKILL.md [director-mode SKILL.md]]

Exits non-zero on any failure. The optional paths let you prove the test is load-bearing: point
it at the pre-change SKILL.md files and it fails.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

REPO_ROOT = Path(__file__).resolve().parents[2]
CLOSEOUT_MD = REPO_ROOT / "plugins" / "dv" / "skills" / "closeout" / "SKILL.md"
DIRECTOR_MD = REPO_ROOT / "plugins" / "dv" / "skills" / "director-mode" / "SKILL.md"
BRANCH = "fix/vil-1-inherited"
SLUG = "fix%2Fvil-1-inherited"
TS_NAME = re.compile(r"^" + re.escape(SLUG) + r"\.\d{8}T\d{6}Z(-\d+)?\.md$")

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    if not ok:
        failures.append(name + (f"\n     {detail}" if detail else ""))


def bash_block_after(md: str, starts: Callable[[str], bool], what: str,
                     stop_at_heading: bool, skip_marker: str | None = None) -> str:
    """The first ```bash block after the first line for which starts() holds, passing over a
    block whose first line starts with skip_marker (closeout's Step 4 read-only block)."""
    lines = md.splitlines()
    start = next((i for i, l in enumerate(lines) if starts(l)), None)
    if start is None:
        raise SystemExit(f"FAILED: no {what} in SKILL.md")
    body: list[str] = []
    inside = False
    indent = ""
    for line in lines[start + 1:]:
        if stop_at_heading and not inside and re.match(r"^#{2,4} ", line):
            break
        m = re.match(r"^(\s*)```(\w*)\s*$", line)
        if not inside and m and m.group(2) == "bash":
            inside, indent = True, m.group(1)
            continue
        if inside and m and not m.group(2):
            if skip_marker and body and body[0].startswith(skip_marker):
                inside, body = False, []
                continue
            return "\n".join(body) + "\n"
        if inside:
            body.append(line[len(indent):] if line.startswith(indent) else line)
    raise SystemExit(f"FAILED: no closed ```bash block after {what}")


def function_text(block: str, name: str) -> str | None:
    """The function definition `name() {` ... `}` in a block, dedented."""
    lines = block.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip() == f"{name}() {{"), None)
    if start is None:
        return None
    indent = lines[start][: len(lines[start]) - len(lines[start].lstrip())]
    out = []
    for line in lines[start:]:
        out.append(line[len(indent):] if line.startswith(indent) else line)
        if line == indent + "}":
            return "\n".join(out)
    return None


def git(env: dict[str, str], cwd: Path, *args: str, inp: str | None = None) -> str:
    p = subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True,
                       text=True, input=inp)
    return p.stdout


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def front(branch: str, worktree: Path, body: str) -> str:
    return (f"---\ncreated_at: 2026-11-27T10:00:00Z\nbranch: {branch}\nhead: 0000000\n"
            f"worktree: {worktree}\n---\n\n# HANDOFF\n\n{body}\n")


class Fx:
    """A scratch origin, main checkout and linked worktree whose ticket work merged into main."""

    def __init__(self, root: Path, path_env: str, build: bool = True) -> None:
        """Build the repos at root, or (build=False) take a copy already there."""
        self.root = root
        self.home = root / "home"
        self.env = {"PATH": path_env, "HOME": str(self.home), "LC_ALL": "C",
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t",
                    "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
                    "GIT_COMMITTER_EMAIL": "t@example.invalid", "TMPDIR": str(root / "tmp"),
                    "REAL_GIT": shutil.which("git") or "git"}
        self.origin = root / "origin.git"
        self.main = root / "main"
        self.wt = root / "wt"
        self.store = self.main / ".git" / "handoffs"
        self.done = self.store / "_done"
        self.inherited = front("main", self.main, "The main checkout's own handoff.")
        self.own = front(BRANCH, self.wt, "This session's own handoff.")
        if not build:
            return
        root.mkdir()
        self.home.mkdir()
        (root / "tmp").mkdir()
        e = self.env
        git(e, root, "init", "-q", "--bare", str(self.origin))
        git(e, self.origin, "symbolic-ref", "HEAD", "refs/heads/main")
        self.main.mkdir()
        git(e, self.main, "init", "-q")
        git(e, self.main, "symbolic-ref", "HEAD", "refs/heads/main")
        git(e, self.main, "remote", "add", "origin", str(self.origin))
        write(self.main / "README", "scratch\n")
        write(self.main / "HANDOFF.md", self.inherited)
        git(e, self.main, "add", "README", "HANDOFF.md")
        git(e, self.main, "commit", "-q", "-m", "init with a tracked HANDOFF.md")
        git(e, self.main, "push", "-q", "-u", "origin", "main")
        git(e, self.main, "remote", "set-head", "origin", "main")
        git(e, self.main, "worktree", "add", "-q", "-b", BRANCH, str(self.wt), "origin/main")
        write(self.wt / "work.txt", "the ticket's work\n")
        git(e, self.wt, "add", "work.txt")
        git(e, self.wt, "commit", "-q", "-m", "the ticket's work")
        # The PR merges: a squash commit on main, pushed, fetched in the worktree.
        git(e, self.main, "merge", "-q", "--squash", BRANCH)
        git(e, self.main, "commit", "-q", "-m", "the ticket's work (#1)")
        git(e, self.main, "push", "-q", "origin", "main")
        git(e, self.wt, "fetch", "-q", "origin")
        write(self.store / f"{SLUG}.md", self.own)

    def run(self, shell: str, block: str, cwd: Path, path_env: str | None = None,
            extra: dict[str, str] | None = None) -> tuple[int, str, str]:
        env = dict(self.env)
        if path_env:
            env["PATH"] = path_env
        env.update(extra or {})
        p = subprocess.run([shell, "-c", block], cwd=cwd, env=env, capture_output=True,
                           text=True, timeout=120)
        return p.returncode, p.stdout, p.stderr

    def done_files(self) -> list[str]:
        if not self.done.is_dir():
            return []
        return sorted(p.name for p in self.done.iterdir() if p.name.startswith(SLUG + "."))

    def wt_state(self) -> tuple[bytes | None, int | None, str]:
        h = self.wt / "HANDOFF.md"
        data = h.read_bytes() if h.is_file() and not h.is_symlink() else None
        mode = stat.S_IMODE(os.lstat(h).st_mode) if os.path.lexists(h) else None
        return data, mode, git(self.env, self.wt, "ls-files", "-s", "-v", "--", "HANDOFF.md")

    def other_clone_push(self, change: Callable[[Path], None], msg: str) -> None:
        """Push a commit to origin's main from a separate clone (its objects are not here)."""
        other = self.root / "other"
        if not other.exists():
            git(self.env, self.root, "clone", "-q", str(self.origin), str(other))
        else:
            git(self.env, other, "pull", "-q", "origin", "main")
        change(other)
        git(self.env, other, "add", "-A")
        git(self.env, other, "commit", "-q", "-m", msg)
        git(self.env, other, "push", "-q", "origin", "main")

    def main_push(self, change: Callable[[Path], None], msg: str) -> None:
        """Commit on main in the main checkout, push it and fetch it in the worktree."""
        change(self.main)
        git(self.env, self.main, "add", "-A")
        git(self.env, self.main, "commit", "-q", "-m", msg)
        git(self.env, self.main, "push", "-q", "origin", "main")
        git(self.env, self.wt, "fetch", "-q", "origin")

    def orphan_push(self, branch: str, msg: str) -> None:
        """Push a new branch with no history of its own and no HANDOFF.md, made in a separate
        clone, and fetch it in the worktree."""
        other = self.root / f"other-{branch}"
        git(self.env, self.root, "clone", "-q", str(self.origin), str(other))
        git(self.env, other, "checkout", "-q", "--orphan", branch)
        git(self.env, other, "rm", "-q", "-f", "HANDOFF.md")
        git(self.env, other, "commit", "-q", "-m", msg)
        git(self.env, other, "push", "-q", "origin", branch)
        git(self.env, self.wt, "fetch", "-q", "origin")

    def wt_commit(self, content: str) -> None:
        """Commit a HANDOFF.md with these bytes, mode 100644, on the worktree's branch only."""
        write(self.wt / "HANDOFF.md", content)
        git(self.env, self.wt, "add", "HANDOFF.md")
        git(self.env, self.wt, "commit", "-q", "-m", "a HANDOFF.md on this branch")

    def origin_head(self) -> str:
        """What the local origin/HEAD names here, or "" when there is none."""
        p = subprocess.run(["git", "symbolic-ref", "-q", "refs/remotes/origin/HEAD"],
                           cwd=self.wt, env=self.env, capture_output=True, text=True)
        return p.stdout.strip() if p.returncode == 0 else ""


def root_commit(fx: Fx) -> str:
    return git(fx.env, fx.wt, "rev-list", "--max-parents=0", "refs/remotes/origin/main").strip()


def origin_main(fx: Fx) -> str:
    return git(fx.env, fx.wt, "rev-parse", "refs/remotes/origin/main").strip()


def had_at(commit: str, tip: str, branch: str = "main") -> str:
    """How a pass names the commit that had the file and origin's tip (VIL-1335)."""
    return f"was HANDOFF.md at {commit}, on the first-parent line of {branch} at origin's tip {tip}"


def last(stdout: str) -> str:
    lines = [l for l in stdout.splitlines() if l.strip()]
    return lines[-1] if lines else ""


def detail(rc: int, out: str, err: str) -> str:
    return f"rc={rc} stdout={out!r} stderr={err!r}"


# Mutations of the worktree or main. Each takes the fixture.
def edit_unstaged(fx: Fx) -> None:
    with open(fx.wt / "HANDOFF.md", "a") as f:
        f.write("edited in the worktree\n")


def edit_staged(fx: Fx) -> None:
    edit_unstaged(fx)
    git(fx.env, fx.wt, "add", "HANDOFF.md")


def main_deletes(fx: Fx) -> None:
    fx.main_push(lambda d: (d / "HANDOFF.md").unlink(), "drop HANDOFF.md")


def main_changes(fx: Fx) -> None:
    fx.main_push(lambda d: write(d / "HANDOFF.md", fx.inherited + "a newer main handoff\n"),
                 "a newer HANDOFF.md")


def main_symlink(fx: Fx) -> None:
    def change(d: Path) -> None:
        (d / "HANDOFF.md").unlink()
        (d / "HANDOFF.md").symlink_to("README")
    fx.main_push(change, "HANDOFF.md becomes a symlink")


def main_exec(fx: Fx) -> None:
    def change(d: Path) -> None:
        git(fx.env, d, "update-index", "--chmod=+x", "HANDOFF.md")
        os.chmod(d / "HANDOFF.md", 0o755)
    fx.main_push(change, "HANDOFF.md becomes executable")


def main_restores(fx: Fx) -> None:
    main_changes(fx)
    fx.main_push(lambda d: write(d / "HANDOFF.md", fx.inherited), "back to the earlier HANDOFF.md")


SIDE_DRAFT = "a side branch's draft, which its merge does not keep\n"
SIDE_FINAL = "a side branch's final text, which its merge brings\n"


def side_merge(fx: Fx) -> None:
    """A side branch commits two HANDOFF.md versions and merges into main with a merge commit
    (its first parent main's tip, its second the side branch), which takes the second version:
    the merge is TREESAME to its second parent at HANDOFF.md, which is what could send a walk
    with history simplification onto the side branch."""
    e, d = fx.env, fx.main
    git(e, d, "checkout", "-q", "-b", "side")
    for text in (SIDE_DRAFT, SIDE_FINAL):
        write(d / "HANDOFF.md", fx.inherited + text)
        git(e, d, "commit", "-q", "-am", "side: " + text.strip())
    git(e, d, "checkout", "-q", "main")
    git(e, d, "merge", "-q", "--no-ff", "-m", "merge side", "side")
    git(e, d, "push", "-q", "origin", "main")
    git(e, fx.wt, "fetch", "-q", "origin")
    check("fixture: main's tip is a merge whose HANDOFF.md is the side branch's final text",
          git(e, fx.wt, "rev-list", "--parents", "-n", "1", "refs/remotes/origin/main").count(" ") == 2
          and git(e, fx.wt, "show", "refs/remotes/origin/main:HANDOFF.md") == fx.inherited + SIDE_FINAL)


def side_only(fx: Fx) -> None:
    side_merge(fx)
    fx.wt_commit(fx.inherited + SIDE_DRAFT)


def side_merged(fx: Fx) -> None:
    side_merge(fx)
    fx.wt_commit(fx.inherited + SIDE_FINAL)


def branch_only(fx: Fx) -> None:
    fx.wt_commit(fx.inherited + "a line only this branch committed\n")


def main_only_exec(fx: Fx) -> None:
    text = fx.inherited + "on main only at mode 100755\n"
    fx.wt_commit(text)

    def change(d: Path) -> None:
        write(d / "HANDOFF.md", text)
        os.chmod(d / "HANDOFF.md", 0o755)
    fx.main_push(change, "the same bytes, mode 100755")
    check("fixture: main has these bytes at mode 100755", git(fx.env, fx.wt, "ls-tree",
          "refs/remotes/origin/main", "--", "HANDOFF.md").startswith("100755 blob "
          + git(fx.env, fx.wt, "rev-parse", "HEAD:HANDOFF.md").strip()))


def main_only_symlink(fx: Fx) -> None:
    fx.wt_commit("README")   # the bytes of a symlink to README

    def change(d: Path) -> None:
        (d / "HANDOFF.md").unlink()
        (d / "HANDOFF.md").symlink_to("README")
    fx.main_push(change, "HANDOFF.md becomes a symlink with the same bytes")
    check("fixture: main has these bytes as a symlink", git(fx.env, fx.wt, "ls-tree",
          "refs/remotes/origin/main", "--", "HANDOFF.md").startswith("120000 blob "
          + git(fx.env, fx.wt, "rev-parse", "HEAD:HANDOFF.md").strip()))


def shallow(fx: Fx) -> None:
    """main moves on to a newer HANDOFF.md, and this repository keeps only main's tip."""
    main_changes(fx)
    git(fx.env, fx.wt, "fetch", "-q", "--depth=1", "origin")
    check("fixture: this repository is shallow", git(fx.env, fx.wt, "rev-parse",
          "--is-shallow-repository").strip() == "true")


def origin_unfetched(fx: Fx) -> None:
    fx.other_clone_push(lambda d: write(d / "later.txt", "later\n"), "a later commit")


def wt_symlink(fx: Fx) -> None:
    copy = fx.root / "outside-HANDOFF.md"
    copy.write_text(fx.inherited)
    (fx.wt / "HANDOFF.md").unlink()
    (fx.wt / "HANDOFF.md").symlink_to(copy)


def wt_exec(fx: Fx) -> None:
    os.chmod(fx.wt / "HANDOFF.md", 0o755)


def conflicted(fx: Fx) -> None:
    blob = git(fx.env, fx.wt, "rev-parse", "HEAD:HANDOFF.md").strip()
    other = git(fx.env, fx.wt, "hash-object", "-w", "--stdin", inp="their side\n").strip()
    zero = "0" * len(blob)
    git(fx.env, fx.wt, "update-index", "--index-info",
        inp=(f"0 {zero}\tHANDOFF.md\n100644 {blob} 1\tHANDOFF.md\n"
             f"100644 {blob} 2\tHANDOFF.md\n100644 {other} 3\tHANDOFF.md\n"))


def skip_worktree(fx: Fx) -> None:
    git(fx.env, fx.wt, "update-index", "--skip-worktree", "HANDOFF.md")


def untracked(fx: Fx) -> None:
    git(fx.env, fx.wt, "rm", "-q", "--cached", "HANDOFF.md")


def origin_unreadable(fx: Fx) -> None:
    git(fx.env, fx.wt, "remote", "set-url", "origin", str(fx.root / "no-such-origin.git"))


def own_handoff_with_store(fx: Fx) -> None:
    write(fx.wt / "HANDOFF.md", fx.own)   # what /handoff writes, and mirrors to the store


def own_handoff_only(fx: Fx) -> None:
    (fx.store / f"{SLUG}.md").unlink()
    write(fx.wt / "HANDOFF.md", fx.own)


def unrelated_main_commit(fx: Fx) -> None:
    fx.main_push(lambda d: write(d / "unrelated.txt", "x\n"), "an unrelated commit")


def default_moves_stale(fx: Fx) -> None:
    """Origin makes trunk, whose history never had HANDOFF.md, its default; main there still keeps
    the file, and origin/HEAD here still names origin/main (a fetch does not update it)."""
    fx.orphan_push("trunk", "trunk, with no HANDOFF.md in its history")
    git(fx.env, fx.origin, "symbolic-ref", "HEAD", "refs/heads/trunk")
    git(fx.env, fx.wt, "fetch", "-q", "origin")
    check("fixture: origin/HEAD here is stale, still naming origin/main",
          fx.origin_head() == "refs/remotes/origin/main", fx.origin_head())


def default_moves_absent(fx: Fx) -> None:
    """As default_moves_stale, with no origin/HEAD here; the local main still exists."""
    default_moves_stale(fx)
    git(fx.env, fx.wt, "remote", "set-head", "origin", "-d")
    check("fixture: there is no origin/HEAD here", fx.origin_head() == "", fx.origin_head())
    check("fixture: the local main is still there", git(fx.env, fx.wt, "rev-parse", "-q",
          "--verify", "refs/heads/main").strip() != "")


def origin_head_detached(fx: Fx) -> None:
    tip = git(fx.env, fx.origin, "rev-parse", "refs/heads/main").strip()
    git(fx.env, fx.origin, "update-ref", "--no-deref", "HEAD", tip)


def local_head_names_other(fx: Fx) -> None:
    """origin/HEAD here names old, a branch on origin whose history never had HANDOFF.md; origin's
    default stays main."""
    fx.orphan_push("old", "old, with no HANDOFF.md in its history")
    git(fx.env, fx.wt, "remote", "set-head", "origin", "old")
    check("fixture: origin/HEAD here names origin/old",
          fx.origin_head() == "refs/remotes/origin/old", fx.origin_head())


def local_head_absent(fx: Fx) -> None:
    git(fx.env, fx.wt, "remote", "set-head", "origin", "-d")
    check("fixture: there is no origin/HEAD here", fx.origin_head() == "", fx.origin_head())


Mut = Callable[[Fx], None]

ASK_FAILED = "asking origin for its default branch and that branch's tip failed"
NOT_ON_LINE = ("as far back as this repository holds that line, had this file (mode 100644, blob ")
NOT_PROVEN = ("does not name this branch and worktree, and it is not proven to be an inherited file "
              "the default branch had: ")
FAKE_ENTRY = "100644 blob " + "0" * 40 + "\tHANDOFF.md"

# name, mutation, the reason every block gives, shim settings (FAIL_GIT_SUB and friends) or None
KEEP_CASES: list[tuple[str, Mut, str, dict[str, str] | None]] = [
    ("unstaged change", edit_unstaged, "its bytes differ from the index entry (an unstaged change)", None),
    ("staged change", edit_staged, "the index entry differs from HEAD's (a staged change)", None),
    ("bytes only this branch committed", branch_only, NOT_ON_LINE, None),
    ("bytes only a side branch merged into main had", side_only, NOT_ON_LINE, None),
    ("the same bytes on main only at mode 100755", main_only_exec, NOT_ON_LINE, None),
    ("the same bytes on main only as a symlink", main_only_symlink, NOT_ON_LINE, None),
    ("bytes main had only below this repository's shallow boundary", shallow, NOT_ON_LINE, None),
    ("origin's tip not fetched", origin_unfetched, "is not in this repository yet", None),
    ("executable in the worktree", wt_exec, "its owner-execute bit is set", None),
    ("conflicted index", conflicted, "the index has more than one entry for it", None),
    ("skip-worktree flag", skip_worktree, "carries the tag S, not H", None),
    ("no index entry", untracked, "the index has no entry for it", None),
    ("origin unreadable", origin_unreadable, ASK_FAILED, None),
    ("origin's default moved, origin/HEAD here stale", default_moves_stale,
     "trunk at origin's tip", None),
    ("origin's default moved, no origin/HEAD here", default_moves_absent,
     "trunk at origin's tip", None),
    ("origin's HEAD detached", origin_head_detached,
     "origin's answer does not name one default branch with one tip", None),
    ("failed ls-files", lambda fx: None, "reading the index failed", {"FAIL_GIT_SUB": "ls-files"}),
    ("failed hash-object", lambda fx: None, "hashing it failed", {"FAIL_GIT_SUB": "hash-object"}),
    ("failed ls-remote", lambda fx: None, ASK_FAILED, {"FAIL_GIT_SUB": "ls-remote"}),
    ("failed rev-list", lambda fx: None, "that changed HANDOFF.md failed (git rev-list)",
     {"FAIL_GIT_SUB": "rev-list"}),
    ("failed diff-tree", lambda fx: None, "each of those commits left failed (git diff-tree)",
     {"FAIL_GIT_SUB": "diff-tree"}),
    ("failed ls-tree of the commit found", lambda fx: None, "reading the tree of ",
     {"FAIL_GIT_SUB": "ls-tree", "FAIL_GIT_SPARE": "HEAD"}),
    ("ls-tree of the commit found gives another file", lambda fx: None,
     "found on the first-parent line of main, does not hold this file",
     {"FAIL_GIT_SUB": "ls-tree", "FAIL_GIT_SPARE": "HEAD", "FAKE_GIT_OUT": FAKE_ENTRY}),
]

# name, mutation, the commit the pass must name (read after the mutation)
PASS_CASES: list[tuple[str, Mut, Callable[[Fx], str]]] = [
    ("main commits a newer HANDOFF.md after the worktree branched", main_changes, root_commit),
    ("main removes HANDOFF.md after the worktree branched", main_deletes, root_commit),
    ("main makes HANDOFF.md a symlink later", main_symlink, root_commit),
    ("main makes HANDOFF.md mode 100755 later", main_exec, root_commit),
    ("main changes HANDOFF.md, then goes back to these bytes", main_restores, origin_main),
    ("these bytes came to main in a merge from a side branch", side_merged, origin_main),
]

DRIFT_CASES: list[tuple[str, Mut, str]] = [
    ("file edited after closeout", edit_unstaged, "an unstaged change"),
    ("file staged after closeout", edit_staged, "a staged change"),
    ("mode changed after closeout", wt_exec, "owner-execute bit"),
    ("replaced by a symlink after closeout", wt_symlink, "symlink"),
    ("origin moved past what is fetched", origin_unfetched, "is not in this repository yet"),
    ("origin unreadable after closeout", origin_unreadable, ASK_FAILED),
    ("origin's default moved after closeout", default_moves_stale, "trunk at origin's tip"),
]

# Drift after closeout that keeps the proof: main moves on, and the pass names the root commit.
DRIFT_PASS: list[tuple[str, Mut]] = [
    ("an unrelated commit on main", unrelated_main_commit),
    ("main's copy changed after closeout", main_changes),
    ("main's copy removed after closeout", main_deletes),
]


def scenarios(shell: str, ro: str, step4: str, recheck_tpl: str, base_path: str,
              shim_path: str, root: Path, template: Path) -> None:
    tag = f"[{shell}]"

    def fresh(branch_handoff: bool = True) -> tuple[Fx, str]:
        """A copy of the template at the path it was built at, so its absolute paths hold."""
        shutil.rmtree(root, ignore_errors=True)
        shutil.copytree(template, root, symlinks=True)
        fx = Fx(root, base_path, build=False)
        if not branch_handoff:
            (fx.store / f"{SLUG}.md").unlink()
            fx.store.rmdir()
        return fx, recheck_tpl.replace("<worktree path>", str(fx.wt))

    def tmp_clean(fx: Fx, name: str) -> None:
        left = sorted(x.name for x in (fx.root / "tmp").iterdir())
        check(f"{tag} {name}: 9. nothing is left in TMPDIR", not left, f"left: {left}")

    def step(fx: Fx, path_env: str | None = None, extra: dict[str, str] | None = None):
        return fx.run(shell, step4, fx.wt, path_env, extra)

    def ro_step(fx: Fx, path_env: str | None = None, extra: dict[str, str] | None = None):
        return fx.run(shell, ro, fx.wt, path_env, extra)

    def recheck(fx: Fx, block: str, path_env: str | None = None,
                extra: dict[str, str] | None = None):
        return fx.run(shell, block, fx.main, path_env, extra)

    # 1. The passing case, with the branch's own handoff in the store.
    fx, rb = fresh()
    before = fx.wt_state()
    rc, out, err = step(fx)
    d = detail(rc, out, err)
    want_last = f"archive complete: this session's handoff is in {fx.store}/_done"
    check(f"{tag} 1. Step 4 ends archive complete", last(out) == want_last, d)
    check(f"{tag} 1. Step 4 says the inherited HANDOFF.md is left in place",
          f"left in place: {fx.wt}/HANDOFF.md names another branch or worktree, and it is "
          "inherited: the same file (mode 100644, blob " in out, d)
    check(f"{tag} 1. the left-in-place line names the root commit that had the file, and the tip",
          had_at(root_commit(fx), origin_main(fx)) in out, d)
    check(f"{tag} 1. the inherited file, its mode and its index entry are untouched",
          fx.wt_state() == before, f"{before!r} -> {fx.wt_state()!r}")
    done = fx.done_files()
    check(f"{tag} 1. exactly one archived copy, named as Step 4 names it",
          len(done) == 1 and all(TS_NAME.match(n) for n in done), f"{done} {d}")
    check(f"{tag} 1. the archived copy is the branch's own handoff",
          len(done) == 1 and (fx.done / done[0]).read_text() == fx.own, d)
    check(f"{tag} 1. the store's slot is cleared", not (fx.store / f"{SLUG}.md").exists(), d)
    check(f"{tag} 1. the worktree is still clean", git(fx.env, fx.wt, "status",
          "--porcelain") == "", git(fx.env, fx.wt, "status", "--porcelain"))
    rc, out, err = step(fx)
    d = detail(rc, out, err)
    check(f"{tag} 1. a rerun ends archive complete", last(out) == want_last, d)
    check(f"{tag} 1. a rerun moves nothing",
          not any(l.startswith("archived") for l in out.splitlines()), d)
    check(f"{tag} 1. a rerun leaves exactly one archived copy", fx.done_files() == done,
          f"{fx.done_files()} {d}")
    check(f"{tag} 1. a rerun leaves the file in place again", "left in place: " in out, d)
    check(f"{tag} 1. the inherited file is still untouched", fx.wt_state() == before)
    rc, out, err = recheck(fx, rb)
    check(f"{tag} 1. the handoff check passes on its own proof",
          last(out).startswith("HANDOFF: pass: no archived copy matches it, and it is "
                               "inherited: the same file (mode 100644, blob "),
          detail(rc, out, err))
    tmp_clean(fx, "1")

    # 2. The same proof with no branch handoff anywhere.
    fx, rb = fresh(branch_handoff=False)
    before = fx.wt_state()
    for run in ("first run", "rerun"):
        rc, out, err = step(fx)
        d = detail(rc, out, err)
        check(f"{tag} 2 ({run}). Step 4 reports there is no handoff to archive",
              last(out) == "(no handoff for this session — nothing to archive)", d)
        check(f"{tag} 2 ({run}). Step 4 says the inherited file is left in place",
              "left in place: " in out, d)
        check(f"{tag} 2 ({run}). no archived copy is made", fx.done_files() == [], d)
        check(f"{tag} 2 ({run}). the inherited file is untouched", fx.wt_state() == before)
    rc, out, err = recheck(fx, rb)
    check(f"{tag} 2. the handoff check passes", last(out).startswith("HANDOFF: pass: no "
          "archived copy matches it, and it is inherited:"), detail(rc, out, err))
    tmp_clean(fx, "2")

    # 3. A worktree's own branch-named HANDOFF.md still archives normally.
    for name, mut, line in (("with its store copy", own_handoff_with_store, "archived: "),
                            ("with no store copy", own_handoff_only,
                             "archived a copy of HANDOFF.md: ")):
        fx, rb = fresh()
        mut(fx)
        for run in ("first run", "rerun"):
            rc, out, err = step(fx)
            d = detail(rc, out, err)
            check(f"{tag} 3 {name} ({run}). Step 4 ends archive complete",
                  last(out).startswith("archive complete: "), d)
            check(f"{tag} 3 {name} ({run}). nothing is left in place as inherited",
                  "left in place" not in out, d)
            if run == "first run":
                check(f"{tag} 3 {name}. Step 4 archives it", line in out, d)
            done = fx.done_files()
            check(f"{tag} 3 {name} ({run}). exactly one archived copy, the session's own",
                  len(done) == 1 and (fx.done / done[0]).read_text() == fx.own,
                  f"{done} {d}")
        rc, out, err = recheck(fx, rb)
        check(f"{tag} 3 {name}. the handoff check passes on the archived copy",
              last(out).startswith(f"HANDOFF: pass: byte-identical to the archived copy "
                                   f"{fx.done}/{SLUG}."), detail(rc, out, err))
        tmp_clean(fx, f"3 {name}")

    # 4. Every unproven case keeps the worktree, in both blocks, with the reason.
    for name, mut, reason, shim in KEEP_CASES:
        fx, rb = fresh()
        mut(fx)
        path_env = shim_path if shim else None
        extra = shim
        before = fx.wt_state()
        rc, out, err = recheck(fx, rb, path_env, extra)
        d = detail(rc, out, err)
        check(f"{tag} 4 {name}. the handoff check keeps the worktree, with the reason",
              last(out).startswith("HANDOFF: KEEP: no archived copy in ") and reason in last(out), d)
        for which, run in (("the read-only block", ro_step), ("the archive block", step)):
            rc, out, err = run(fx, path_env, extra)
            d = detail(rc, out, err)
            check(f"{tag} 4 {name}. {which} ends ARCHIVE INCOMPLETE with the reason",
                  last(out).startswith("!! ARCHIVE INCOMPLETE: ") and NOT_PROVEN in last(out)
                  and reason in last(out), d)
            check(f"{tag} 4 {name}. {which} leaves nothing in place", "left in place" not in out, d)
        check(f"{tag} 4 {name}. the worktree's HANDOFF.md is untouched",
              fx.wt_state() == before, f"{before!r} -> {fx.wt_state()!r}")
        tmp_clean(fx, f"4 {name}")

    # 4. A symlink in the worktree stops Step 4 before anything moves.
    fx, rb = fresh()
    wt_symlink(fx)
    rc, out, err = step(fx)
    d = detail(rc, out, err)
    check(f"{tag} 4 symlink. Step 4 refuses it before anything moves",
          last(out).startswith("!! ARCHIVE INCOMPLETE: ") and "HANDOFF.md is a symlink" in out
          and "nothing archived" in last(out), d)
    check(f"{tag} 4 symlink. the store's handoff stays", (fx.store / f"{SLUG}.md").exists(), d)
    rc, out, err = recheck(fx, rb)
    check(f"{tag} 4 symlink. the handoff check keeps the worktree",
          last(out).startswith("HANDOFF: KEEP: ") and "symlink" in last(out),
          detail(rc, out, err))
    tmp_clean(fx, "4 symlink")

    # 5. The other checks still apply.
    fx, rb = fresh()
    write(fx.wt / "stray.txt", "not committed\n")
    rc, out, err = step(fx)
    d = detail(rc, out, err)
    check(f"{tag} 5. an untracked file still stops Step 4",
          last(out) == "!! uncommitted changes — not safe to delete, nothing archived", d)
    check(f"{tag} 5. and nothing moves", (fx.store / f"{SLUG}.md").exists()
          and fx.done_files() == [], d)
    tmp_clean(fx, "5 untracked")
    fx, rb = fresh()
    elsewhere = fx.root / "elsewhere"
    elsewhere.mkdir()
    fx.done.symlink_to(elsewhere)
    rc, out, err = step(fx)
    d = detail(rc, out, err)
    check(f"{tag} 5. a symlinked _done still stops Step 4",
          last(out).startswith("!! ARCHIVE INCOMPLETE: ") and "_done is a symlink" in out, d)
    check(f"{tag} 5. and nothing moves into it", not list(elsewhere.iterdir()), d)
    rc, out, err = recheck(fx, rb)
    check(f"{tag} 5. a symlinked _done keeps the worktree in the handoff check",
          last(out).startswith("HANDOFF: KEEP: ") and "is a symlink" in last(out),
          detail(rc, out, err))
    tmp_clean(fx, "5 symlinked _done")

    # 6. Drift between closeout and the recheck.
    for name, mut, reason in DRIFT_CASES:
        fx, rb = fresh()
        rc, out, err = step(fx)
        check(f"{tag} 6 {name}. closeout passed first", last(out).startswith(
            "archive complete: ") and "left in place: " in out, detail(rc, out, err))
        rc, out, err = recheck(fx, rb)
        check(f"{tag} 6 {name}. the handoff check passed first",
              last(out).startswith("HANDOFF: pass: "), detail(rc, out, err))
        mut(fx)
        rc, out, err = recheck(fx, rb)
        check(f"{tag} 6 {name}. the handoff check now keeps the worktree, with the reason",
              last(out).startswith("HANDOFF: KEEP: ") and reason in last(out),
              detail(rc, out, err))
        rc, out, err = step(fx)
        check(f"{tag} 6 {name}. a Step 4 rerun is not confirmed",
              last(out).startswith("!! ARCHIVE INCOMPLETE: ") and reason in out,
              detail(rc, out, err))
        tmp_clean(fx, f"6 {name}")
    for name, mut in DRIFT_PASS:
        fx, rb = fresh()
        step(fx)
        rc, out, err = recheck(fx, rb)
        first = last(out)
        mut(fx)
        tip, root_c = origin_main(fx), root_commit(fx)
        rc, out, err = recheck(fx, rb)
        check(f"{tag} 6 {name}. the handoff check still passes, naming the root commit and the "
              "tip it read itself", last(out).startswith("HANDOFF: pass: ")
              and last(out).endswith(had_at(root_c, tip)) and last(out) != first,
              f"{first!r} -> {detail(rc, out, err)}")
        rc, out, err = step(fx)
        check(f"{tag} 6 {name}. a Step 4 rerun still ends archive complete, naming the root commit",
              last(out).startswith("archive complete: ") and had_at(root_c, tip) in out,
              detail(rc, out, err))
        tmp_clean(fx, f"6 {name}")

    # 7. No HANDOFF.md in the worktree.
    fx, rb = fresh()
    (fx.wt / "HANDOFF.md").unlink()
    rc, out, err = recheck(fx, rb)
    check(f"{tag} 7. no HANDOFF.md passes the handoff check",
          last(out) == "HANDOFF: pass: the worktree has no HANDOFF.md", detail(rc, out, err))
    tmp_clean(fx, "7")

    # 10. The proof follows the default branch origin names, not the local origin/HEAD.
    for name, mut in (("origin/HEAD here names a branch without the file", local_head_names_other),
                      ("no origin/HEAD here", local_head_absent)):
        fx, rb = fresh()
        mut(fx)
        tip = git(fx.env, fx.wt, "rev-parse", "refs/remotes/origin/main").strip()
        rc, out, err = step(fx)
        d = detail(rc, out, err)
        check(f"{tag} 10 {name}. Step 4 ends archive complete",
              last(out) == f"archive complete: this session's handoff is in {fx.store}/_done", d)
        check(f"{tag} 10 {name}. Step 4 leaves the file in place, naming origin's default",
              "left in place: " in out and had_at(root_commit(fx), tip) in out, d)
        rc, out, err = recheck(fx, rb)
        check(f"{tag} 10 {name}. the handoff check passes, naming origin's default",
              last(out).startswith("HANDOFF: pass: ")
              and last(out).endswith(had_at(root_commit(fx), tip)), detail(rc, out, err))
        tmp_clean(fx, f"10 {name}")

    # 11. Main moved on after the worktree branched (VIL-1335): every block passes, naming the
    # newest commit on main's first-parent line that left the file.
    no_handoff = "(no handoff for this session — nothing to archive)"
    for name, mut, want_commit in PASS_CASES:
        fx, rb = fresh(branch_handoff=False)
        mut(fx)
        named = had_at(want_commit(fx), origin_main(fx))
        before = fx.wt_state()
        for which, run in (("the read-only block", ro_step), ("the archive block", step)):
            rc, out, err = run(fx)
            d = detail(rc, out, err)
            check(f"{tag} 11 {name}. {which} ends with a success line", last(out) == no_handoff, d)
            check(f"{tag} 11 {name}. {which} leaves the file in place, naming the commit",
                  f"left in place: {fx.wt}/HANDOFF.md names another branch or worktree, and it is "
                  "inherited: " in out and named in out, d)
        check(f"{tag} 11 {name}. no archived copy is made", fx.done_files() == [])
        check(f"{tag} 11 {name}. the inherited file is untouched", fx.wt_state() == before)
        rc, out, err = recheck(fx, rb)
        check(f"{tag} 11 {name}. the handoff check passes, naming the commit",
              last(out).startswith("HANDOFF: pass: no archived copy matches it, and it is "
                                   "inherited: ") and last(out).endswith(named),
              detail(rc, out, err))
        tmp_clean(fx, f"11 {name}")
        # With this session's handoff in the store: found, archived, then archive complete.
        fx, rb = fresh()
        mut(fx)
        named = had_at(want_commit(fx), origin_main(fx))
        rc, out, err = ro_step(fx)
        d = detail(rc, out, err)
        check(f"{tag} 11 {name} (store handoff). the read-only block finds only the store's handoff",
              last(out) == f"handoff found, not archived yet: {fx.store}/{SLUG}.md — run Step 4's "
              "archive block next" and named in out, d)
        rc, out, err = step(fx)
        d = detail(rc, out, err)
        complete = f"archive complete: this session's handoff is in {fx.store}/_done"
        check(f"{tag} 11 {name} (store handoff). the archive block ends archive complete",
              last(out) == complete and named in out, d)
        rc, out, err = ro_step(fx)
        check(f"{tag} 11 {name} (store handoff). the read-only block run again ends archive "
              "complete", last(out) == complete and named in out, detail(rc, out, err))
        tmp_clean(fx, f"11 {name} (store handoff)")


GIT_SHIM = """#!/bin/sh
# Fails the git subcommand named in FAIL_GIT_SUB, or prints FAKE_GIT_OUT for it instead, except
# when one of its arguments is FAIL_GIT_SPARE; runs every other one with the real git.
sub=""; skip=""
for a in "$@"; do
  if [ -n "$skip" ]; then skip=""; continue; fi
  case "$a" in -C|-c) skip=1 ;; -*) ;; *) sub=$a; break ;; esac
done
if [ -n "$FAIL_GIT_SUB" ] && [ "$sub" = "$FAIL_GIT_SUB" ]; then
  if [ -n "$FAIL_GIT_SPARE" ]; then
    for a in "$@"; do [ "$a" = "$FAIL_GIT_SPARE" ] && exec "$REAL_GIT" "$@"; done
  fi
  if [ -n "$FAKE_GIT_OUT" ]; then printf '%s\\n' "$FAKE_GIT_OUT"; exit 0; fi
  echo "shim: git $sub fails" >&2; exit 128
fi
exec "$REAL_GIT" "$@"
"""


def main() -> int:
    closeout_md = Path(sys.argv[1]) if len(sys.argv) > 1 else CLOSEOUT_MD
    director_md = Path(sys.argv[2]) if len(sys.argv) > 2 else DIRECTOR_MD
    ro = bash_block_after(closeout_md.read_text(), lambda l: l.startswith("### Step 4"),
                          "'### Step 4' section", stop_at_heading=True)
    if not ro.startswith("# Step 4, read-only block."):
        raise SystemExit("FAILED: the first bash block under '### Step 4' is not the read-only block")
    step4 = bash_block_after(closeout_md.read_text(), lambda l: l.startswith("### Step 4"),
                             "'### Step 4' section", stop_at_heading=True,
                             skip_marker="# Step 4, read-only block.")
    recheck = bash_block_after(director_md.read_text(),
                               lambda l: l.startswith("**The handoff check.**"),
                               "'**The handoff check.**' paragraph", stop_at_heading=True)
    check("the handoff check takes the worktree path once, as <worktree path>",
          recheck.count("<worktree path>") == 1, recheck[:200])

    # 8. One proof, word for word, in every block; the recheck's other bullets are still there.
    f0 = function_text(ro, "dv_inherited_handoff")
    f1, f2 = function_text(step4, "dv_inherited_handoff"), function_text(recheck, "dv_inherited_handoff")
    check("8. closeout's read-only block defines dv_inherited_handoff", f0 is not None)
    check("8. closeout's archive block defines dv_inherited_handoff", f1 is not None)
    check("8. the handoff check defines dv_inherited_handoff", f2 is not None)
    check("8. dv_inherited_handoff is the same text in both skills", f1 == f2 and f1 is not None)
    check("8. the read-only block's dv_inherited_handoff is the archive block's, word for word",
          f0 == f1 and f0 is not None)
    text = director_md.read_text()
    for bullet in ("- The verdict is `safe to delete`.", "- The branch is the one the note's header names.",
                   "- HEAD is unchanged since the note:", "- Step 1 lists no stash made on that branch.",
                   "- The handoff check (below) ends with a line that starts `HANDOFF: pass`."):
        check(f"8. the closeout recheck still lists: {bullet}", bullet in text)

    shells = ["bash"] + (["zsh"] if shutil.which("zsh") else [])
    base_path = os.environ.get("PATH", os.defpath)
    work = Path(tempfile.mkdtemp(prefix="vil1276-")).resolve()
    try:
        shim_root = work / "shims"
        shim_root.mkdir()
        (shim_root / "git").write_text(GIT_SHIM)
        os.chmod(shim_root / "git", 0o755)
        shim_path = str(shim_root) + os.pathsep + base_path
        # One fixture is built; each case runs on a fresh copy of it at the same path.
        root, template = work / "fx", work / "template"
        Fx(root, base_path)
        shutil.copytree(root, template, symlinks=True)
        for shell in shells:
            scenarios(shell, ro, step4, recheck, base_path, shim_path, root, template)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    if failures:
        print(f"FAILED — {len(failures)} check(s):")
        for f in failures:
            print(f"  - {f}")
        return 1
    print(f"OK — closeout inherited HANDOFF.md and the Director's handoff check "
          f"({', '.join(shells)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
