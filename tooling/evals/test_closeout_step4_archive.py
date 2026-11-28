#!/usr/bin/env python3
"""Executes dv:closeout's own Step 4 bash to test its read-only block and its archive block.

Claude Code has refused Step 4's archive block (it holds the mv and cp) in headless and
unattended sessions even when the session had no handoff to archive (VIL-1264), so the closeout
could not reach "safe". Step 4 now runs a read-only block first: it prints a success line when
nothing needs archiving, and sends the session on to the unchanged archive block only when it
finds a handoff. These checks run the fenced bash blocks the skill actually ships under
"### Step 4", never a copy, against a scratch main repo and a linked worktree made here:

  a. static: the block Step 4 runs first is the read-only block and holds no command that
     writes a file (mv, cp, rm, rmdir, mkdir, ln, touch, tee, truncate, unlink, sed -i, find's
     -delete/-exec, or a > redirect to anything but /dev/null); the same check flags the
     archive block, so it is not vacuous
  b. no handoff (no handoffs/ directory at all, an empty store, a store holding only other
     sessions' handoffs) prints "(no handoff for this session — nothing to archive)" from the
     read-only block
  c. a handoff present (this session's store file by name or by front matter, a HANDOFF.md
     with no archived copy, a detached HEAD's store file) makes the read-only block print
     "handoff found, not archived yet: …"; the archive block then archives it, and the
     read-only block run again prints "archive complete: …"
  d. a handoff an earlier run archived (only a copy in _done, or a HANDOFF.md with a byte-equal
     copy there) prints "archive complete: …" from the read-only block
  e. fail closed: a store path that cannot be resolved, an unreadable store or _done listing,
     a symlinked store, _done, HANDOFF.md or store entry, a non-regular store entry, unreadable
     front matter, a HANDOFF.md that names another branch (an ambiguous match) and a store or
     _done of the wrong kind each print "ARCHIVE INCOMPLETE" and never a success line
  f. the other outcomes the archive block decides before any move stay the same: outside a git
     repo, the main checkout, a dirty tree
  g. on every state where the read-only block does not report a handoff, the archive block
     prints the same outcome (the same success line, or ARCHIVE INCOMPLETE too)
  h. every run of the read-only block exits 0, prints a last line, and leaves every file and
     directory of the fixture as it was (paths, kinds, modes, sizes, mtimes, contents and link
     targets), git's index included; no run leaves anything in TMPDIR

Not covered: a here-doc whose sentinel is missing. bash and zsh both fall back to another
temp directory when TMPDIR cannot be written, so a test can't make one fail.

Every repo is made in a temp dir created and removed here. The blocks run under bash, and under
zsh when it is installed (the ubuntu CI runner has none). Stdlib only, no network.

    python3 tooling/evals/test_closeout_step4_archive.py [path/to/SKILL.md]

Exits non-zero on any failure. The optional path lets you prove the test is load-bearing:
point it at the pre-change SKILL.md and it fails.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_MD = REPO_ROOT / "plugins" / "dv" / "skills" / "closeout" / "SKILL.md"
RO_MARKER = "# Step 4, read-only block."
NO_HANDOFF = "(no handoff for this session — nothing to archive)"
COMPLETE = "archive complete: this session's handoff is in "
FOUND = "handoff found, not archived yet: "
FOUND_TAIL = " — run Step 4's archive block next"
INCOMPLETE = "!! ARCHIVE INCOMPLETE: "
MAIN_LINE = "(this is the main checkout — nothing archived)"
DIRTY_LINE = "!! uncommitted changes — not safe to delete, nothing archived"
NOT_REPO = "!! ARCHIVE INCOMPLETE: not a git repository — nothing archived"
SUCCESS = (NO_HANDOFF, COMPLETE)

# a. Commands that write a file. Matched on the block's whole text, comments included: what
# trips Claude Code's check is not known, so the read-only block does not even name them.
WRITERS = [
    (r"(?<![\w-])(mv|cp|rm|rmdir|mkdir|ln|touch|tee|truncate|unlink)(?![\w-])", "a write command"),
    (r"\bsed\s+(-[a-zA-Z]*\s+)*-[a-zA-Z]*i", "sed -i"),
    (r"(?<![\w-])-(delete|exec|execdir|ok|okdir|fprint\w*|fls)(?![\w-])", "a find action"),
]
DEVNULL = re.compile(r"[0-9]*>[ \t]*/dev/null(?![\w/.-])")

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    if not ok:
        failures.append(f"{name}" + (f"\n     {detail}" if detail else ""))


def step4_blocks(md: str) -> list[str]:
    """Every ```bash block under the `### Step 4` heading, in order."""
    lines = md.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("### Step 4")), None)
    if start is None:
        raise SystemExit("FAILED: no '### Step 4' section in SKILL.md")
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
    if inside:
        raise SystemExit("FAILED: an unclosed ```bash block under '### Step 4'")
    return blocks


def writes_in(block: str) -> list[str]:
    """What in the block could write a file (a.)."""
    found = []
    for pattern, what in WRITERS:
        for m in re.finditer(pattern, block):
            found.append(f"{what}: {m.group(0)!r}")
    rest = DEVNULL.sub("", block)
    for m in re.finditer(r".{0,20}>.{0,20}", rest):
        found.append(f"a > redirect not to /dev/null: {m.group(0)!r}")
    return found


# ---- fixtures ---------------------------------------------------------------------------------

@dataclass
class Fx:
    root: Path
    main: Path
    wt: Path
    env: dict[str, str]
    top: str = ""
    store: Path = field(init=False)

    def __post_init__(self) -> None:
        self.store = self.main / ".git" / "handoffs"

    @property
    def done(self) -> Path:
        return self.store / "_done"


def git(env: dict[str, str], cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True,
                          text=True).stdout.strip()


def handoff(branch: str, worktree: str, body: str = "work\n") -> str:
    return (f'---\ncreated_at: "2026-11-28T10:00:00-08:00"\nbranch: "{branch}"\n'
            f'head: "0000000"\nworktree: "{worktree}"\n---\n\n# Handoff\n\n{body}')


def make_fixture(work: Path, path_env: str) -> Fx:
    root = work.resolve()
    home = root / "home"
    home.mkdir()
    (root / "tmp").mkdir()
    env = {"PATH": path_env, "HOME": str(home), "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
           "TMPDIR": str(root / "tmp")}
    main = root / "main"
    main.mkdir()
    git(env, main, "init", "-q")
    git(env, main, "symbolic-ref", "HEAD", "refs/heads/main")
    (main / "README").write_text("scratch\n")
    git(env, main, "add", "README")
    git(env, main, "commit", "-q", "-m", "init")
    wt = root / "wt"
    git(env, main, "worktree", "add", "-q", "-b", "feature", str(wt))
    fx = Fx(root, main, wt, env)
    fx.top = git(env, wt, "rev-parse", "--show-toplevel")  # as the block will read it
    return fx


def snapshot(fx: Fx) -> dict[str, tuple]:
    """Every path under the fixture but TMPDIR and HOME, without following a link (h.). A
    directory's mtime is kept too, so an entry made and removed again inside it shows. A
    directory a case made unreadable is recorded but not entered."""
    out: dict[str, tuple] = {}
    for dirpath, dirnames, filenames in os.walk(fx.root, followlinks=False):
        d = Path(dirpath)
        if d == fx.root:
            dirnames[:] = [n for n in dirnames if n not in ("tmp", "home")]
        for name in [*dirnames, *filenames]:
            p = d / name
            st = os.lstat(p)
            rel = str(p.relative_to(fx.root))
            if stat.S_ISLNK(st.st_mode):
                out[rel] = ("link", os.readlink(p))
            elif stat.S_ISDIR(st.st_mode):
                out[rel] = ("dir", st.st_mode, st.st_mtime_ns)
            else:
                try:
                    digest = hashlib.sha256(p.read_bytes()).hexdigest()
                except OSError:
                    digest = "unreadable"
                out[rel] = ("file", st.st_mode, st.st_size, st.st_mtime_ns, digest)
    return out


def run(shell: str, block: str, fx: Fx, cwd: Path | None = None,
        env: dict[str, str] | None = None) -> tuple[int, str, str]:
    p = subprocess.run([shell, "-c", block], cwd=cwd or fx.wt, env=env or fx.env,
                       capture_output=True, text=True, timeout=120)
    return p.returncode, p.stdout, p.stderr


def last_line(stdout: str) -> str:
    lines = [l for l in stdout.splitlines() if l.strip()]
    return lines[-1] if lines else ""


# ---- states -----------------------------------------------------------------------------------

Setup = Callable[[Fx], None]


def nothing(fx: Fx) -> None:
    pass


def empty_store(fx: Fx) -> None:
    fx.store.mkdir()


def others_only(fx: Fx) -> None:
    fx.store.mkdir()
    (fx.store / "other.md").write_text(handoff("other", "/somewhere/else"))
    (fx.store / "main.md").write_text(handoff("main", str(fx.main)))
    fx.done.mkdir()
    (fx.done / "other.20261101T000000Z.md").write_text(handoff("other", "/somewhere/else"))


def store_by_name(fx: Fx) -> None:
    fx.store.mkdir()
    (fx.store / "feature.md").write_text(handoff("feature", fx.top))


def store_by_front_matter(fx: Fx) -> None:
    fx.store.mkdir()
    (fx.store / "renamed-slot.md").write_text(handoff("feature", fx.top))


def handoff_md_only(fx: Fx) -> None:
    (fx.wt / "HANDOFF.md").write_text(handoff("feature", fx.top))


def handoff_md_and_store(fx: Fx) -> None:  # what /handoff leaves: the same file in both places
    store_by_name(fx)
    (fx.wt / "HANDOFF.md").write_text(handoff("feature", fx.top))


def detached(fx: Fx) -> None:
    git(fx.env, fx.wt, "checkout", "-q", "--detach")
    sha = git(fx.env, fx.wt, "rev-parse", "HEAD")
    fx.store.mkdir()
    (fx.store / f"detached-{sha}.md").write_text(handoff("(detached)", fx.top))


def archived_before(fx: Fx) -> None:
    fx.store.mkdir()
    fx.done.mkdir()
    (fx.done / "feature.20261101T000000Z.md").write_text(handoff("feature", fx.top))


def handoff_md_archived_before(fx: Fx) -> None:
    archived_before(fx)
    (fx.wt / "HANDOFF.md").write_text(handoff("feature", fx.top))


def handoff_md_changed_since(fx: Fx) -> None:  # an archived copy, but not of this HANDOFF.md
    archived_before(fx)
    (fx.wt / "HANDOFF.md").write_text(handoff("feature", fx.top, "edited after the archive\n"))


def chmod_000(p: Path) -> None:
    os.chmod(p, 0)


def unreadable_store(fx: Fx) -> None:
    store_by_name(fx)
    chmod_000(fx.store)


def unreadable_done(fx: Fx) -> None:
    archived_before(fx)
    chmod_000(fx.done)


def unreadable_done_with_handoff_md(fx: Fx) -> None:
    handoff_md_archived_before(fx)
    chmod_000(fx.done)


def unreadable_front_matter(fx: Fx) -> None:
    others_only(fx)
    chmod_000(fx.store / "other.md")


def symlinked_store(fx: Fx) -> None:
    elsewhere = fx.root / "elsewhere"
    elsewhere.mkdir()
    fx.store.symlink_to(elsewhere)


def symlinked_done(fx: Fx) -> None:
    elsewhere = fx.root / "elsewhere"
    elsewhere.mkdir()
    fx.store.mkdir()
    fx.done.symlink_to(elsewhere)


def symlinked_entry(fx: Fx) -> None:
    target = fx.root / "elsewhere.md"
    target.write_text(handoff("feature", fx.top))
    fx.store.mkdir()
    (fx.store / "feature.md").symlink_to(target)


def symlinked_handoff_md(fx: Fx) -> None:
    target = fx.root / "elsewhere.md"
    target.write_text(handoff("feature", fx.top))
    (fx.wt / "HANDOFF.md").symlink_to(target)


def directory_entry(fx: Fx) -> None:
    (fx.store / "feature.md").mkdir(parents=True)


def store_is_a_file(fx: Fx) -> None:
    fx.store.write_text("not a directory\n")


def done_is_a_file(fx: Fx) -> None:
    fx.store.mkdir()
    fx.done.write_text("not a directory\n")


def ambiguous_handoff_md(fx: Fx) -> None:
    (fx.wt / "HANDOFF.md").write_text(handoff("someone-else", fx.top))


def dirty(fx: Fx) -> None:
    store_by_name(fx)
    (fx.wt / "scratch.txt").write_text("uncommitted\n")


# name, setup, expected read-only last line: an exact line, or (prefix, substring) for a family
CASES: list[tuple[str, Setup, object]] = [
    ("b. no handoffs/ directory", nothing, NO_HANDOFF),
    ("b. an empty store", empty_store, NO_HANDOFF),
    ("b. only other sessions' handoffs", others_only, NO_HANDOFF),
    ("c. this session's store file by name", store_by_name, (FOUND, "/handoffs/feature.md")),
    ("c. this session's store file by front matter", store_by_front_matter,
     (FOUND, "/handoffs/renamed-slot.md")),
    ("c. a HANDOFF.md with no archived copy", handoff_md_only, (FOUND, "/wt/HANDOFF.md")),
    ("c. a HANDOFF.md and its store copy", handoff_md_and_store, (FOUND, "/handoffs/feature.md")),
    ("c. a detached HEAD's store file", detached, (FOUND, "/handoffs/detached-")),
    ("c. a HANDOFF.md edited since its archive", handoff_md_changed_since,
     (FOUND, "/wt/HANDOFF.md")),
    ("d. archived by an earlier run", archived_before, (COMPLETE, "/handoffs/_done")),
    ("d. a HANDOFF.md with a byte-equal archived copy", handoff_md_archived_before,
     (COMPLETE, "/handoffs/_done")),
    ("e. a store path that cannot be resolved", nothing,
     (INCOMPLETE, "the handoff store could not be resolved")),
    ("e. an unreadable store listing (find fails)", store_by_name,
     (INCOMPLETE, "listing the handoff store failed")),
    ("e. an unreadable store listing", unreadable_store,
     (INCOMPLETE, "listing the handoff store failed")),
    ("e. an unreadable _done listing", unreadable_done, (INCOMPLETE, "/_done failed")),
    ("e. an unreadable _done listing, HANDOFF.md present", unreadable_done_with_handoff_md,
     (INCOMPLETE, "/_done failed")),
    ("e. unreadable front matter", unreadable_front_matter, (INCOMPLETE, "other.md failed")),
    ("e. a symlinked store", symlinked_store, (INCOMPLETE, "/handoffs is a symlink")),
    ("e. a symlinked _done", symlinked_done, (INCOMPLETE, "/_done is a symlink")),
    ("e. a symlinked store entry", symlinked_entry,
     (INCOMPLETE, "holds a .md entry that is not a regular file")),
    ("e. a symlinked HANDOFF.md", symlinked_handoff_md, (INCOMPLETE, "HANDOFF.md is a symlink")),
    ("e. a store entry that is a directory", directory_entry,
     (INCOMPLETE, "holds a .md entry that is not a regular file")),
    ("e. a store that is a file", store_is_a_file, (INCOMPLETE, "/handoffs is not a directory")),
    ("e. a _done that is a file", done_is_a_file, (INCOMPLETE, "/_done is not a directory")),
    ("e. a HANDOFF.md naming another branch (ambiguous match)", ambiguous_handoff_md,
     (INCOMPLETE, "does not name this branch and worktree")),
    ("f. a dirty tree", dirty, DIRTY_LINE),
]
# Cases that run with a shim on PATH, and cases that need permissions a root user ignores.
SHIMS = {"e. a store path that cannot be resolved": "git-no-common-dir",
         "e. an unreadable store listing (find fails)": "find-fails"}
NEEDS_PERMISSIONS = {"e. an unreadable store listing", "e. an unreadable _done listing",
                     "e. an unreadable _done listing, HANDOFF.md present",
                     "e. unreadable front matter"}


def matches(line: str, want: object) -> bool:
    if isinstance(want, str):
        return line == want
    prefix, part = want  # type: ignore[misc]
    if not line.startswith(prefix) or part not in line:
        return False
    return line.endswith(FOUND_TAIL) if prefix == FOUND else True


def restore_permissions(root: Path) -> None:
    """Make every entry removable again. os.walk lists a directory only after the loop body
    for its parent ran, so a directory made unreadable here is opened again before it is read."""
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in [*dirnames, *filenames]:
            p = Path(dirpath) / name
            if not p.is_symlink():
                os.chmod(p, 0o700)


def make_shims(shim_root: Path) -> dict[str, str]:
    real_git = shutil.which("git") or "git"
    dirs = {}
    d = shim_root / "git-no-common-dir"
    d.mkdir()
    (d / "git").write_text('#!/bin/sh\n'
                           'for a in "$@"; do [ "$a" = --git-common-dir ] && exit 1; done\n'
                           f'exec "{real_git}" "$@"\n')
    dirs["git-no-common-dir"] = str(d)
    d = shim_root / "find-fails"
    d.mkdir()
    (d / "find").write_text("#!/bin/sh\nexit 1\n")
    dirs["find-fails"] = str(d)
    for d in dirs.values():
        for f in Path(d).iterdir():
            f.chmod(0o755)
    return dirs


def run_ro(shell: str, ro: str, fx: Fx, label: str, cwd: Path | None = None,
           env: dict[str, str] | None = None) -> tuple[str, str, str]:
    """Run the read-only block; check h. and return its last line, stdout and a detail."""
    before = snapshot(fx)
    rc, out, err = run(shell, ro, fx, cwd, env)
    detail = f"rc={rc} stdout={out!r} stderr={err!r}"
    check(f"{label}: h. the read-only block exits 0", rc == 0, detail)
    line = last_line(out)
    check(f"{label}: h. the read-only block prints a last line", bool(line), detail)
    after = snapshot(fx)
    changed = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    check(f"{label}: h. the read-only block leaves every file as it was", not changed,
          f"changed: {[(k, before.get(k), after.get(k)) for k in changed]}")
    left = sorted(x.name for x in (fx.root / "tmp").iterdir())
    check(f"{label}: h. nothing is left in TMPDIR", not left, f"left: {left}")
    return line, out, detail


def scenario(shell: str, ro: str, arch: str, shims: dict[str, str], base_path: str,
             is_root: bool) -> None:
    tag = f"[{shell}]"
    for name, setup, want in CASES:
        if name in NEEDS_PERMISSIONS and is_root:
            continue
        label = f"{tag} {name}"
        path_env = (shims[SHIMS[name]] + os.pathsep + base_path) if name in SHIMS else base_path
        with tempfile.TemporaryDirectory(prefix="vil1264-") as work:
            fx = make_fixture(Path(work), base_path)
            run_env = {**fx.env, "PATH": path_env}
            try:
                setup(fx)
                line, out, detail = run_ro(shell, ro, fx, label, env=run_env)
                check(f"{label}: the read-only block prints the expected last line",
                      matches(line, want), f"want {want!r}\n     got {detail}")
                check(f"{label}: ARCHIVE INCOMPLETE is never beside a success line",
                      not ("ARCHIVE INCOMPLETE" in out and any(s in out for s in SUCCESS)), detail)
                if line.startswith(FOUND):
                    found_then_archive(shell, ro, arch, fx, run_env, label, line)
                else:
                    same_as_archive_block(shell, arch, fx, run_env, label, line)
            finally:
                restore_permissions(fx.root)


def same_as_archive_block(shell: str, arch: str, fx: Fx, env: dict[str, str], label: str,
                          line: str) -> None:
    """g. Where the read-only block finds nothing to archive, the archive block agrees."""
    rc, out, err = run(shell, arch, fx, env=env)
    got = last_line(out)
    detail = f"read-only: {line!r}\n     archive block: rc={rc} {out!r} {err!r}"
    if line.startswith(INCOMPLETE):
        ok = got.startswith(INCOMPLETE)
    else:
        ok = got == line
    check(f"{label}: g. the archive block prints the same outcome", rc == 0 and ok, detail)
    check(f"{label}: g. the archive block archived nothing",
          not re.search(r"^archived( a copy of HANDOFF\.md)?: ", out, re.M), detail)


def found_then_archive(shell: str, ro: str, arch: str, fx: Fx, env: dict[str, str],
                       label: str, line: str) -> None:
    """c. After "handoff found", the archive block archives each file the line names, and the
    read-only block run again agrees."""
    named = [Path(x) for x in line[len(FOUND):-len(FOUND_TAIL)].split("; ")]
    check(f"{label}: c. every file the found line names exists", all(x.is_file() for x in named),
          line)
    contents = {x: x.read_bytes() for x in named if x.is_file()}
    rc, out, err = run(shell, arch, fx, env=env)
    got = last_line(out)
    detail = f"rc={rc} stdout={out!r} stderr={err!r}"
    check(f"{label}: c. the archive block then prints archive complete",
          rc == 0 and got.startswith(COMPLETE), detail)
    archived = [x.read_bytes() for x in fx.done.iterdir()] if fx.done.is_dir() else []
    for x, content in contents.items():
        check(f"{label}: c. {x.name} has a byte-equal copy in _done", content in archived,
              detail)
        if x.name == "HANDOFF.md":
            check(f"{label}: c. HANDOFF.md stays in the worktree", x.is_file(), detail)
        else:
            check(f"{label}: c. {x.name} is no longer in the store", not x.exists(), detail)
    again, _, detail = run_ro(shell, ro, fx, f"{label} (run again)", env=env)
    check(f"{label}: c. the read-only block run again prints archive complete",
          again.startswith(COMPLETE), detail)


def other_outcomes(shell: str, ro: str, arch: str, base_path: str) -> None:
    """f. Outside a git repo, and in the main checkout."""
    tag = f"[{shell}]"
    with tempfile.TemporaryDirectory(prefix="vil1264-") as work:
        fx = make_fixture(Path(work), base_path)
        store_by_name(fx)
        line, _, detail = run_ro(shell, ro, fx, f"{tag} f. the main checkout", cwd=fx.main)
        check(f"{tag} f. the main checkout prints its line", line == MAIN_LINE, detail)
        rc, out, _ = run(shell, arch, fx, cwd=fx.main)
        check(f"{tag} f. g. the archive block agrees in the main checkout",
              last_line(out) == MAIN_LINE, repr(out))
        plain = fx.root / "plain"
        plain.mkdir()
        env = {**fx.env, "GIT_CEILING_DIRECTORIES": str(fx.root)}
        line, _, detail = run_ro(shell, ro, fx, f"{tag} f. outside a git repo", cwd=plain,
                                 env=env)
        check(f"{tag} f. outside a git repo prints its line", line == NOT_REPO, detail)
        rc, out, _ = run(shell, arch, fx, cwd=plain, env=env)
        check(f"{tag} f. g. the archive block agrees outside a git repo",
              last_line(out) == NOT_REPO, repr(out))


def main() -> int:
    skill = Path(sys.argv[1]) if len(sys.argv) > 1 else SKILL_MD
    blocks = step4_blocks(skill.read_text())
    if len(blocks) < 2:
        print(f"FAILED: Step 4 has {len(blocks)} bash block(s); it needs the read-only block "
              "first and the archive block after it")
        return 1
    ro, arch = blocks[0], blocks[1]
    if not ro.startswith(RO_MARKER):
        print(f"FAILED: the first bash block under Step 4 does not start with {RO_MARKER!r}")
        return 1
    if 'mv "$f" "$dest"' not in arch or 'cp "$f" "$dest"' not in arch:
        print("FAILED: the second bash block under Step 4 is not the archive block")
        return 1

    # a. The read-only block holds no write; the same check flags the archive block.
    writes = writes_in(ro)
    check("a. the read-only block holds no command that writes a file", not writes,
          "\n     ".join(writes))
    arch_writes = " ".join(writes_in(arch))
    check("a. the write check is not vacuous: it flags the archive block's mv, cp and mkdir",
          all(f"'{w}'" in arch_writes for w in ("mv", "cp", "mkdir")), arch_writes)
    check("a. the write check flags a redirect to a file",
          bool(writes_in('echo x >"$f"\n')) and bool(writes_in("echo x 2>>log\n"))
          and not writes_in("cmd >/dev/null 2>/dev/null\n"), "")

    shells = [s for s in ("bash", "zsh") if shutil.which(s)]
    base_path = os.environ.get("PATH", "/usr/bin:/bin")
    is_root = hasattr(os, "geteuid") and os.geteuid() == 0
    shim_root = Path(tempfile.mkdtemp(prefix="vil1264-shim-"))
    try:
        shims = make_shims(shim_root)
        for shell in shells:
            scenario(shell, ro, arch, shims, base_path, is_root)
            other_outcomes(shell, ro, arch, base_path)
    finally:
        shutil.rmtree(shim_root, ignore_errors=True)

    if failures:
        print(f"FAILED — {len(failures)} check(s):")
        for f in failures:
            print(f"  - {f}")
        return 1
    skipped = " (permission cases skipped: running as root)" if is_root else ""
    print(f"OK — closeout Step 4 read-only and archive blocks ({len(CASES)} states plus the main "
          f"checkout and outside a repo, under {', '.join(shells)}){skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
