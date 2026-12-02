#!/usr/bin/env python3
"""Runs dv:director-mode's own note's session check on hand-written fixtures (VIL-1386).

The Director's lookup finds the newest closeout note for a worktree's branch, whoever wrote it.
"The note's session check" keeps an older session's note from standing for a later session that
ended with no note of its own: the note's `Session:` line names the session that wrote it, and a
transcript in the worktree's transcript folder changed at or after the note, other than that
session's, is a later session. These checks run the fenced bash block the skill ships under
"#### The note's session check", never a copy, under a stand-in HOME, with transcripts that are
empty files whose modification times are set here (the block reads no transcript's contents):

  a. the older-note case: session A's note, A's transcript changed after it (its own closing
     turn), and a later session B with no note changed after it too: RESULT: later session
     (exit 1), B listed as LATER, A not
  b. the note counts (RESULT: pass, exit 0) when only its own session changed after it, with an
     engineer session that ended before the note in the same folder
  c. a note with no Session line (written before the line existed) and one whose line reads
     `unknown`: one transcript changed at or after the note passes only when the file was created
     before the note (a later session's file, created after it, is LATER), and two or more are
     all LATER; on a system that gives no file creation time, the one-transcript case can't run
  d. the block can't run (RESULT: cannot run, exit 2): no transcript folder, the named session
     with no transcript there, no Session line and no transcript changed after the note, a file
     name with no time, a first line that is not a CLOSEOUT NOTE header, a Session value that is
     not an id, a relative worktree path, and a transcript entry that is a symlink
  e. a transcript changed at the note's own second counts as at or after it

What it proves: the block's decision for each case, as shipped. What it can't: that Claude Code
sets CLAUDE_CODE_SESSION_ID in every session that runs dv:closeout (observed in 2.1.332 on hal
only), that a session's transcript is touched after its note is saved, or that the Director runs
the block where the skill says to. Each run takes only one of case c's two branches: the
creation-time cases where files have a creation time (macOS), the cannot-run case where they
don't (CI's Linux).

Stdlib only, no network.

    python3 tooling/evals/test_director_note_session.py [path/to/SKILL.md]

Exits non-zero on any failure. The optional path lets you prove the test is load-bearing: point
it at another SKILL.md (the pre-change one has no such block) and it fails.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_MD = REPO_ROOT / "plugins" / "dv" / "skills" / "director-mode" / "SKILL.md"
ANCHOR = "#### The note's session check"
PLACEHOLDERS = ("<worktree path>", "<note path>")

W = "/work/space/skills/vil-0000-example"
FOLDER = re.sub(r"[^A-Za-z0-9]", "-", W)
A = "00000000-0000-4000-8000-00000000000a"
B = "00000000-0000-4000-8000-00000000000b"
E = "00000000-0000-4000-8000-00000000000e"
# The note's time: an hour from now, so every fixture file is created before the note, except
# where a case sets it an hour ago (a later session's transcript created after the note).
FUTURE = int(time.time()) + 3600
PAST = int(time.time()) - 3600
BIRTHTIME = hasattr(os.stat(__file__), "st_birthtime")


def stamp(t: int) -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(t))
HEADER = f"CLOSEOUT NOTE from fix/vil-0000-example at {W}, 2026-12-01 04:00 PST"

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    if not ok:
        failures.append(name + (f"\n     {detail}" if detail else ""))


def the_block(md: str) -> str:
    """Return the first ```bash block after the heading that starts the check."""
    lines = md.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip() == ANCHOR), None)
    if start is None:
        raise SystemExit(f"FAILED: no heading {ANCHOR!r} in the SKILL.md")
    body: list[str] = []
    inside = False
    for line in lines[start + 1:]:
        if not inside and re.match(r"^#{1,4} ", line):
            break
        m = re.match(r"^```(\w*)\s*$", line)
        if not inside and m and m.group(1) == "bash":
            inside = True
            continue
        if inside and m and not m.group(1):
            return "\n".join(body) + "\n"
        if inside:
            body.append(line)
    raise SystemExit(f"FAILED: no closed ```bash block under {ANCHOR}")


def setup(home: Path, transcripts: dict[str, int] | None, note_lines: list[str] | None,
          note_name: str | None = None, folder: str = FOLDER, note_t: int = FUTURE) -> Path:
    """Write the transcripts (id -> seconds after the note) and the note; return the note path."""
    shutil.rmtree(home / ".claude", ignore_errors=True)
    shutil.rmtree(home / "closeouts", ignore_errors=True)
    (home / ".claude" / "projects").mkdir(parents=True)
    if transcripts is not None:
        d = home / ".claude" / "projects" / folder
        d.mkdir()
        for sid, offset in transcripts.items():
            p = d / f"{sid}.jsonl"
            p.write_text("")
            os.utime(p, (note_t + offset, note_t + offset))
    (home / "closeouts").mkdir()
    note = home / "closeouts" / (note_name or f"fix%2Fvil-0000-example.{stamp(note_t)}.txt")
    if note_lines is not None:
        note.write_text("\n".join(note_lines) + "\n")
    return note


def run(shell: str, block: str, home: Path, note: Path, worktree: str = W):
    script = block.replace("<worktree path>", worktree).replace("<note path>", str(note))
    env = {"HOME": str(home), "PATH": os.environ.get("PATH", "/usr/bin:/bin")}
    return subprocess.run([shell, "-c", script], capture_output=True, text=True, env=env,
                          cwd=str(home), timeout=60)


def expect(name: str, r, result: str, code: int, later: tuple[str, ...] | None = None,
           reason: str | None = None) -> None:
    out = r.stdout
    last = [l for l in out.splitlines() if l.startswith("RESULT:")]
    check(f"{name}: {result}", bool(last) and last[-1].startswith(result),
          f"got {out!r} {r.stderr!r}")
    check(f"{name}: exit {code}", r.returncode == code, f"got {r.returncode}")
    if later is not None:
        got = tuple(sorted(l.split()[1] for l in out.splitlines() if l.startswith("LATER ")))
        check(f"{name}: LATER {later}", got == tuple(sorted(later)), f"got {got}")
    if reason is not None:
        check(f"{name}: reason names {reason!r}", reason in out, f"got {out!r}")


def scenario(shell: str, block: str, home: Path) -> None:
    tag = Path(shell).name
    with_a = [HEADER, f"Session: {A}", "Worktree: safe to delete, by these checks"]
    legacy = [HEADER, "Worktree: safe to delete, by these checks"]
    unknown = [HEADER, "Session: unknown", "Worktree: safe to delete, by these checks"]

    # a. the older-note case
    note = setup(home, {A: 30, B: 600, E: -600}, with_a)
    expect(f"{tag} a. older note, later session B with no note", run(shell, block, home, note),
           "RESULT: later session", 1, later=(B,))
    note = setup(home, {A: -3600, B: 600}, with_a)
    expect(f"{tag} a. A's own transcript older than its note still finds B",
           run(shell, block, home, note), "RESULT: later session", 1, later=(B,))

    # b. the note counts
    note = setup(home, {A: 30, E: -600}, with_a)
    expect(f"{tag} b. only the note's own session after it", run(shell, block, home, note),
           "RESULT: pass", 0, later=())

    # c. no Session line, or unknown
    for label, lines in (("no Session line", legacy), ("Session: unknown", unknown)):
        note = setup(home, {A: 30, E: -600}, lines)
        if BIRTHTIME:
            expect(f"{tag} c. {label}, one transcript after the note, created before it",
                   run(shell, block, home, note), "RESULT: pass", 0, later=())
            # The note's writer left no transcript here; B, created after the note, is later.
            note = setup(home, {B: 600}, lines, note_t=PAST)
            expect(f"{tag} c. {label}, the one transcript was created after the note",
                   run(shell, block, home, note), "RESULT: later session", 1, later=(B,))
        else:
            expect(f"{tag} c. {label}, one transcript after the note, no creation time",
                   run(shell, block, home, note), "RESULT: cannot run", 2,
                   reason="no file creation time")
        note = setup(home, {A: 30, B: 600, E: -600}, lines)
        expect(f"{tag} c. {label}, two transcripts after the note", run(shell, block, home, note),
               "RESULT: later session", 1, later=(A, B))

    # d. can't run
    note = setup(home, None, with_a)
    expect(f"{tag} d. no transcript folder", run(shell, block, home, note), "RESULT: cannot run",
           2, reason="can't list the transcript folder")
    note = setup(home, {B: 600}, with_a)
    expect(f"{tag} d. the note's session has no transcript", run(shell, block, home, note),
           "RESULT: cannot run", 2, reason="has no transcript")
    note = setup(home, {A: -30}, legacy)
    expect(f"{tag} d. no Session line and nothing changed after the note",
           run(shell, block, home, note), "RESULT: cannot run", 2, reason="can't be found")
    note = setup(home, {A: 30}, with_a, note_name="fix%2Fvil-0000-example.txt")
    expect(f"{tag} d. a file name with no time", run(shell, block, home, note),
           "RESULT: cannot run", 2, reason="no YYYYMMDDTHHMMSSZ time")
    note = setup(home, {A: 30}, ["not a header", f"Session: {A}"])
    expect(f"{tag} d. a first line that is not a header", run(shell, block, home, note),
           "RESULT: cannot run", 2, reason="not a CLOSEOUT NOTE header")
    note = setup(home, {A: 30}, [HEADER, "Session: $(touch tick)"])
    expect(f"{tag} d. a Session value that is not an id", run(shell, block, home, note),
           "RESULT: cannot run", 2, reason="not a session id")
    check(f"{tag} d. nothing in the Session value ran", not (home / "tick").exists())
    note = setup(home, {A: 30}, with_a)
    expect(f"{tag} d. a relative worktree path", run(shell, block, home, note, worktree="work/x"),
           "RESULT: cannot run", 2, reason="not absolute")
    note = setup(home, {A: 30}, with_a)
    link = home / ".claude" / "projects" / FOLDER / f"{B}.jsonl"
    link.symlink_to(home / "closeouts")
    expect(f"{tag} d. a transcript entry that is a symlink", run(shell, block, home, note),
           "RESULT: cannot run", 2, reason="not a regular file")

    # e. the note's own second counts as after it
    note = setup(home, {A: 30, B: 0}, with_a)
    expect(f"{tag} e. a later session at the note's own second", run(shell, block, home, note),
           "RESULT: later session", 1, later=(B,))


def main() -> int:
    skill_md = Path(sys.argv[1]) if len(sys.argv) > 1 else SKILL_MD
    block = the_block(skill_md.read_text())
    for ph in PLACEHOLDERS:
        n = block.count(ph)
        check(f"the block names {ph} once", n == 1, f"found {n}")
    check("the block has no $ followed by a digit", not re.search(r"\$[0-9]", block))
    shells = [s for s in (shutil.which("bash"), shutil.which("zsh")) if s]
    if not shells:
        print("FAILED: no bash or zsh on PATH")
        return 1
    home = Path(tempfile.mkdtemp(prefix="note-session-"))
    try:
        for shell in shells:
            scenario(shell, block, home)
    finally:
        shutil.rmtree(home, ignore_errors=True)
    if failures:
        print(f"FAILED: {len(failures)} check(s)")
        for f in failures:
            print("  -", f)
        return 1
    print(f"ok: note's session check passed under {', '.join(Path(s).name for s in shells)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
