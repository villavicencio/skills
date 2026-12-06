#!/usr/bin/env python3
"""Checks the two blocks of dv:director-mode's "Removing it with its chat still in it" (VIL-1518).

  1. The project-line read: the first ```bash block after the line that starts
     "**Removing it with its chat still in it.**". It prints `REMOVAL: on` only when AGENTS.md or
     CLAUDE.md (in the directory it runs in) has at least one `Finished Manager removal:` line,
     every such line says `remove now` right after the colon, and each of the two files that
     exists was read whole. Anything else prints `REMOVAL: off`, the hold.
  2. The final scan and the removal: the first ```bash block after the line that starts
     "4. **The final scan and the removal.**". It reads <worktree path>, <claude pid>,
     <wrapper pid>, <child wrapper pid> and <state log path> byte for byte from a quoted
     here-document; checks that `claude` carries one session value and that the wrapper and the
     child wrapper are Orca wrappers of that session (file name `orca-provider-exec`, `session`
     before the first `--`, a `claude` path right after it, the same value); runs the worktree process scan afresh, its
     lines word for word up to its end, where the wrapper must be the parent of `claude`, the
     child wrapper its child, only those three count as the session's, and any other descendant
     of `claude`, any other process in the worktree, or a process lsof can't read fails it; only
     on `RESULT: pass` adds `OWED removal <path>: command issued <time>` to the state log and runs
     `orca worktree rm --worktree "path:$W" --force` once; then waits up to 12 times 5 seconds
     for the directory to go. Anything else prints `NOT REMOVED: <why>`.

These checks cut each block from the shipped SKILL.md, never a copy, and run it under bash, which
is required (with no bash on PATH the test fails), and under zsh when it is installed (Claude
Code's Bash tool runs zsh), in a scratch directory with a stand-in HOME and PATH:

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
  the removal block's inputs (its here-document alone runs, with a probe): hostile values
    (leading space, tab, $HOME, ${HOME}, a backtick and a $() command that would each make a
    file, $(( )), both quotes, backslashes, ;, *, !, ~), command values, plain values and each
    value empty in turn reach their variables unchanged, with nothing on stderr and no file made;
    a control: the old double-quoted assignment of the command values runs them
  the removal block with real processes (macOS only, where it runs: `ps -axo` and /usr/sbin/lsof
  as on hal; elsewhere these are reported as skipped), a stand-in `orca` that prints its
  arguments and notes whether the command-issued line was already in the state log, and a
  stand-in `sleep` that counts its calls. The stand-in session is three perl processes named as
  `ps` shows the real ones on hal: a parent wrapper (`/x/bin/orca-provider-exec ... session ...
  -- /x/bin/claude --session-id=<id>`, working directory elsewhere), its child `/x/bin/claude`
  (working directory: the worktree) and that one's child wrapper (working directory: /), each
  with the same session value:
    removed  only the session's three processes (the command runs once, logged before it runs,
             the path byte for byte, 0 sleeps); a removal that finishes on the second sleep (2
             sleeps); one that never finishes (12 sleeps of 5, the directory left); the child
             wrapper inside the worktree; `claude` with no child wrapper (an empty line)
    kept     an extra descendant of `claude` in the worktree; one outside it; a child of the
             child wrapper; `claude` outside the worktree; a child wrapper with another session
             value, another file name, no `session` subcommand, `session` after `--`, or no
             `claude` path right after `--` (one later on its line); `claude` with two session
             values; no state log; a state log that can't be written (skipped as root); the child
             wrapper left out; the child wrapper named as the parent; the parent named as the
             child, with and without a real child wrapper; a pid that is not a number; no
             wrapper pid; a process the scan can't attribute (a stand-in `lsof` leaves it out, so
             the scan prints `UNREADABLE`); another process in the worktree; an unrelated
             process named as the child wrapper or as `claude`; a worktree path that doesn't
             exist. Each prints `NOT REMOVED` with its reason, writes no command-issued line and
             never runs `orca`

Static checks: each block exists once after its anchor; the removal block names each placeholder
once, inside its here-document; its orca line is exactly
`orca worktree rm --worktree "path:$W" --force` (no other flag) and it names `orca` nowhere else;
and its scan lines from `BEGIN` up to `END` are the worktree process scan's, word for word.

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
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_MD = REPO_ROOT / "plugins" / "dv" / "skills" / "director-mode" / "SKILL.md"
LINE_ANCHOR = "**Removing it with its chat still in it.**"
RM_ANCHOR = "4. **The final scan and the removal.**"
SCAN_ANCHOR = "**The worktree process scan.**"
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


def hostile(i: int) -> str:
    return (f" /work/v{i} $HOME ${{HOME}} `touch ran-{i}-tick` $(touch ran-{i}-paren) $((6*7))"
            f" \"dq\" 'sq' a\\b\\\\c ; * ! ~ tab\there  end\\")


def commands(i: int) -> str:
    return f"/work/c{i} $HOME `touch ran-{i}-tick` $(touch ran-{i}-paren)"


RM_INPUTS = (("<worktree path>", "W", "/work/space/skills/vil-0000-example"),
             ("<claude pid>", "T", "40000"), ("<wrapper pid>", "P", "39999"),
             ("<child wrapper pid>", "C", "40001"),
             ("<state log path>", "SL", "/work/git/director-state-0000.md"))


def input_part(block: str) -> str:
    """The block's first line through the line that ends its here-document."""
    lines = block.splitlines()
    end = lines.index("VALUES") if "VALUES" in lines else None
    if end is None:
        raise SystemExit("FAILED: the removal block's here-document has no VALUES line")
    return "\n".join(lines[: end + 1]) + "\n"


def inputs(shell: str, block: str, root: Path) -> None:
    """a. Each value reaches its variable byte for byte (only the input part runs)."""
    tag = f"[{Path(shell).name}] removal inputs"
    part = input_part(block)
    cwd, home = root / "cwd", root / "home"

    def run(script: str, fills):
        for x in (cwd, home):
            shutil.rmtree(x, ignore_errors=True)
            x.mkdir()
        for ph, _var, value in fills:
            script = script.replace(ph, value)
        script += "printf '%s\\0'" + "".join(f' "${var}"' for _ph, var, _v in fills) + "\n"
        p = subprocess.run([shell, "-c", script], cwd=cwd, capture_output=True, timeout=30,
                           env={"HOME": str(home), "PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        made = sorted(str(f.relative_to(root)) for f in (*cwd.rglob("*"), *home.rglob("*")))
        return p, made

    sets = [("hostile values", [(ph, v, hostile(i)) for i, (ph, v, _x) in enumerate(RM_INPUTS)]),
            ("command values", [(ph, v, commands(i)) for i, (ph, v, _x) in enumerate(RM_INPUTS)]),
            ("plain values", list(RM_INPUTS))]
    for j, (ph, _v, _x) in enumerate(RM_INPUTS):
        sets.append((f"{ph} empty", [(q, v, "" if k == j else x)
                                     for k, (q, v, x) in enumerate(RM_INPUTS)]))
    for label, fills in sets:
        p, made = run(part, fills)
        want = b"".join(v.encode() + b"\0" for _ph, _var, v in fills)
        check(f"{tag}: {label} reach their variables unchanged, nothing on stderr, nothing run",
              p.returncode == 0 and not p.stderr and not made and p.stdout == want,
              f"exit {p.returncode}, stderr {p.stderr!r}, made {made}")
    # control: the old double-quoted assignment of the same variables runs the command values
    old = "; ".join(f'{var}="{ph}"' for ph, var, _v in RM_INPUTS) + "\n"
    _p, made = run(old, sets[1][1])
    check(f"{tag}: control: a double-quoted assignment of the command values runs them",
          {"cwd/ran-0-tick", "cwd/ran-0-paren"} <= set(made), f"files made: {made}")


STUB_ORCA = """#!/bin/sh
for a in "$@"; do printf '%s\\0' "$a"; done
if grep -q 'command issued' "$STATE_LOG"; then echo logged >> "$ORCA_SAW"; else echo unlogged >> "$ORCA_SAW"; fi
if [ -n "$ORCA_REMOVES" ]; then rmdir "$ORCA_REMOVES"; fi
"""
# A stand-in `lsof` that leaves one process out of the real lsof's output, as when lsof can't read
# it: the scan then can't attribute that process.
STUB_LSOF = r"""#!/bin/sh
out=$(/usr/sbin/lsof "$@") || exit $?
printf '%s\n' "$out" | awk -v h="p$LSOF_HIDE" '/^p/ { k = ($0 == h) } !k'
"""
STUB_SLEEP = """#!/bin/sh
printf '%s\\n' "$1" >> "$SLEEP_LOG"
n=$(wc -l < "$SLEEP_LOG" | tr -d ' ')
if [ -n "$REMOVE_AT" ] && [ "$n" -eq "$REMOVE_AT" ]; then rmdir "$TARGET"; fi
"""


def ps_table() -> dict[int, tuple[int, str]]:
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True).stdout
    rows = {}
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) >= 2:
            rows[int(parts[0])] = (int(parts[1]), parts[2] if len(parts) > 2 else "")
    return rows


def descendants(pid: int) -> list[int]:
    rows, found, todo = ps_table(), [], [pid]
    while todo:
        cur = todo.pop()
        for q, (pp, _c) in rows.items():
            if pp == cur and q not in found:
                found.append(q)
                todo.append(q)
    return found


# The stand-in session: a perl process named like Orca's parent wrapper starts one named like
# `claude` (working directory: the worktree), which starts one named like the child wrapper
# (working directory: /), each with the session value on its command line, as `ps` shows the
# real ones on hal. MODE adds what a case needs.
TREE = r"""
my ($role, $W, $away, $mode) = @ARGV[0..3];
my $perl = "/usr/bin/perl"; my $me = $0;
my $sv = "--session-id=0000aaaa-0000-4000-8000-000000000000";
sub kid { my ($dir, @cmd) = @_; my $p = fork; if (!$p) { chdir $dir; exec {$cmd[0]} @cmd[1..$#cmd]; exit 1 } return $p }
if ($role eq "P") {
  kid($mode eq "t-away" ? $away : $W, $perl, "/x/bin/claude", $me, "T", $W, $away, $mode, $sv,
      $mode eq "t-two-values" ? ("--resume=bbbb0000-0000-4000-8000-000000000000") : ());
  sleep 300 }
if ($role eq "T") {
  my $csv = $mode eq "c-other-session" ? "--session-id=ffff0000-0000-4000-8000-000000000000" : $sv;
  my $name = $mode eq "c-other-name" ? "/x/bin/provider-exec" : "/x/bin/orca-provider-exec";
  my @tail = $mode eq "c-no-session" ? ("stdin-end-and-sigterm", "--", "/x/bin/claude", $csv)
    : $mode eq "c-session-after" ? ("stdin-end-and-sigterm", "--", "/x/bin/claude", "session", $csv)
    : $mode eq "c-no-claude" ? ("session", "stdin-end-and-sigterm", "--", "/x/bin/other", "--add-dir=/x/claude", $csv)
    : ("session", "stdin-end-and-sigterm", "--", "/x/bin/claude", $csv);
  kid($mode eq "c-in-wt" ? $W : "/", $perl, $name, $me, "C", $W, $away, $mode, @tail) unless $mode eq "no-child";
  kid($W, "/bin/sleep", "/bin/sleep", "300") if $mode eq "extra";
  kid("/", "/bin/sleep", "/bin/sleep", "300") if $mode eq "extra-outside";
  sleep 300 }
if ($role eq "C") {
  kid("/", "/bin/sleep", "/bin/sleep", "300") if $mode eq "c-grandchild";
  sleep 300 }
"""


def behaviour(shell: str, block: str, root: Path) -> None:
    """b. Identity, the final scan, the command-issued line, the command and the wait, with
    real processes."""
    tag = f"[{Path(shell).name}] removal"
    stub = root / "stub"
    stub.mkdir(exist_ok=True)
    for name, text in (("orca", STUB_ORCA), ("sleep", STUB_SLEEP)):
        (stub / name).write_text(text)
        os.chmod(stub / name, 0o755)
    hide = root / "stub-lsof"
    hide.mkdir(exist_ok=True)
    (hide / "lsof").write_text(STUB_LSOF)
    os.chmod(hide / "lsof", 0o755)
    tree = root / "tree.pl"
    tree.write_text(TREE)
    wt = root / "wt dir $HOME 'q'"
    away = root / "away"
    away.mkdir(exist_ok=True)
    slog = root / "director-state-test.md"
    saw, sleeps_log = root / "orca-saw.txt", root / "sleeps.txt"
    tops: list[subprocess.Popen] = []

    def session(mode: str) -> tuple[int, int, int | None]:
        """(wrapper, claude, child wrapper) pids of a new stand-in session (no child wrapper in
        mode no-child)."""
        top = subprocess.Popen(["/x/bin/orca-provider-exec", str(tree), "P", str(wt), str(away), mode,
                                "session", "stdin-end-and-sigterm", "--", "/x/bin/claude",
                                "--session-id=0000aaaa-0000-4000-8000-000000000000"],
                               executable="/usr/bin/perl", cwd=away)
        tops.append(top)
        for _ in range(50):
            time.sleep(0.1)
            rows = ps_table()
            t_ = [q for q, (pp, c) in rows.items() if pp == top.pid and "/x/bin/claude" in c.split()[0]]
            if t_ and mode == "no-child":
                return top.pid, t_[0], None
            if t_:
                c_ = [q for q, (pp, c) in rows.items() if pp == t_[0] and c.split()[0].startswith("/x/bin/")]
                if c_ and (mode not in ("extra", "extra-outside") or len([q for q, (pp, _c) in rows.items() if pp == t_[0]]) == 2) \
                        and (mode != "c-grandchild" or any(pp == c_[0] for pp, _c in rows.values())):
                    return top.pid, t_[0], c_[0]
        raise SystemExit("FAILED: the stand-in session did not start")

    def stop() -> None:
        for top in tops:
            for q in descendants(top.pid):
                try:
                    os.kill(q, 9)
                except OSError:
                    pass
            top.kill()
            top.wait()
        tops.clear()

    def other() -> int:
        pr = subprocess.Popen(["/bin/sleep", "300"], cwd=wt)
        tops.append(pr)
        time.sleep(0.2)
        return pr.pid

    def run(vals: dict[str, str], extra: dict[str, str], log_mode: str = "file"):
        slog.unlink(missing_ok=True)
        if log_mode in ("file", "readonly"):
            slog.write_text("OWED removal x: prepared\n")
            if log_mode == "readonly":
                os.chmod(slog, 0o444)
        for f in (saw, sleeps_log):
            f.write_text("")
        full = {"<worktree path>": str(wt), "<state log path>": str(slog), **vals}
        script = block
        for ph, v in full.items():
            script = script.replace(ph, v)
        env = {"HOME": str(root / "home"), "LC_ALL": "C",
               "PATH": f"{stub}:/usr/bin:/bin:/usr/sbin:/sbin", "STATE_LOG": str(slog),
               "ORCA_SAW": str(saw), "SLEEP_LOG": str(sleeps_log), "TARGET": str(wt), **extra}
        pr = subprocess.run([shell, "-c", script], cwd=root, env=env, capture_output=True, text=True,
                            timeout=120)
        log = slog.read_text() if slog.exists() else ""
        if slog.exists():
            os.chmod(slog, 0o644)
        issued = [l for l in log.splitlines() if l.startswith(f"OWED removal {wt}: command issued ")]
        return pr, issued, saw.read_text().split(), sleeps_log.read_text().split()

    def ids(pw: int, tc: int, cw) -> dict[str, str]:
        return {"<wrapper pid>": str(pw), "<claude pid>": str(tc),
                "<child wrapper pid>": "" if cw is None else str(cw)}

    def not_removed(label: str, why: str, res, kept: bool = True) -> None:
        pr, issued, orca, _ = res
        check(f"{tag}: {label} removes nothing", "NOT REMOVED" in pr.stdout and not orca
              and not issued and "COMMAND ISSUED" not in pr.stdout and (wt.exists() or not kept),
              f"stdout {pr.stdout[-400:]!r}; orca {orca}; issued {issued}")
        check(f"{tag}: {label} says why ({why})", why in pr.stdout, f"stdout {pr.stdout[-400:]!r}")

    def removed(label: str, res, sleeps_want: int, gone: bool) -> None:
        pr, issued, orca, sleeps = res
        check(f"{tag}: {label} issues the command once, logged before it runs",
              "COMMAND ISSUED" in pr.stdout and orca == ["logged"] and len(issued) == 1,
              f"stdout {pr.stdout[-400:]!r}; orca {orca}; issued {issued}; stderr {pr.stderr[-200:]!r}")
        check(f"{tag}: {label} sleeps {sleeps_want} times, 5 s each, and "
              + ("leaves no directory" if gone else "leaves the directory"),
              len(sleeps) == sleeps_want and all(s == "5" for s in sleeps) and wt.exists() != gone,
              f"sleeps {sleeps}; exists {wt.exists()}")

    scan_fail = "final scan did not pass"
    not_wrapper = "is not the session's Orca wrapper"
    try:
        # removed: only the session's three processes, the removal finishing at once, in two
        # sleeps, or never; and the child wrapper inside the worktree
        for label, mode, extra, n, gone in (
                ("only the session's processes", "plain", "remove", 0, True),
                ("a removal that finishes on the second sleep", "plain", {"REMOVE_AT": "2"}, 2, True),
                ("a removal that never finishes", "plain", {}, 12, False),
                ("the child wrapper inside the worktree", "c-in-wt", "remove", 0, True),
                ("claude with no child wrapper (an empty line)", "no-child", "remove", 0, True)):
            wt.mkdir(exist_ok=True)
            pw, tc, cw = session(mode)
            res = run(ids(pw, tc, cw), {"ORCA_REMOVES": str(wt)} if extra == "remove" else extra)
            removed(label, res, n, gone)
            if label == "only the session's processes":
                args = res[0].stdout.split("COMMAND ISSUED\n", 1)[-1].split("\0")[:5]
                check(f"{tag}: the path reaches orca byte for byte",
                      args == ["worktree", "rm", "--worktree", f"path:{wt}", "--force"], f"got {args!r}")
            stop()
        if wt.exists():
            wt.rmdir()
        wt.mkdir()
        # kept: what may not remain, and identities that don't hold
        for label, mode, why in (
                ("an extra descendant of claude in the worktree", "extra", scan_fail),
                ("a descendant of claude outside the worktree", "extra-outside", scan_fail),
                ("a child of the child wrapper", "c-grandchild", scan_fail),
                ("claude outside the worktree", "t-away", scan_fail),
                ("a child wrapper with another session value", "c-other-session", not_wrapper),
                ("a child wrapper with another file name", "c-other-name", not_wrapper),
                ("a child wrapper with no session subcommand", "c-no-session", not_wrapper),
                ("a child wrapper whose session subcommand comes after --", "c-session-after", not_wrapper),
                ("a child wrapper with no claude path right after -- (one later)", "c-no-claude",
                 not_wrapper),
                ("claude with two session values", "t-two-values", "no single session value")):
            pw, tc, cw = session(mode)
            not_removed(label, why, run(ids(pw, tc, cw), {}))
            stop()
        pw, tc, cw = session("plain")
        not_removed("no state log", "no state log", run(ids(pw, tc, cw), {}, log_mode="none"))
        if not (hasattr(os, "geteuid") and os.geteuid() == 0):
            not_removed("a state log that can't be written", "can't be written",
                        run(ids(pw, tc, cw), {}, log_mode="readonly"))
        else:
            skipped.append(f"{tag}: a state log that can't be written (root can write it)")
        not_removed("the child wrapper left out", scan_fail, run(ids(pw, tc, None), {}))
        not_removed("the child wrapper named as the parent", scan_fail, run(ids(cw, tc, cw), {}))
        not_removed("the parent wrapper named as the child", scan_fail, run(ids(pw, tc, pw), {}))
        not_removed("a claude pid that is not a number", "not a number", run(ids(pw, "12x", cw), {}))
        not_removed("no wrapper pid", "missing", run({**ids(pw, tc, cw), "<wrapper pid>": ""}, {}))
        h = subprocess.Popen(["/bin/sleep", "300"], cwd=away)
        tops.append(h)
        time.sleep(0.2)
        not_removed("a process the scan can't attribute (lsof can't read it)", f"UNREADABLE {h.pid}",
                    run(ids(pw, tc, cw), {"LSOF_HIDE": str(h.pid),
                                          "PATH": f"{hide}:{stub}:/usr/bin:/bin:/usr/sbin:/sbin"}))
        o = other()
        not_removed("another process in the worktree", scan_fail, run(ids(pw, tc, cw), {}))
        not_removed("an unrelated process named as the child wrapper",
                    "is not the session's Orca wrapper", run(ids(pw, tc, o), {}))
        not_removed("an unrelated process named as claude", "no single session value",
                    run(ids(pw, o, cw), {}))
        stop()
        wt.rmdir()
        pw, tc, cw = session("plain")
        not_removed("a worktree path that doesn't exist", "can't run", run(ids(pw, tc, cw), {}),
                    kept=False)
        wt.mkdir()
        stop()
        pw, tc, cw = session("no-child")
        not_removed("the parent wrapper named as the child of a claude with none", scan_fail,
                    run(ids(pw, tc, pw), {}))
        stop()
    finally:
        stop()
        if wt.exists():
            wt.rmdir()


def main() -> int:
    skill_md = Path(sys.argv[1]) if len(sys.argv) > 1 else SKILL_MD
    md = skill_md.read_text()
    line_block = bash_block_after(md, LINE_ANCHOR)
    rm_block = bash_block_after(md, RM_ANCHOR)
    scan_block = bash_block_after(md, SCAN_ANCHOR)
    part = input_part(rm_block)
    for ph, _var, _v in RM_INPUTS:
        n = rm_block.count(ph)
        check(f"the removal block names {ph} once, in its here-document", n == 1 and ph in part,
              f"found {n}")
    check("the removal block reads its values from a quoted here-document",
          part.splitlines()[0] == "{ IFS= read -r W; IFS= read -r T; IFS= read -r P; "
          "IFS= read -r C; IFS= read -r SL; } <<'VALUES'", part.splitlines()[0])
    rm_lines = rm_block.splitlines()
    orca = [l for l in rm_lines if l.lstrip().startswith("orca ")]
    check("the removal block runs orca once, exactly as " + RM_LINE, orca == [RM_LINE],
          "\n     ".join(orca))
    named = len(re.findall(r"(?<![\w-])orca(?![\w-])", rm_block))
    check("the removal block names orca nowhere else (no retry in the wait)", named == 1,
          f"found {named}")

    def scan_body(block: str) -> list[str]:
        ls = block.splitlines()
        b = next((i for i, l in enumerate(ls) if l.startswith("  BEGIN {")), None)
        e = next((i for i, l in enumerate(ls) if l.startswith("  END {")), None)
        return ls[b:e] if b is not None and e is not None else []
    body = scan_body(rm_block)
    check("the removal block's final scan is the worktree process scan's, word for word, up to "
          "its end", body and body == scan_body(scan_block),
          f"{len(body)} lines vs {len(scan_body(scan_block))}")
    bash, zsh = shutil.which("bash"), shutil.which("zsh")
    if not bash:
        raise SystemExit("FAILED: no bash on PATH, so neither block could run")
    shells = [bash] + ([zsh] if zsh else [])
    live = sys.platform == "darwin" and Path("/usr/sbin/lsof").exists()
    root = Path(tempfile.mkdtemp(prefix="director-live-removal-")).resolve()
    try:
        for shell in shells:
            line_read(shell, line_block, root)
            inputs(shell, rm_block, root)
            if live:
                behaviour(shell, rm_block, root)
        if not live:
            skipped.append("the removal block's scan and command with real processes: they run "
                           "on macOS only (ps -axo and lsof as on hal)")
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
