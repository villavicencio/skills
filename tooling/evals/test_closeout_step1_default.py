#!/usr/bin/env python3
"""Runs dv:closeout's Step 1 block where origin's default branch and the local guess part ways
(VIL-1302).

Step 1 used to take the default branch from the local origin/HEAD, else a local main or master. A
fetch need not update origin/HEAD, so after origin made another branch its default, Step 1 still
compared against the old one: Step 2 could call the ticket's work merged while origin's default
lacks it, and the Director's recheck, which reruns Step 1, could remove a worktree that is not
safe to delete. Step 1 now takes the default branch from origin's own answer to `git ls-remote
--symref origin HEAD`, read with the awk program Step 4's dv_inherited_handoff reads that answer
with, and lists a check
that did not run when that answer can't be read, names no single branch, or differs from the
local guess. When origin names the branch, Step 1 compares at the tip origin reports for it,
never at a local branch of that name, and lists a check that did not run when that tip is not in
the repository yet or origin/<branch> is missing or elsewhere. These checks run the fenced bash
block the skill ships under "### Step 1", never a copy, against a scratch origin, main checkout
and linked worktree made here, with the worktree's ticket work squash-merged into main and
pushed:

  1. agree: origin's default is main and the local origin/HEAD names main, or there is no
     origin/HEAD here and there is a local main: Step 1 names main, every check ran, and the
     verdict is safe to delete, from closeout and from the Director's recheck (so a verdict here
     can pass, and the keep cases below are not vacuous)
  2. no local guess: no origin/HEAD here and no local main or master (the main checkout is on
     another branch that tracks origin/main): origin's answer alone names main, every check ran,
     and the verdict is safe to delete
  3. the ticket's case: origin makes trunk its default, a branch that keeps the same HANDOFF.md
     but lacks the ticket's merge, while the local origin/HEAD still names main. Step 1 names
     trunk, lists the ticket's commit as not on origin/trunk, and lists the disagreement as the
     one check that did not run, so closeout's verdict is "not confirmed safe". The Director's
     recheck (Step 1 in a subshell started from the main checkout) gets the same verdict and
     keeps the worktree, while his handoff check passes on trunk: Step 1 is the check that keeps
     the worktree
  4. the same switch with no origin/HEAD here (the local guess is then the local main), and a
     local origin/HEAD that names another branch while origin's default stays main: each
     disagreement is listed, alone, and the verdict is "not confirmed safe"
  5. origin's answer can't be read: an origin that can't be reached, a `git ls-remote --symref`
     that alone fails (the fetch and every other read still work, so its line is the only one
     listed), the same with no local guess (its line says there is none to compare against, and
     "no default branch found" is listed beside it), and no remote named origin at all; each is
     listed with its reason
  6. origin's answer names no single branch: a detached HEAD on origin, a HEAD that names a tag,
     and a HEAD that names a branch origin does not have (no HEAD line at all); each is the only
     line listed
  7. the awk program Step 1 reads origin's answer with is the one dv_inherited_handoff reads it
     with (its one awk -F '\\t' program), word for word, in both of closeout's Step 4 blocks
     (the read-only block and the archive block), so the two parses cannot drift apart
  8. every run of the block exits 0 and leaves nothing in TMPDIR
  9. the comparison is at the tip origin reports, with no local guess: a stale origin/trunk that
     still holds the ticket's merge (left by a fetch refspec that leaves trunk out) and a stale
     local trunk with no origin/trunk here are each listed as "missing or not at origin's tip",
     and the ticket's commit is listed as not on that tip; with origin/HEAD agreeing, origin's
     tip of main not yet fetched here (the refspec leaves main out, the ticket branch has no
     upstream and followRemoteHEAD is "never", since a fetch otherwise brings the branch's
     upstream or origin's HEAD too) is listed as "not in this repository yet" and nothing is
     compared. Each is the only line listed, and the verdict is
     "not confirmed safe"

The verdict is Step 2's rule, applied to the sections Step 1 prints for this fixture: "not
confirmed safe" when "Checks that did not run" lists anything; otherwise "safe to delete" only
when the main-checkout warning is absent, the uncommitted, ignored, worktree-private and
reflog-only sections each say "(none)", the commits not on the default branch say "(none)", and
no stash or submodule section is printed; anything else is "not safe to delete".

Step 1 calls gh: a gh shim answers `gh repo view` with a stand-in repo and `gh pr list` with
the ticket's merged PR into main (its head is the worktree's HEAD), so the normal case can reach
"every check ran". A git shim makes `git ls-remote --symref` fail for two cases. Closeout and the
Director's recheck each run on a fresh copy of the fixture with the case's change made again, so
a fetch one run makes (the main-checkout upstream check fetches a missing tip) does not change
the state the other one sees. Git 2.48 and
later create a missing origin/HEAD on fetch (remote.origin.followRemoteHEAD defaults to
"create"), so every case that needs no origin/HEAD here sets it to "never". Every repo is made
in a temp dir created and removed here. The block runs under bash, and under zsh when it is
installed.

Stdlib only, no network.

    python3 tooling/evals/test_closeout_step1_default.py [closeout SKILL.md [director-mode SKILL.md]]

Run from the repository root with a trusted revision and a new destination (bash):

    ( set -eo pipefail
      previous=$(mktemp -d)
      git archive HEAD~1 plugins/dv/skills/closeout plugins/dv/skills/director-mode | tar -x -C "$previous"
      python3 tooling/evals/test_closeout_step1_default.py "$previous/plugins/dv/skills/closeout/SKILL.md" "$previous/plugins/dv/skills/director-mode/SKILL.md"
    )

Use a fresh directory for each extraction so stale references cannot mask missing ones.
Older entries with inline procedures also work.

Exits non-zero on any failure. The optional paths let you prove the test is load-bearing: point
it at a closeout SKILL.md whose Step 1 has its old default-branch lines and it fails.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

from closeout_sources import procedure

REPO_ROOT = Path(__file__).resolve().parents[2]
CLOSEOUT_MD = REPO_ROOT / "plugins" / "dv" / "skills" / "closeout" / "SKILL.md"
DIRECTOR_MD = REPO_ROOT / "plugins" / "dv" / "skills" / "director-mode" / "SKILL.md"
BRANCH = "fix/vil-1-default"

CHECKS = "=== Checks that did not run ==="
EVERY_CHECK_RAN = "(none — every check ran)"
SAFE, NOT_SAFE, NOT_CONFIRMED = "safe to delete", "not safe to delete", "not confirmed safe"
ASK_FAILED = ("- asking origin for its default branch failed (git ls-remote --symref origin "
              "HEAD): compared against the local guess, main")
NO_SINGLE = ("- origin's answer does not name one default branch with one tip (git ls-remote "
             "--symref origin HEAD): compared against the local guess, main")
NO_ORIGIN = ("- origin's default branch is unknown (there is no origin): compared against the "
             "local guess, main")
ASK_FAILED_NO_GUESS = ("- asking origin for its default branch failed (git ls-remote --symref "
                       "origin HEAD): and there is no local guess to compare against")
NO_DEFAULT = "- no default branch found: unmerged commits cannot be checked"
SET_HEAD = "(git remote set-head origin --auto brings the local origin/HEAD up to date)"


def differs(origin: str, source: str, guess: str) -> str:
    return (f"- origin names {origin} as its default branch, but the local guess, from {source}, "
            f"is {guess}: Step 1 uses origin's {origin} {SET_HEAD}")


def stale_ref(branch: str, tip: str) -> str:
    return (f"- origin/{branch} here is missing or not at origin's tip of {branch} ({tip}): "
            "compared against that tip")


def not_fetched(branch: str, tip: str) -> str:
    return (f"- origin's tip of {branch} ({tip}) is not in this repository yet (fetch it, or "
            "check origin's fetch refspec): unmerged commits cannot be checked")


FROM_HEAD = "the local origin/HEAD"
FROM_BRANCH = "a local branch, with no origin/HEAD here"

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    if not ok:
        failures.append(name + (f"\n     {detail}" if detail else ""))


def bash_blocks(md: str, starts: Callable[[str], bool], what: str) -> list[str]:
    """Every ```bash block after the first line for which starts() holds, up to the next ## or
    ### heading."""
    lines = md.splitlines()
    start = next((i for i, l in enumerate(lines) if starts(l)), None)
    if start is None:
        raise SystemExit(f"FAILED: no {what} in SKILL.md")
    blocks: list[str] = []
    body: list[str] = []
    inside = False
    indent = ""
    for line in lines[start + 1:]:
        if not inside and re.match(r"^#{2,3} ", line):
            break
        m = re.match(r"^(\s*)```(\w*)\s*$", line)
        if not inside and m and m.group(2) == "bash":
            inside, indent, body = True, m.group(1), []
            continue
        if inside and m and not m.group(2):
            blocks.append("\n".join(body) + "\n")
            inside = False
            continue
        if inside:
            body.append(line[len(indent):] if line.startswith(indent) else line)
    if inside or not blocks:
        raise SystemExit(f"FAILED: no closed ```bash block after {what}")
    return blocks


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


AWK_PROGRAM = re.compile(r"awk -F '\\t' '([^']*)'")


def git(env: dict[str, str], cwd: Path, *args: str) -> str:
    p = subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True,
                       text=True)
    return p.stdout


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


GH_SHIM = """#!/bin/sh
# A stand-in gh: the repo, and the ticket's merged PR from the file GH_PRS names.
case "$1 $2" in
  "repo view") echo "example/scratch"; exit 0 ;;
  "pr list") cat "$GH_PRS"; exit 0 ;;
esac
echo "gh shim: unexpected call: $*" >&2
exit 1
"""

GIT_SHIM = """#!/bin/sh
# Fails git ls-remote --symref when FAIL_SYMREF is set; runs every other call with the real git.
if [ -n "$FAIL_SYMREF" ]; then
  for a in "$@"; do
    if [ "$a" = --symref ]; then echo "shim: git ls-remote --symref fails" >&2; exit 128; fi
  done
fi
exec "$REAL_GIT" "$@"
"""


class Fx:
    """A scratch origin, main checkout and linked worktree whose ticket work merged into main."""

    def __init__(self, root: Path, path_env: str, build: bool = True) -> None:
        self.root = root
        self.env = {"PATH": path_env, "HOME": str(root / "home"), "LC_ALL": "C",
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t",
                    "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
                    "GIT_COMMITTER_EMAIL": "t@example.invalid", "TMPDIR": str(root / "tmp"),
                    "GH_PRS": str(root / "gh-prs.tsv"),
                    "REAL_GIT": shutil.which("git") or "git"}
        self.origin = root / "origin.git"
        self.main = root / "main"
        self.wt = root / "wt"
        if not build:
            return
        root.mkdir()
        (root / "home").mkdir()
        (root / "tmp").mkdir()
        e = self.env
        git(e, root, "init", "-q", "--bare", str(self.origin))
        git(e, self.origin, "symbolic-ref", "HEAD", "refs/heads/main")
        self.main.mkdir()
        git(e, self.main, "init", "-q")
        git(e, self.main, "symbolic-ref", "HEAD", "refs/heads/main")
        git(e, self.main, "remote", "add", "origin", str(self.origin))
        write(self.main / "README", "scratch\n")
        write(self.main / "HANDOFF.md", "---\nbranch: main\n---\n\nThe main checkout's handoff.\n")
        git(e, self.main, "add", "README", "HANDOFF.md")
        git(e, self.main, "commit", "-q", "-m", "init with a tracked HANDOFF.md")
        git(e, self.main, "push", "-q", "-u", "origin", "main")
        git(e, self.main, "remote", "set-head", "origin", "main")
        git(e, self.main, "worktree", "add", "-q", "-b", BRANCH, str(self.wt), "origin/main")
        write(self.wt / "work.txt", "the ticket's work\n")
        git(e, self.wt, "add", "work.txt")
        git(e, self.wt, "commit", "-q", "-m", "the ticket's work")
        # The PR merges into main: a squash commit, pushed, fetched in the worktree.
        git(e, self.main, "merge", "-q", "--squash", BRANCH)
        git(e, self.main, "commit", "-q", "-m", "the ticket's work (#1)")
        git(e, self.main, "push", "-q", "origin", "main")
        git(e, self.wt, "fetch", "-q", "origin")
        head = git(e, self.wt, "rev-parse", "HEAD").strip()
        write(root / "gh-prs.tsv", f"1\tMERGED\t{head}\tmain\t"
                                   f"https://github.invalid/example/scratch/pull/1\tthe ticket's work\n")

    def init_sha(self) -> str:
        return git(self.env, self.wt, "rev-parse", "origin/main~1").strip()

    def origin_head(self) -> str:
        """What the local origin/HEAD names here, or "" when there is none."""
        p = subprocess.run(["git", "symbolic-ref", "-q", "refs/remotes/origin/HEAD"],
                           cwd=self.wt, env=self.env, capture_output=True, text=True)
        return p.stdout.strip() if p.returncode == 0 else ""

    def has_ref(self, ref: str) -> bool:
        return subprocess.run(["git", "rev-parse", "-q", "--verify", ref], cwd=self.wt,
                              env=self.env, capture_output=True).returncode == 0

    def run(self, shell: str, script: str, cwd: Path, path_env: str | None = None,
            extra: dict[str, str] | None = None) -> tuple[int, str, str]:
        env = dict(self.env)
        if path_env:
            env["PATH"] = path_env
        env.update(extra or {})
        p = subprocess.run([shell, "-c", script], cwd=cwd, env=env, capture_output=True,
                           text=True, timeout=180)
        return p.returncode, p.stdout, p.stderr


def sections(out: str) -> dict[str, list[str]]:
    """Each '=== ... ===' header Step 1 printed, with the lines under it."""
    secs: dict[str, list[str]] = {}
    cur = None
    for line in out.splitlines():
        if line.startswith("=== ") and line.endswith(" ==="):
            cur = line
            secs[cur] = []
        elif cur is not None:
            secs[cur].append(line)
    return secs


def fails_of(out: str) -> list[str] | None:
    return sections(out).get(CHECKS)


def verdict(out: str) -> str:
    """Step 2's verdict, for the sections Step 1 prints for this fixture (see the docstring)."""
    secs = sections(out)
    fails = secs.get(CHECKS)
    if fails is None or fails != [EVERY_CHECK_RAN]:
        return NOT_CONFIRMED
    if "!! this IS the main checkout" in out:
        return NOT_SAFE
    for prefix in ("=== Uncommitted or untracked", "=== Ignored entries",
                   "=== Worktree-private git state", "=== Commits reachable only from"):
        found = [v for k, v in secs.items() if k.startswith(prefix)]
        if found != [["(none)"]]:
            return NOT_SAFE
    commits = [v for k, v in secs.items() if k.startswith("=== Commits here that are not on ")]
    if len(commits) != 1 or [l for l in commits[0] if not l.startswith("this worktree is ")] != ["(none)"]:
        return NOT_SAFE
    if any(k.startswith(("=== Stashes made on", "=== Submodules")) for k in secs):
        return NOT_SAFE
    return SAFE


def default_line(out: str) -> str:
    return next((l for l in out.splitlines() if l.startswith("default branch: ")), "")


def detail(rc: int, out: str, err: str) -> str:
    return f"rc={rc} stdout={out!r} stderr={err!r}"


# Mutations. Each takes the fixture.
def keep_no_origin_head(fx: Fx) -> None:
    """No origin/HEAD here, and none made by Step 1's own fetch."""
    git(fx.env, fx.wt, "remote", "set-head", "origin", "-d")
    git(fx.env, fx.wt, "config", "remote.origin.followRemoteHEAD", "never")


def agree(fx: Fx) -> None:
    check("fixture: origin/HEAD here names origin/main",
          fx.origin_head() == "refs/remotes/origin/main", fx.origin_head())


def agree_no_origin_head(fx: Fx) -> None:
    keep_no_origin_head(fx)
    check("fixture: there is no origin/HEAD here", fx.origin_head() == "", fx.origin_head())


def no_local_guess(fx: Fx) -> None:
    """The main checkout moves to home, tracking origin/main; no local main, master or origin/HEAD."""
    git(fx.env, fx.main, "checkout", "-q", "-b", "home", "--track", "origin/main")
    git(fx.env, fx.main, "branch", "-q", "-D", "main")
    keep_no_origin_head(fx)
    check("fixture: no origin/HEAD, local main or local master here",
          fx.origin_head() == "" and not fx.has_ref("refs/heads/main")
          and not fx.has_ref("refs/heads/master"))


def switch_to_trunk(fx: Fx) -> None:
    """Origin makes trunk its default: the init commit, so the same HANDOFF.md and no ticket
    merge. origin/HEAD here still names origin/main (a fetch does not update it)."""
    git(fx.env, fx.main, "push", "-q", "origin", f"{fx.init_sha()}:refs/heads/trunk")
    git(fx.env, fx.origin, "symbolic-ref", "HEAD", "refs/heads/trunk")
    git(fx.env, fx.wt, "fetch", "-q", "origin")
    check("fixture: origin/HEAD here is stale, still naming origin/main",
          fx.origin_head() == "refs/remotes/origin/main", fx.origin_head())
    check("fixture: trunk keeps main's HANDOFF.md, byte for byte",
          git(fx.env, fx.wt, "rev-parse", "origin/trunk:HANDOFF.md")
          == git(fx.env, fx.wt, "rev-parse", "origin/main:HANDOFF.md"))
    check("fixture: trunk lacks the ticket's merge, main has it",
          not fx.has_ref("origin/trunk:work.txt") and fx.has_ref("origin/main:work.txt"))


def switch_no_origin_head(fx: Fx) -> None:
    switch_to_trunk(fx)
    keep_no_origin_head(fx)
    check("fixture: no origin/HEAD here, and a local main",
          fx.origin_head() == "" and fx.has_ref("refs/heads/main"))


def local_head_other(fx: Fx) -> None:
    """origin/HEAD here names old, a branch on origin; origin's default stays main."""
    git(fx.env, fx.main, "push", "-q", "origin", f"{fx.init_sha()}:refs/heads/old")
    git(fx.env, fx.wt, "fetch", "-q", "origin")
    git(fx.env, fx.wt, "remote", "set-head", "origin", "old")
    check("fixture: origin/HEAD here names origin/old",
          fx.origin_head() == "refs/remotes/origin/old", fx.origin_head())


def origin_unreachable(fx: Fx) -> None:
    git(fx.env, fx.wt, "remote", "set-url", "origin", str(fx.root / "no-such-origin.git"))


def no_origin(fx: Fx) -> None:
    git(fx.env, fx.wt, "remote", "remove", "origin")


def origin_detached(fx: Fx) -> None:
    tip = git(fx.env, fx.origin, "rev-parse", "refs/heads/main").strip()
    git(fx.env, fx.origin, "update-ref", "--no-deref", "HEAD", tip)


def origin_head_tag(fx: Fx) -> None:
    git(fx.env, fx.origin, "tag", "v1", "refs/heads/main")
    git(fx.env, fx.origin, "symbolic-ref", "HEAD", "refs/tags/v1")


def origin_head_dangling(fx: Fx) -> None:
    """Origin's HEAD names a branch origin does not have, so its answer has no HEAD line."""
    git(fx.env, fx.origin, "symbolic-ref", "HEAD", "refs/heads/no-such-branch")


def narrow_refspec(fx: Fx) -> None:
    """A fetch refspec that leaves every branch out, so a fetch brings nothing new."""
    git(fx.env, fx.wt, "config", "remote.origin.fetch",
        "+refs/heads/keep/*:refs/remotes/origin/keep/*")


def trunk_no_guess(fx: Fx) -> str:
    """No local guess; origin's default is trunk at the init commit, which lacks the ticket's
    merge; the refspec leaves trunk out. Returns main's tip, which holds the merge."""
    merged = git(fx.env, fx.wt, "rev-parse", "origin/main").strip()
    git(fx.env, fx.main, "checkout", "-q", "-b", "home", "--track", "origin/main")
    git(fx.env, fx.main, "branch", "-q", "-D", "main")
    keep_no_origin_head(fx)
    narrow_refspec(fx)
    git(fx.env, fx.main, "push", "-q", "origin", f"{fx.init_sha()}:refs/heads/trunk")
    git(fx.env, fx.origin, "symbolic-ref", "HEAD", "refs/heads/trunk")
    check("fixture: no origin/HEAD, local main or local master here",
          fx.origin_head() == "" and not fx.has_ref("refs/heads/main")
          and not fx.has_ref("refs/heads/master"))
    return merged


def stale_origin_ref_no_guess(fx: Fx) -> None:
    """origin/trunk here still holds the ticket's merge, while origin's trunk is at init."""
    merged = trunk_no_guess(fx)
    git(fx.env, fx.wt, "update-ref", "refs/remotes/origin/trunk", merged)
    check("fixture: origin/trunk here holds the merge, origin's trunk does not",
          fx.has_ref("refs/remotes/origin/trunk:work.txt")
          and git(fx.env, fx.origin, "rev-parse", "refs/heads/trunk").strip() == fx.init_sha())


def stale_local_branch_no_guess(fx: Fx) -> None:
    """A local trunk holds the ticket's merge; there is no origin/trunk here."""
    merged = trunk_no_guess(fx)
    git(fx.env, fx.wt, "branch", "-q", "trunk", merged)
    check("fixture: a local trunk with the merge, and no origin/trunk here",
          fx.has_ref("refs/heads/trunk:work.txt") and not fx.has_ref("refs/remotes/origin/trunk"))


def tip_not_fetched(fx: Fx) -> None:
    """Origin's main moves on from another clone; the refspec leaves main out, so Step 1's fetch
    does not bring the new tip. origin/HEAD here names main, as origin does. A plain fetch also
    fetches the current branch's upstream into FETCH_HEAD (the ticket branch tracks main), and
    Git 2.48 and later can fetch origin's HEAD, so the branch's upstream is unset and
    remote.origin.followRemoteHEAD is "never"."""
    narrow_refspec(fx)
    git(fx.env, fx.wt, "branch", "-q", "--unset-upstream")
    git(fx.env, fx.wt, "config", "remote.origin.followRemoteHEAD", "never")
    other = fx.root / "other"
    git(fx.env, fx.root, "clone", "-q", str(fx.origin), str(other))
    write(other / "later.txt", "later\n")
    git(fx.env, other, "add", "later.txt")
    git(fx.env, other, "commit", "-q", "-m", "a later commit")
    git(fx.env, other, "push", "-q", "origin", "main")
    tip = git(fx.env, fx.origin, "rev-parse", "refs/heads/main").strip()
    check("fixture: origin's new tip of main is not here, and origin/HEAD here names main",
          not fx.has_ref(f"{tip}^{{commit}}")
          and fx.origin_head() == "refs/remotes/origin/main")


def origin_tip(branch: str) -> Callable[[Fx], str]:
    return lambda fx: git(fx.env, fx.origin, "rev-parse", f"refs/heads/{branch}").strip()


Mut = Callable[[Fx], None]

# name, mutation, the default branch Step 1 names, the checks that did not run (an exact list, a
# function of the fixture giving one, or None to require only `must` among them), lines that must
# be among them, verdict, run the shim
CASES: list[tuple[str, Mut, str, object, list[str], str, bool]] = [
    ("1 agree, origin/HEAD here names main", agree, "main",
     [EVERY_CHECK_RAN], [], SAFE, False),
    ("1 agree, no origin/HEAD here, a local main", agree_no_origin_head, "main",
     [EVERY_CHECK_RAN], [], SAFE, False),
    ("2 no local guess", no_local_guess, "main",
     [EVERY_CHECK_RAN], [], SAFE, False),
    ("3 origin's default moved to trunk, origin/HEAD here stale", switch_to_trunk,
     "trunk", [differs("trunk", FROM_HEAD, "main")], [], NOT_CONFIRMED, False),
    ("4 origin's default moved to trunk, no origin/HEAD here", switch_no_origin_head,
     "trunk", [differs("trunk", FROM_BRANCH, "main")], [], NOT_CONFIRMED, False),
    ("4 origin/HEAD here names another branch", local_head_other, "main",
     [differs("main", FROM_HEAD, "old")], [], NOT_CONFIRMED, False),
    ("5 origin unreachable", origin_unreachable, "main",
     None, [ASK_FAILED], NOT_CONFIRMED, False),
    ("5 ls-remote --symref fails alone", lambda fx: None, "main",
     [ASK_FAILED], [], NOT_CONFIRMED, True),
    ("5 ls-remote --symref fails, no local guess", no_local_guess, "UNKNOWN",
     [ASK_FAILED_NO_GUESS, NO_DEFAULT], [], NOT_CONFIRMED, True),
    ("5 no remote named origin", no_origin, "main",
     None, [NO_ORIGIN], NOT_CONFIRMED, False),
    ("6 origin's HEAD detached", origin_detached, "main",
     [NO_SINGLE], [], NOT_CONFIRMED, False),
    ("6 origin's HEAD names a tag", origin_head_tag, "main",
     [NO_SINGLE], [], NOT_CONFIRMED, False),
    ("6 origin's HEAD names a branch it does not have", origin_head_dangling, "main",
     [NO_SINGLE], [], NOT_CONFIRMED, False),
    ("9 stale origin/trunk, no local guess", stale_origin_ref_no_guess, "trunk",
     lambda fx: [stale_ref("trunk", origin_tip("trunk")(fx))], [], NOT_CONFIRMED, False),
    ("9 stale local trunk, no origin/trunk, no local guess", stale_local_branch_no_guess, "trunk",
     lambda fx: [stale_ref("trunk", origin_tip("trunk")(fx))], [], NOT_CONFIRMED, False),
    ("9 origin's tip of main not fetched here", tip_not_fetched, "main",
     lambda fx: [not_fetched("main", origin_tip("main")(fx))], [], NOT_CONFIRMED, False),
]


def scenarios(shell: str, step1: str, handoff_tpl: str, base_path: str, shim_path: str,
              root: Path, template: Path) -> None:
    tag = f"[{shell}]"

    def fresh() -> Fx:
        """A copy of the template at the path it was built at, so its absolute paths hold."""
        shutil.rmtree(root, ignore_errors=True)
        shutil.copytree(template, root, symlinks=True)
        return Fx(root, base_path, build=False)

    def run(fx: Fx, name: str, script: str, cwd: Path, shim: bool) -> tuple[int, str, str]:
        extra = {"FAIL_SYMREF": "1"} if shim else None
        rc, out, err = fx.run(shell, script, cwd, shim_path if shim else None, extra)
        # 8. The block's status is that of its closing if; anything else is a block that broke.
        check(f"{tag} {name}: 8. the block exits 0", rc == 0, detail(rc, out, err))
        left = sorted(x.name for x in (fx.root / "tmp").iterdir())
        check(f"{tag} {name}: 8. nothing is left in TMPDIR", not left, f"left: {left}")
        return rc, out, err


    for name, mut, dline, exact, must, want, shim in CASES:
        outs: dict[str, str] = {}
        for who in ("closeout", "recheck"):
            fx = fresh()
            mut(fx)
            want_fails = exact(fx) if callable(exact) else exact
            if who == "closeout":
                rc, out, err = run(fx, f"{name} (closeout)", step1, fx.wt, shim)
            else:
                # The Director's recheck: closeout's Step 1 block in a subshell from the main
                # checkout, its verdict decided by Step 2. It keeps the worktree unless the
                # verdict is safe.
                recheck = f'( cd "{fx.wt}" || exit 1\n' + step1 + ")\n"
                rc, out, err = run(fx, f"{name} (recheck)", recheck, fx.main, shim)
                check(f"{tag} {name}: the recheck's worktree line is the worktree's path",
                      f"worktree: {fx.wt}" in out.splitlines(), detail(rc, out, err))
            outs[who] = out
            d = detail(rc, out, err)
            fails = fails_of(out)
            check(f"{tag} {name} ({who}): Step 1 names {dline} as the default branch",
                  re.match(rf"default branch: {re.escape(dline)}[ ;]", default_line(out)) is not None,
                  f"{default_line(out)!r} {d}")
            if want_fails is not None:
                check(f"{tag} {name} ({who}): the checks that did not run are exactly {want_fails}",
                      fails == want_fails, f"{fails!r} {d}")
            for line in must:
                check(f"{tag} {name} ({who}): the checks that did not run include {line!r}",
                      fails is not None and line in fails, f"{fails!r} {d}")
            check(f"{tag} {name} ({who}): the verdict is {want}"
                  + (", so the Director keeps the worktree" if who == "recheck" and want != SAFE
                     else ""), verdict(out) == want, f"{verdict(out)} {d}")

            if name.startswith("9 origin's tip"):
                check(f"{tag} {name} ({who}): nothing is compared",
                      default_line(out).endswith("comparing against: NOTHING")
                      and not any(k.startswith("=== Commits here that are not on ")
                                  for k in sections(out)), d)
            if name.startswith(("3 ", "9 stale")):
                short = git(fx.env, fx.wt, "rev-parse", "--short", "HEAD").strip()
                base = "origin/trunk" if name.startswith("3 ") else origin_tip("trunk")(fx)
                listed = sections(out).get(f"=== Commits here that are not on {base} ===")
                check(f"{tag} {name} ({who}): Step 1 compares against {base} and lists the "
                      "ticket's commit", listed is not None
                      and any(l.startswith(f"  {short} the ticket's work [") for l in listed),
                      f"{listed!r} {d}")
            if name.startswith("3 ") and who == "closeout":
                # The Director's handoff check passes on trunk, which keeps the same HANDOFF.md:
                # without Step 1's check nothing else here would keep the worktree.
                tip = git(fx.env, fx.wt, "rev-parse", "origin/trunk").strip()
                rc, hout, err = fx.run(shell, handoff_tpl.replace("<worktree path>", str(fx.wt)),
                                       fx.main)
                last = ([l for l in hout.splitlines() if l.strip()] or [""])[-1]
                check(f"{tag} {name}: the Director's handoff check passes on trunk",
                      last.startswith("HANDOFF: pass: no archived copy matches it, and it is "
                                      "inherited: ") and last.endswith(f"trunk at origin's tip {tip}"),
                      detail(rc, hout, err))
            if name.startswith(("1 agree, no", "2 ", "4 origin's default moved to trunk, no",
                                "5 ls-remote --symref fails, no", "9 stale")):
                check(f"{tag} {name} ({who}): Step 1's fetch made no origin/HEAD here",
                      fx.origin_head() == "", fx.origin_head())
        check(f"{tag} {name}: closeout and the recheck name the same default branch",
              default_line(outs["recheck"]) == default_line(outs["closeout"]),
              f"{default_line(outs['closeout'])!r} vs {default_line(outs['recheck'])!r}")


def main() -> int:
    closeout_md = Path(sys.argv[1]) if len(sys.argv) > 1 else CLOSEOUT_MD
    director_md = Path(sys.argv[2]) if len(sys.argv) > 2 else DIRECTOR_MD
    co = closeout_md.read_text()
    step1_source = procedure(closeout_md, co, "worktree-verification.md")
    step1 = bash_blocks(step1_source, lambda l: l.startswith("### Step 1"), "'### Step 1' section")[0]
    step4 = bash_blocks(co, lambda l: l.startswith("### Step 4"), "'### Step 4' section")
    handoff = bash_blocks(director_md.read_text(),
                          lambda l: l.startswith("**The handoff check.**"),
                          "'**The handoff check.**' paragraph")[0]
    check("the handoff check takes the worktree path once, as <worktree path>",
          handoff.count("<worktree path>") == 1, handoff[:200])

    # 7. One parse of origin's answer, word for word, in Step 1 and in dv_inherited_handoff.
    check("7. Step 4 has its two blocks, the read-only block first",
          len(step4) == 2 and step4[0].startswith("# Step 4, read-only block."),
          f"{len(step4)} block(s)")
    s1 = AWK_PROGRAM.findall(step1)
    check("7. Step 1 reads origin's answer once, with one awk -F '\\t' program",
          step1.count("$(git ls-remote --symref origin HEAD)") == 1 and len(s1) == 1, f"{s1!r}")
    for i, blk in enumerate(step4):
        which = "read-only" if i == 0 else "archive"
        fn = function_text(blk, "dv_inherited_handoff")
        progs = AWK_PROGRAM.findall(fn or "")
        check(f"7. the {which} block's dv_inherited_handoff holds one awk -F '\\t' program",
              fn is not None and len(progs) == 1, f"{progs!r}")
        check(f"7. Step 1's awk program is the {which} block's dv_inherited_handoff one, word for "
              "word", len(s1) == 1 and len(progs) == 1 and s1[0] == progs[0],
              f"{s1!r} vs {progs!r}")

    shells = ["bash"] + (["zsh"] if shutil.which("zsh") else [])
    work = Path(tempfile.mkdtemp(prefix="vil1302-")).resolve()
    try:
        gh_dir = work / "gh-shim"
        gh_dir.mkdir()
        (gh_dir / "gh").write_text(GH_SHIM)
        os.chmod(gh_dir / "gh", 0o755)
        git_dir = work / "git-shim"
        git_dir.mkdir()
        (git_dir / "git").write_text(GIT_SHIM)
        os.chmod(git_dir / "git", 0o755)
        base_path = str(gh_dir) + os.pathsep + os.environ.get("PATH", os.defpath)
        shim_path = str(git_dir) + os.pathsep + base_path
        # One fixture is built; each case runs on a fresh copy of it at the same path.
        root, template = work / "fx", work / "template"
        Fx(root, base_path)
        shutil.copytree(root, template, symlinks=True)
        for shell in shells:
            scenarios(shell, step1, handoff, base_path, shim_path, root, template)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    if failures:
        print(f"FAILED — {len(failures)} check(s):")
        for f in failures:
            print(f"  - {f}")
        return 1
    print(f"OK — closeout Step 1 takes the default branch from origin, and the Director's "
          f"recheck keeps a worktree whose origin moved its default ({', '.join(shells)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
