#!/usr/bin/env python3
"""Runs dv:director-mode's standing_yes_pairs.py on closeout notes written to a temp folder.

Each note is shaped like a real dv:closeout note (Step 3's format): a CLOSEOUT NOTE header, a
Session line, one Worktree line, the Not checked line, `Standing yes for` lines and the note's
other headings. The script runs as check 1 runs it, `python3 -I standing_yes_pairs.py <note>`, in
a subprocess.

Checked (each name below is printed with ok or FAIL):
  - every loss covered: two build-output losses (one is the real-shaped line closeout's Step 2
    gives as its example, with its `;`) and the reflog-only commits with count, list id and a
    list that holds `;`, print COVERED each, then `RESULT: all covered`, exit 0
  - one loss with no line prints UNCOVERED and `RESULT: uncovered: <that loss>`, exit 1
  - a `Standing yes for` line more than two lines below the Worktree line (under CLEANUP) prints
    COVERED
  - each case the script can't pair ends `RESULT: cannot run (<reason>)` naming that case, prints
    nothing else and exits 2: no Worktree line; two; a verdict of safe to delete, NOT safe to
    delete or not confirmed safe; no space after `Worktree:`; no loss (reflog-only commits: none, or no reflog-only commits,
    alone); a `Standing yes for` line naming a loss not on the Worktree line (a changed entry
    count, per-kind count, fingerprint, kinds hash or list id, or the loss named short); two
    lines for one loss; text of no known shape (an unknown fingerprint, `1 entries`, a directory
    name that isn't build output, words after a loss, the reflog-only commits before a
    build-output loss, a list in parentheses, another loss inside the reflog list); a Worktree
    line that doesn't end `, by these checks`; one name twice; and a bad argument, a missing note
    or a note that isn't UTF-8
  - the joins notes use (`; `, ` / `, ` | `, `, and `, ` and `, `, `), a trailing
    `reflog-only commits: none`, the reflog-only commits alone, `; the first 50:` (with a yes
    line naming the loss short, or in full as the Worktree line names it, list included), a yes line
    that also lists the commits, and CRLF line ends all pair
  - an indented `Standing yes for` line is not one; a control or format character, a line or
    paragraph separator and NEL print as `?`, so splitting the output on any line break gives
    the same lines
  - the script's build-output names are closeout's Step 1 BOL list, a line made with closeout's
    own awk printf format parses as one loss, and closeout's Step 1 still prints
    `<n> commit(s); list id <id>` for the reflog-only commits

Stdlib only, no network.

    python3 tooling/evals/test_standing_yes_pairs.py [path/to/standing_yes_pairs.py]
"""

from __future__ import annotations

import atexit
import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    REPO_ROOT / "plugins/dv/skills/director-mode/scripts/standing_yes_pairs.py"
CLOSEOUT = REPO_ROOT / "plugins/dv/skills/closeout/SKILL.md"

failures: list = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  [{detail}]"))
    if not ok:
        failures.append(name)


VENV = (".venv/ (any depth): 842 entries in 1 directory: 0 same as the main checkout, 842 only "
        "here, 0 different, 0 not examined; fingerprint d4e01f2a714a; kinds hash 011c40dedeb2")
# The example closeout's Step 2 gives for a build-output line, word for word.
PYC = ("__pycache__/ (any depth): 666 entries in 87 directories: 600 same as the main checkout, "
       "66 only here, 0 different, 0 not examined; fingerprint 3f9a0c1e2b7d; kinds hash 8c41d07e5a93")
NODE = ("node_modules/ (any depth): 1 entry in 1 directory: 0 same as the main checkout, 1 only "
        "here, 0 different, 0 not examined; fingerprint 0123456789ab; kinds hash ba9876543210")
REFLOG = "reflog-only commits: 2 commit(s); list id 5f8cc1ecbd9a"
REFLOG_LIST = ("f02fd85 Judge a covering standing yes in its own source; dv 0.81.0; "
               "3518492 Merge remote-tracking branch 'origin/main' into feat/x")

NOT_CHECKED = ("Not checked: tags created inside a submodule; whether a submodule's remote-tracking "
               "refs are current; anything outside git's view of the worktree that refers to it "
               "(editor or tool state, running processes, paths written into other repos' "
               "configuration); an ignored file compared only by content with the main checkout's "
               "copy, not by whether either copy is the one that matters")


def yes(loss: str, words: str = "regenerable ignored output (.venv/, __pycache__/)") -> str:
    return (f'Standing yes for {loss}: "{words}" (memory finished-worktree-removal-standing-yes.md, '
            f"2026-11-21, the date the words give); conditions: its PR merged (Step 1's PR list: "
            f"#168 MERGED into main); still to be met at removal: that this session has ended")


def note(worktree: str | None, yes_lines: list = (), cleanup: list = (), extra_worktree: str | None = None) -> str:
    lines = ["CLOSEOUT NOTE from fix/example at /tmp/example-worktree, 2026-12-03 17:44 PST",
             "Session: 65a17c66-58af-4567-9780-5976301f2456"]
    if worktree is not None:
        lines.append(worktree)
    lines.append(NOT_CHECKED)
    lines += list(yes_lines)
    lines += ["", "WHAT SHIPPED", "EX-1, Example ticket, Done; PR 1 MERGED", "",
              "TICKETS FILED OR CHANGED", "none", "", "NOTICED, NOT FILED", "none", "",
              "WAITING ON David", "none", "", "CLEANUP THE PARENT OWNS"]
    lines += list(cleanup) or ["git -C /tmp/main worktree remove /tmp/example-worktree"]
    if extra_worktree is not None:
        lines.append(extra_worktree)
    lines += ["", "REPLY NEEDED: no", ""]
    return "\n".join(lines)


def wt(losses: str) -> str:
    return f"Worktree: safe once you accept losing: {losses}, by these checks"


TMP = Path(tempfile.mkdtemp(prefix="standing-yes-pairs-test."))
atexit.register(shutil.rmtree, TMP, True)
counter = [0]


def run_text(text: str | bytes) -> tuple:
    counter[0] += 1
    p = TMP / f"fix%2Fexample.20261204T0143{counter[0] % 60:02d}Z-{counter[0]}.txt"
    p.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    return run_args([str(p)])


def run_args(args: list) -> tuple:
    r = subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True,
                       timeout=60)
    return r.returncode, r.stdout.splitlines(), r.stderr


def expect_cannot_run(name: str, text, reason: str) -> None:
    code, out, err = run_text(text) if not isinstance(text, list) else run_args(text)
    ok = (code == 2 and len(out) == 1 and out[-1].startswith("RESULT: cannot run (")
          and out[-1].endswith(")") and reason in out[-1] and not err)
    check(f"cannot run: {name}", ok, f"exit {code}, out {out!r}, err {err!r}")


def expect_all_covered(name: str, text, losses: list) -> None:
    code, out, err = run_text(text)
    ok = (code == 0 and out[-1:] == ["RESULT: all covered"] and len(out) == len(losses) + 1
          and all(out[i].startswith(f"COVERED {loss}: Standing yes for {loss}")
                  for i, loss in enumerate(losses)) and not err)
    check(name, ok, f"exit {code}, out {out!r}, err {err!r}")


# --- the three main results ------------------------------------------------------------------

ALL = note(wt(f"{VENV}; {PYC}; {REFLOG}: {REFLOG_LIST}"),
           [yes(VENV), yes(PYC), yes(REFLOG, "commits reachable only from the reflog that a later "
                                            "commit superseded")])
code, out, err = run_text(ALL)
check("all covered: three losses, each COVERED with its whole line, then RESULT: all covered, exit 0",
      code == 0 and out == [f"COVERED {VENV}: {yes(VENV)}", f"COVERED {PYC}: {yes(PYC)}",
                            f"COVERED {REFLOG}: " + yes(REFLOG, "commits reachable only from the "
                                                        "reflog that a later commit superseded"),
                            "RESULT: all covered"] and not err,
      f"exit {code}, out {out!r}, err {err!r}")
check("all covered: the build-output loss is not split at its own `;`",
      any(line.startswith(f"COVERED {PYC}: ") for line in out), repr(out))

ONE = note(wt(f"{VENV}; {PYC}"), [yes(VENV)])
code, out, err = run_text(ONE)
check("one uncovered: UNCOVERED <loss> and RESULT: uncovered: <loss>, exit 1",
      code == 1 and out == [f"COVERED {VENV}: {yes(VENV)}", f"UNCOVERED {PYC}",
                            f"RESULT: uncovered: {PYC}"] and not err,
      f"exit {code}, out {out!r}, err {err!r}")

code, out, err = run_text(note(wt(f"{VENV}; {PYC}; {REFLOG}")))
check("none covered: each UNCOVERED, the list joined by ` | `, exit 1",
      code == 1 and out == [f"UNCOVERED {VENV}", f"UNCOVERED {PYC}", f"UNCOVERED {REFLOG}",
                            f"RESULT: uncovered: {VENV} | {PYC} | {REFLOG}"],
      f"exit {code}, out {out!r}")

FAR = note(wt(f"{VENV}; {PYC}"), [yes(VENV)],
           cleanup=["no removal command until the note is checked", "", "", yes(PYC)])
lines = FAR.split("\n")
gap = next(i for i, x in enumerate(lines) if x.startswith(f"Standing yes for {PYC}")) - \
      next(i for i, x in enumerate(lines) if x.startswith("Worktree:"))
check("the far-below note's yes line sits more than two lines below the Worktree line", gap > 2,
      f"gap {gap}")
expect_all_covered("a Standing yes for line far below the Worktree line prints COVERED", FAR,
                   [VENV, PYC])

# --- cannot run, one per case ----------------------------------------------------------------

expect_cannot_run("no Worktree line", note(None, [yes(VENV)]), "the note has no Worktree: line")
expect_cannot_run("two Worktree lines", note(wt(VENV), [yes(VENV)], extra_worktree=wt(VENV)),
                  "the note has more than one Worktree: line (lines 3, ")
expect_cannot_run("verdict safe to delete", note("Worktree: safe to delete, by these checks"),
                  "the Worktree verdict is not safe once you accept losing: the line reads Worktree: safe to delete")
expect_cannot_run("verdict NOT safe to delete",
                  note("Worktree: NOT safe to delete: .env (different), by these checks"),
                  "the Worktree verdict is not safe once you accept losing: the line reads Worktree: NOT safe")
expect_cannot_run("verdict not confirmed safe",
                  note(f"Worktree: not confirmed safe: losing {VENV} waits on David's yes, and the "
                       "handoff archive (Step 4) has not run, by these checks", [yes(VENV)]),
                  "the Worktree verdict is not safe once you accept losing: the line reads Worktree: not confirmed")
expect_cannot_run("no space after Worktree:",
                  note(wt(VENV).replace("Worktree: ", "Worktree:"), [yes(VENV)]),
                  "the Worktree verdict is not safe once you accept losing: the line reads Worktree:safe")
expect_cannot_run("no loss: reflog-only commits: none alone",
                  note(wt("reflog-only commits: none")), "no loss on the Worktree line")
expect_cannot_run("no loss: no reflog-only commits alone",
                  note(wt("no reflog-only commits"), [yes(VENV)]), "no loss on the Worktree line")
expect_cannot_run("no loss: nothing between the verdict and its end",
                  note("Worktree: safe once you accept losing: , by these checks"),
                  "no loss on the Worktree line")

NOT_ON = "a Standing yes for line names no loss on the Worktree line word for word (line "
for what, old, new in [("entry count", "842 entries", "841 entries"),
                       ("per-kind count", "842 only here", "841 only here"),
                       ("fingerprint", "d4e01f2a714a", "d4e01f2a714b"),
                       ("kinds hash", "011c40dedeb2", "011c40dedeb3")]:
    expect_cannot_run(f"a yes line naming a changed {what}",
                      note(wt(f"{VENV}; {PYC}"), [yes(VENV.replace(old, new)), yes(PYC)]), NOT_ON)
expect_cannot_run("a yes line naming the loss short (its directory name alone)",
                  note(wt(f"{VENV}; {PYC}"), [yes(".venv/ (any depth)"), yes(PYC)]), NOT_ON + "5: ")
expect_cannot_run("a yes line naming another list id",
                  note(wt(f"{VENV}; {REFLOG}"),
                       [yes(VENV), yes(REFLOG.replace("5f8cc1ecbd9a", "000000000000"))]), NOT_ON)
expect_cannot_run("a yes line for a loss the Worktree line doesn't list",
                  note(wt(VENV), [yes(VENV), yes(PYC)]), NOT_ON + "6: ")
expect_cannot_run("two Standing yes for lines for one loss",
                  note(wt(f"{VENV}; {PYC}"), [yes(VENV), yes(PYC)], cleanup=[yes(VENV)]),
                  "two Standing yes for lines for one loss (lines 5, ")

SHAPE = "the Worktree line holds text that is no loss of a known shape"
expect_cannot_run("an unknown fingerprint",
                  note(wt(VENV.replace("fingerprint d4e01f2a714a", "fingerprint unknown")), [yes(VENV)]),
                  SHAPE)
expect_cannot_run("`1 entries`", note(wt(NODE.replace("1 entry", "1 entries"))), SHAPE)
expect_cannot_run("`2 entry`", note(wt(NODE.replace("1 entry", "2 entry"))), SHAPE)
expect_cannot_run("a directory name that isn't build output",
                  note(wt(VENV.replace(".venv/", "myvenv/"))), SHAPE)
expect_cannot_run("words after a loss", note(wt(f"{VENV} (covered by David's yes)"), [yes(VENV)]),
                  SHAPE + ", at:  (covered by David's yes)")
expect_cannot_run("the reflog-only commits before a build-output loss",
                  note(wt(f"{REFLOG}; {VENV}"), [yes(REFLOG), yes(VENV)]),
                  SHAPE + ", after the reflog-only commits' list id")
expect_cannot_run("the reflog-only commits listed in parentheses",
                  note(wt(f"{VENV}; {REFLOG} (f02fd85, 3518492)"), [yes(VENV), yes(REFLOG)]),
                  SHAPE + ", after the reflog-only commits' list id")
expect_cannot_run("another build-output loss inside the reflog list",
                  note(wt(f"{VENV}; {REFLOG}: {REFLOG_LIST}; {PYC}"), [yes(VENV), yes(REFLOG)]),
                  "the reflog-only commits' list on the Worktree line holds text shaped like another loss")
expect_cannot_run("another reflog loss inside the reflog list",
                  note(wt(f"{VENV}; {REFLOG}: {REFLOG_LIST}; reflog-only commits: 1 commit(s); "
                          "list id 000000000000"), [yes(VENV), yes(REFLOG)]),
                  "the reflog-only commits' list on the Worktree line holds text shaped like another loss")
expect_cannot_run("reflog-only commits with a count of 0",
                  note(wt(f"{VENV}; reflog-only commits: 0 commit(s); list id 5f8cc1ecbd9a")), SHAPE)
expect_cannot_run("a separator with nothing after it", note(wt(f"{VENV}; "), [yes(VENV)]), SHAPE)
expect_cannot_run("a Worktree line that doesn't end `, by these checks`",
                  note(f"Worktree: safe once you accept losing: {VENV}. By these checks.", [yes(VENV)]),
                  "the Worktree line does not end with \", by these checks\"")
expect_cannot_run("one build-output name twice",
                  note(wt(f"{VENV}; {VENV.replace('842 only', '841 only')}")),
                  "the Worktree line names .venv/ more than once")
expect_cannot_run("no argument", [], "usage: standing_yes_pairs.py <note file>")
expect_cannot_run("two arguments", [str(SCRIPT), str(SCRIPT)], "usage: standing_yes_pairs.py <note file>")
expect_cannot_run("an option in place of the note", ["--help"], "usage: standing_yes_pairs.py <note file>")
expect_cannot_run("a missing note", [str(TMP / "no-such-note.txt")], "can't read the note: FileNotFoundError")
expect_cannot_run("a note that isn't UTF-8", ALL.encode("utf-8") + b"\xff\xfe\n", "the note is not UTF-8")

# --- what pairs ------------------------------------------------------------------------------

for sep in ("; ", " / ", " | ", ", and ", " and ", ", "):
    expect_all_covered(f"the join {sep!r} pairs", note(wt(f"{VENV}{sep}{PYC}{sep}{REFLOG}"),
                                                       [yes(VENV), yes(PYC), yes(REFLOG)]),
                       [VENV, PYC, REFLOG])
expect_all_covered("a trailing `reflog-only commits: none` is no loss",
                   note(wt(f"{VENV}; {PYC}; reflog-only commits: none"), [yes(VENV), yes(PYC)]),
                   [VENV, PYC])
expect_all_covered("a trailing `no reflog-only commits` is no loss",
                   note(wt(f"{NODE}; no reflog-only commits"), [yes(NODE)]), [NODE])
expect_all_covered("the reflog-only commits alone",
                   note(wt(f"{REFLOG}: {REFLOG_LIST}"), [yes(REFLOG)]), [REFLOG])
expect_all_covered("`; the first 50:` after the list id",
                   note(wt(f"{VENV}; {REFLOG.replace('2 commit', '60 commit')}; the first 50: {REFLOG_LIST}"),
                        [yes(VENV), yes(REFLOG.replace("2 commit", "60 commit"))]),
                   [VENV, REFLOG.replace("2 commit", "60 commit")])
R60 = REFLOG.replace("2 commit", "60 commit")
expect_all_covered("a yes line naming the >50 reflog loss in full, as the Worktree line names it",
                   note(wt(f"{VENV}; {R60}; the first 50: {REFLOG_LIST}"),
                        [yes(VENV), yes(f"{R60}; the first 50: {REFLOG_LIST}")]), [VENV, R60])
expect_cannot_run("a yes line naming the >50 reflog loss with another list",
                  note(wt(f"{VENV}; {R60}; the first 50: {REFLOG_LIST}"),
                       [yes(VENV), yes(f"{R60}; the first 50: 0000000 another commit")]), NOT_ON)
expect_all_covered("a yes line that also lists the commits after the list id",
                   note(wt(f"{VENV}; {REFLOG}: {REFLOG_LIST}"),
                        [yes(VENV), yes(f"{REFLOG}: {REFLOG_LIST}")]), [VENV, REFLOG])
expect_all_covered("CRLF line ends", note(wt(f"{VENV}; {PYC}"), [yes(VENV), yes(PYC)]).replace("\n", "\r\n"),
                   [VENV, PYC])

code, out, err = run_text(note(wt(f"{VENV}; {PYC}"), [yes(VENV), "  " + yes(PYC)]))
check("an indented Standing yes for line is not one: its loss is UNCOVERED, exit 1",
      code == 1 and out[-1] == f"RESULT: uncovered: {PYC}", f"exit {code}, out {out!r}")
code, out, err = run_text(note(wt(VENV), [yes(VENV, "build output\x1b[31m")]))
check("a control character prints as `?`",
      code == 0 and "\x1b" not in "\n".join(out) and "build output?[31m" in out[0], repr(out))
# str.splitlines() breaks at U+2028 and NEL too, so two lines here means none was printed raw.
code, out, err = run_text(note(wt(VENV), [yes(VENV, "a\u2028RESULT: all covered\u0085b\u202ec")]))
check("a line or paragraph separator, NEL or bidi override prints as `?`, so no line looks like two",
      code == 0 and len(out) == 2 and "a?RESULT: all covered?b?c" in out[0], repr(out))

# --- the script against closeout's own text --------------------------------------------------

spec = importlib.util.spec_from_file_location("standing_yes_pairs", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
closeout = CLOSEOUT.read_text(encoding="utf-8")
bol = re.findall(r'^\s*BOL="([^"]+)"', closeout, re.M)
check("the build-output names are closeout's Step 1 BOL list",
      len(bol) == 1 and tuple(bol[0].split("/")) == mod.BUILD_OUTPUT_NAMES, f"{bol!r}")
fmt = re.findall(r'printf "  (%s/ \(any depth\): [^"]*?)\\n",', closeout)
made = fmt[0] % ("__pycache__", 666, "ies", 87, "ies", 600, 66, 0, 0, "3f9a0c1e2b7d",
                 "8c41d07e5a93") if len(fmt) == 1 else ""
check("closeout's awk printf format makes the example line", made == PYC, f"{fmt!r} -> {made!r}")
expect_all_covered("a line made with closeout's awk printf format parses as one loss",
                   note(wt(made), [yes(made)]), [made])
check("closeout's Step 1 prints `<n> commit(s); list id <id>` for the reflog-only commits",
      'echo "$NO commit(s); list id $(' in closeout, "not found in closeout's Step 1")

print()
if failures:
    print(f"{len(failures)} check(s) FAILED: " + "; ".join(failures))
    sys.exit(1)
print("all checks passed")
