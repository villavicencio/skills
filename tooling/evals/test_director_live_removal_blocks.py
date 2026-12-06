#!/usr/bin/env python3
"""Checks the two blocks of dv:director-mode's "Removing it with its chat still in it" (VIL-1518).

  1. The project-line read: the first ```bash block after the line that starts
     "**Removing it with its chat still in it.**". It prints `REMOVAL: on` only when AGENTS.md or
     CLAUDE.md (in the directory it runs in) has at least one `Finished Manager removal:` line,
     every such line says `remove now` right after the colon, and each of the two files that
     exists was read whole. Anything else prints `REMOVAL: off`, the hold.
  2. The removal: the first ```bash block after the line that starts "3. **The removal.**". It
     reads <worktree path> byte for byte from a quoted here-document, runs
     `orca worktree rm --worktree "path:$W" --force` once, then waits up to 12 times 5 seconds
     for the directory to go (Orca can answer `removing: true` before it has finished).

These checks cut each block from the shipped SKILL.md, never a copy, and run it under bash, which
is required (with no bash on PATH the test fails), and under zsh when it is installed (Claude
Code's Bash tool runs zsh), in an empty directory with a stand-in HOME and PATH:

  the line read, each case a pair of files, the output exactly `REMOVAL: on` or `REMOVAL: off`:
    on   a list marker and more text after; the end of the line; no list marker; a numbered
         marker; an indented `*`; a CRLF line end; CLAUDE.md only; an AGENTS.md with no final
         newline followed by a CLAUDE.md
    off  no files; no such line; another value (`hold`); `remove nowhere`; a mid-line mention;
         an earlier value kept later on a line that says `hold` or `off`; AGENTS.md on and
         CLAUDE.md `hold`; a line split across the two files; and the read failures, each with
         the other file on: AGENTS.md or CLAUDE.md unreadable (skipped when run as root, which
         can read it), CLAUDE.md a directory, CLAUDE.md a broken link. Only a read failure may
         print on stderr (cat's own error), and every other case prints nothing there.
  the removal, with a stand-in `orca` that prints its arguments NUL-terminated and a stand-in
  `sleep` that counts its calls:
    a. inputs: a hostile path (leading space, tab, $HOME, ${HOME}, a backtick and a $()
       command that would each make a file, $(( )), both quotes, backslashes, ;, *, !, ~), a
       command path, a plain path and an empty one each reach `orca` as exactly
       `worktree rm --worktree path:<value> --force`, with nothing on stderr and no file made
    b. the wait: a removal that has finished (the stand-in `orca` removes the directory) sleeps
       0 times; one that finishes on the second sleep sleeps exactly twice; one that never
       finishes sleeps exactly 12 times, each `sleep 5`, and leaves the directory in place; in
       each, `orca` runs exactly once, so the wait never retries the removal
    c. a control, so (a) can't pass vacuously: the command path written into a double-quoted
       assignment (the old form) runs its commands and makes their files

Static checks: each block exists once after its anchor; the removal block names <worktree path>
once, inside its here-document, its orca line is exactly
`orca worktree rm --worktree "path:$W" --force` (no other flag), and it names `orca` nowhere
else.

Every value is hand-written: no real paths or ids. Stdlib only, no network.

    python3 tooling/evals/test_director_live_removal_blocks.py [<another SKILL.md>]

Exits non-zero on any failure. The optional argument is the path of another SKILL.md to test in
place of the shipped one, to prove the test is load-bearing.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_MD = REPO_ROOT / "plugins" / "dv" / "skills" / "director-mode" / "SKILL.md"
LINE_ANCHOR = "**Removing it with its chat still in it.**"
RM_ANCHOR = "3. **The removal.**"
RM_LINE = 'orca worktree rm --worktree "path:$W" --force'

failures: list[str] = []
skipped: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    if not ok:
        failures.append(name + (f"\n     {detail}" if detail else ""))


def bash_block_after(md: str, anchor: str) -> str:
    """The first ```bash block after the one line that starts with `anchor`, before any heading."""
    lines = md.splitlines()
    starts = [i for i, l in enumerate(lines) if l.startswith(anchor)]
    if len(starts) != 1:
        raise SystemExit(f"FAILED: {len(starts)} lines start with {anchor!r} in SKILL.md, not 1")
    body: list[str] = []
    inside = False
    for line in lines[starts[0] + 1:]:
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
    raise SystemExit(f"FAILED: no closed ```bash block after {anchor!r} before the next heading")


ON = "- Finished Manager removal: remove now. More text.\n"
# (want, name, AGENTS.md, CLAUDE.md): None = no file; "UNREADABLE" = mode 000; "DIR" = a
# directory; "BROKENLINK" = a link to nothing.
LINE_CASES = (
    ("on", "a list marker and more text", "# x\n" + ON, None),
    ("on", "the end of the line", "- Finished Manager removal: remove now\n", None),
    ("on", "no list marker", "Finished Manager removal: remove now (x)\n", None),
    ("on", "a numbered marker", "1. Finished Manager removal: remove now, standing\n", None),
    ("on", "an indented *", "  * Finished Manager removal: remove now; x\n", None),
    ("on", "a CRLF line end", "- Finished Manager removal: remove now.\r\n", None),
    ("on", "CLAUDE.md only", None, ON),
    ("on", "AGENTS.md with no final newline, then CLAUDE.md", ON.rstrip("\n"), "# See AGENTS.md\n"),
    ("off", "no files", None, None),
    ("off", "no such line", "- Worktree setup: plain process\n", None),
    ("off", "another value", "- Finished Manager removal: hold\n", None),
    ("off", "remove nowhere", "- Finished Manager removal: remove nowhere\n", None),
    ("off", "a mid-line mention", "- See `Finished Manager removal: remove now` in x\n", None),
    ("off", "an earlier value kept after hold",
     "- Finished Manager removal: hold. Earlier it read Finished Manager removal: remove now.\n",
     None),
    ("off", "an earlier value kept after off",
     "- Finished Manager removal: off; was Finished Manager removal: remove now\n", None),
    ("off", "AGENTS.md on, CLAUDE.md hold", ON, "- Finished Manager removal: hold\n"),
    ("off", "a line split across the files", "x Finished Manager", " removal: remove now\n"),
    ("off", "AGENTS.md unreadable, CLAUDE.md on", "UNREADABLE", ON),
    ("off", "AGENTS.md on, CLAUDE.md unreadable", ON, "UNREADABLE"),
    ("off", "AGENTS.md on, CLAUDE.md a directory", ON, "DIR"),
    ("off", "AGENTS.md on, CLAUDE.md a broken link", ON, "BROKENLINK"),
)
READ_FAILS = ("UNREADABLE", "DIR", "BROKENLINK")


def clear(d: Path) -> None:
    for f in ("AGENTS.md", "CLAUDE.md"):
        fp = d / f
        if fp.is_symlink():
            fp.unlink()
        elif fp.is_dir():
            fp.rmdir()
        elif fp.exists():
            os.chmod(fp, 0o644)
            fp.unlink()


def place(d: Path, name: str, spec) -> None:
    fp = d / name
    if spec is None:
        return
    if spec == "UNREADABLE":
        fp.write_text(ON)
        os.chmod(fp, 0)
    elif spec == "DIR":
        fp.mkdir()
    elif spec == "BROKENLINK":
        fp.symlink_to(d / "nowhere")
    else:
        fp.write_bytes(spec.encode())


def line_read(shell: str, block: str, root: Path) -> None:
    tag = f"[{Path(shell).name}] line read"
    d = root / "repo"
    d.mkdir(exist_ok=True)
    env = {"HOME": str(root / "home"), "PATH": "/usr/bin:/bin", "LC_ALL": "C"}
    as_root = hasattr(os, "geteuid") and os.geteuid() == 0
    for want, name, agents, claude in LINE_CASES:
        if as_root and "UNREADABLE" in (agents, claude):
            skipped.append(f"{tag}: {name} (root can read a mode-000 file)")
            continue
        clear(d)
        place(d, "AGENTS.md", agents)
        place(d, "CLAUDE.md", claude)
        p = subprocess.run([shell, "-c", block], cwd=d, env=env, capture_output=True, text=True,
                           timeout=30)
        clear(d)
        fails = agents in READ_FAILS or claude in READ_FAILS
        check(f"{tag}: {name} prints REMOVAL: {want}", p.stdout == f"REMOVAL: {want}\n",
              f"stdout {p.stdout!r}, stderr {p.stderr!r}")
        check(f"{tag}: {name} " + ("reports the read failure on stderr" if fails
                                   else "prints nothing on stderr"),
              bool(p.stderr.strip()) == fails, f"stderr {p.stderr!r}")


def hostile() -> str:
    return (" /work/v1 $HOME ${HOME} `touch ran-tick` $(touch ran-paren) $((6*7))"
            " \"dq\" 'sq' a\\b\\\\c ; * ! ~ tab\there  end\\")


COMMANDS = "/work/c $HOME `touch ran-tick` $(touch ran-paren)"
STUB_ORCA = """#!/bin/sh
for a in "$@"; do printf '%s\\0' "$a"; done
if [ -n "$ORCA_REMOVES" ]; then rmdir "$ORCA_REMOVES"; fi
"""
STUB_SLEEP = """#!/bin/sh
printf '%s\\n' "$1" >> "$SLEEP_LOG"
n=$(wc -l < "$SLEEP_LOG" | tr -d ' ')
if [ -n "$REMOVE_AT" ] && [ "$n" -eq "$REMOVE_AT" ]; then rmdir "$TARGET"; fi
"""


def removal(shell: str, block: str, root: Path) -> None:
    tag = f"[{Path(shell).name}] removal"
    stub = root / "stub"
    stub.mkdir(exist_ok=True)
    for name, text in (("orca", STUB_ORCA), ("sleep", STUB_SLEEP)):
        (stub / name).write_text(text)
        os.chmod(stub / name, 0o755)
    cwd, home = root / "cwd", root / "home"

    def run(script: str, extra: dict[str, str]):
        for x in (cwd, home):
            shutil.rmtree(x, ignore_errors=True)
            x.mkdir()
        log = root / "sleep.log"
        log.write_text("")
        env = {"HOME": str(home), "PATH": f"{stub}:/usr/bin:/bin", "LC_ALL": "C",
               "SLEEP_LOG": str(log), **extra}
        p = subprocess.run([shell, "-c", script], cwd=cwd, env=env, capture_output=True,
                           timeout=60)
        made = sorted(str(f.relative_to(root)) for f in (*cwd.rglob("*"), *home.rglob("*")))
        return p, made, log.read_text().split()

    # a. inputs reach orca unchanged
    for label, value in (("a hostile path", hostile()),
                         ("a command path", COMMANDS),
                         ("a plain path", "/work/space/skills/vil-0000-example"),
                         ("an empty path", "")):
        p, made, sleeps = run(block.replace("<worktree path>", value), {})
        args = p.stdout.split(b"\0")[:-1]
        want = [b"worktree", b"rm", b"--worktree", ("path:" + value).encode(), b"--force"]
        check(f"{tag} a. {label} reaches orca unchanged", args == want,
              f"got {args!r}; stderr {p.stderr!r}")
        check(f"{tag} a. {label}: exit 0, nothing on stderr, no file made, no sleep",
              p.returncode == 0 and not p.stderr and not made and not sleeps,
              f"exit {p.returncode}, stderr {p.stderr!r}, made {made}, sleeps {sleeps}")

    # b. the wait
    target = root / "wt dir $HOME"
    for label, extra, want_sleeps, gone in (
            ("a finished removal", {"ORCA_REMOVES": str(target)}, 0, True),
            ("a removal that finishes on the second sleep", {"REMOVE_AT": "2"}, 2, True),
            ("a removal that never finishes", {}, 12, False)):
        if target.exists():
            target.rmdir()
        target.mkdir()
        p, _made, sleeps = run(block.replace("<worktree path>", str(target)),
                               {"TARGET": str(target), **extra})
        once = b"".join(a + b"\0" for a in (b"worktree", b"rm", b"--worktree",
                                           ("path:" + str(target)).encode(), b"--force"))
        check(f"{tag} b. {label} runs orca exactly once", p.stdout == once,
              f"orca saw {p.stdout!r}")
        check(f"{tag} b. {label} sleeps {want_sleeps} times, 5 s each",
              len(sleeps) == want_sleeps and all(s == "5" for s in sleeps),
              f"sleeps {sleeps}; exit {p.returncode}; stderr {p.stderr!r}")
        check(f"{tag} b. {label} " + ("leaves no directory" if gone else "leaves the directory"),
              target.exists() != gone, f"exists {target.exists()}")
        check(f"{tag} b. {label} exits 0 with nothing on stderr",
              p.returncode == 0 and not p.stderr, f"exit {p.returncode}, stderr {p.stderr!r}")
    if target.exists():
        target.rmdir()

    # c. control: the old double-quoted assignment of the command path runs its commands
    old = block.split("\n", 3)
    old_script = 'W="<worktree path>"\n' + old[3] if len(old) == 4 else ""
    p, made, _ = run(old_script.replace("<worktree path>", COMMANDS), {})
    check(f"{tag} c. control: a double-quoted assignment of the command path runs its commands",
          {"cwd/ran-tick", "cwd/ran-paren"} <= set(made), f"files made: {made}")


def main() -> int:
    skill_md = Path(sys.argv[1]) if len(sys.argv) > 1 else SKILL_MD
    md = skill_md.read_text()
    line_block = bash_block_after(md, LINE_ANCHOR)
    rm_block = bash_block_after(md, RM_ANCHOR)
    rm_lines = rm_block.splitlines()
    check("the removal block names <worktree path> once", rm_block.count("<worktree path>") == 1,
          f"found {rm_block.count('<worktree path>')}")
    check("the removal block reads <worktree path> from a quoted here-document",
          rm_lines[:3] == ["IFS= read -r W <<'VALUES'", "<worktree path>", "VALUES"],
          "\n     ".join(rm_lines[:3]))
    orca = [l for l in rm_lines if l.lstrip().startswith("orca ")]
    check("the removal block runs orca once, exactly as " + RM_LINE, orca == [RM_LINE],
          "\n     ".join(orca))
    named = len(re.findall(r"\borca\b", rm_block))
    check("the removal block names orca nowhere else (no retry in the wait)", named == 1,
          f"found {named}")
    bash, zsh = shutil.which("bash"), shutil.which("zsh")
    if not bash:
        raise SystemExit("FAILED: no bash on PATH, so neither block could run")
    shells = [bash] + ([zsh] if zsh else [])
    root = Path(tempfile.mkdtemp(prefix="director-live-removal-")).resolve()
    try:
        for shell in shells:
            line_read(shell, line_block, root)
            removal(shell, rm_block, root)
    finally:
        for p in root.rglob("*"):
            if not p.is_symlink():
                try:
                    os.chmod(p, 0o755 if p.is_dir() else 0o644)
                except OSError:
                    pass
        shutil.rmtree(root, ignore_errors=True)
    for s in skipped:
        print("SKIPPED", s)
    if failures:
        print(f"FAILED: {len(failures)} check(s)")
        for f in failures:
            print("  -", f)
        return 1
    print(f"ok: the line read and the removal block passed under "
          f"{', '.join(Path(s).name for s in shells)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
