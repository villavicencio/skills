#!/usr/bin/env python3
"""Runs the dv plugin's scripts/standing_yes_pairs.py on closeout notes written to a temp folder.

dv:director-mode runs the script as check 1, and dv:closeout runs it on its own saved note before
it sends it (Step 3, "The pairing check"). Each note is shaped like a real dv:closeout note
(Step 3's format): a CLOSEOUT NOTE header, a Session line, one Worktree line, the Not checked
line, `Standing yes for` lines and the note's other headings. The script runs as both skills run
it, `python3 -I standing_yes_pairs.py <note>`, in a subprocess.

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
  - the script's build-output directory names are closeout's Step 1 BOL list and its file names
    are closeout's BOF list, a line made with closeout's own awk printf format parses as one loss
    for a directory and for a file, and closeout's Step 1 still prints
    `<n> commit(s); list id <id>` for the reflog-only commits
  - notes built from the failing lines of real closeout notes (one as a ticket comment quotes
    it) each end `RESULT: cannot run (<reason>)`:
    a reflog-only loss paraphrased (`1 commit,` for `1 commit(s);`), the reflog-only commits'
    list in parentheses after the list id, and `Standing yes for` lines that name each
    build-output loss by its directory name alone
  - notes built from closeout's Step 3 template, read from the source at
    run time (the note template's Worktree and `Standing yes for` lines, and the two blocks of
    forms under "The losses on the Worktree line": the losses, and the `Standing yes for` line
    naming each), each print `RESULT: all covered`: build-output losses only,
    the reflog-only commits with their full list, and the reflog-only commits in the first-50
    form
  - every join between two losses in those <losses> forms is exactly `; ` (the script also pairs
    older notes joined by ` / `, ` | `, `, and `, ` and ` and `, `, so only this check holds
    the template to `; `)

Stdlib only, no network.

    python3 tooling/evals/test_standing_yes_pairs.py [path/to/standing_yes_pairs.py] [--closeout path/to/SKILL.md]

The script defaults to plugins/dv/scripts/standing_yes_pairs.py and closeout's SKILL.md to
plugins/dv/skills/closeout/SKILL.md. `--closeout` points the checks that read closeout's text
(the template notes among them) at another copy, such as one from an older commit.

Run from the repository root with a trusted revision and a new destination (bash):

    ( set -eo pipefail
      previous=$(mktemp -d)
      git archive HEAD~1 plugins/dv/skills/closeout | tar -x -C "$previous"
      python3 tooling/evals/test_standing_yes_pairs.py --closeout "$previous/plugins/dv/skills/closeout/SKILL.md"
    )

Use a fresh directory for each extraction so stale references cannot mask missing ones.
Older entries with inline procedures also work.

"""

from __future__ import annotations

import argparse
import atexit
import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from closeout_sources import procedure

REPO_ROOT = Path(__file__).resolve().parents[2]
_ap = argparse.ArgumentParser(description="Checks the dv plugin's standing_yes_pairs.py.")
_ap.add_argument("script", nargs="?", type=Path,
                 default=REPO_ROOT / "plugins/dv/scripts/standing_yes_pairs.py")
_ap.add_argument("--closeout", type=Path, default=REPO_ROOT / "plugins/dv/skills/closeout/SKILL.md",
                 help="the closeout SKILL.md whose text the checks read")
_ap.add_argument("--parent-note", type=Path,
                 help="if supplied, must be the selected entry's linked Step 3 file")
_args = _ap.parse_args()
SCRIPT = _args.script
CLOSEOUT = _args.closeout

closeout = CLOSEOUT.read_text(encoding="utf-8")
if _args.parent_note is not None and (
        "(references/parent-note.md)" not in closeout or
        _args.parent_note.resolve() != (CLOSEOUT.parent / "references/parent-note.md").resolve()):
    _ap.error("--parent-note must name the Step 3 reference linked by --closeout")
parent_note = procedure(CLOSEOUT, closeout, "parent-note.md")
step1_source = procedure(CLOSEOUT, closeout, "worktree-verification.md")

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
TSCONFIG = ("tsconfig.tsbuildinfo (any depth): 3 entries in 2 directories: 0 same as the main "
            "checkout, 2 only here, 1 different, 0 not examined; fingerprint 0123456789ab; "
            "kinds hash ba9876543210")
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
expect_cannot_run("a file name that isn't build output",
                  note(wt(TSCONFIG.replace("tsconfig.tsbuildinfo", "mytsconfig.tsbuildinfo"))), SHAPE)
expect_cannot_run("the build-output file name written as a directory",
                  note(wt(TSCONFIG.replace("tsconfig.tsbuildinfo", "tsconfig.tsbuildinfo/"))), SHAPE)
expect_cannot_run("the build-output directory name written as a file",
                  note(wt(VENV.replace(".venv/", ".venv"))), SHAPE)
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
expect_all_covered("build-output file lines pair",
                   note(wt(f"{TSCONFIG}; {VENV}"), [yes(TSCONFIG), yes(VENV)]),
                   [TSCONFIG, VENV])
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
bol = re.findall(r'^\s*BOL="([^"]+)"', step1_source, re.M)
check("the build-output directory names are closeout's Step 1 BOL list",
      len(bol) == 1 and tuple(bol[0].split("/")) == mod.BUILD_OUTPUT_NAMES, f"{bol!r}")
bof = re.findall(r'^\s*BOF="([^"]+)"', step1_source, re.M)
check("the build-output file names are closeout's Step 1 BOF list",
      len(bof) == 1 and tuple(bof[0].split("/")) == mod.BUILD_OUTPUT_FILE_NAMES, f"{bof!r}")
fmt = re.findall(r'printf "  (%s \(any depth\): [^"]*?)\\n",', step1_source)
made = fmt[0] % ("__pycache__/", 666, "ies", 87, "ies", 600, 66, 0, 0, "3f9a0c1e2b7d",
                 "8c41d07e5a93") if len(fmt) == 1 else ""
check("closeout's awk printf format makes the example line", made == PYC, f"{fmt!r} -> {made!r}")
expect_all_covered("a line made with closeout's awk printf format parses as one loss",
                   note(wt(made), [yes(made)]), [made])
made_file = fmt[0] % ("tsconfig.tsbuildinfo", 3, "ies", 2, "ies", 0, 2, 1, 0,
                      "0123456789ab", "ba9876543210") if len(fmt) == 1 else ""
check("closeout's awk printf format makes the build-output file line",
      made_file == TSCONFIG, f"{fmt!r} -> {made_file!r}")
expect_all_covered("a file line made with closeout's awk printf format parses as one loss",
                   note(wt(made_file), [yes(made_file)]), [made_file])
check("closeout's Step 1 prints `<n> commit(s); list id <id>` for the reflog-only commits",
      'echo "$NO commit(s); list id $(' in step1_source, "not found in closeout's Step 1")

# --- real notes the script could not pair ----------------------------------------------------
# Only the lines the script reads are kept: each note's Worktree line and its `Standing yes for`
# lines, the latter cut after the loss each names. The rest of each note comes from note().

# The session-messaging closeout's reflog-only loss, as the ticket's comment quotes that note
# (saved in another repo's closeouts/): `1 commit,` for Step 1's `1 commit(s);`.
PARAPHRASED = "reflog-only commits: 1 commit, list id 1be30328ac28 (…)"
expect_cannot_run("real note: a paraphrased reflog-only loss (`1 commit,` for `1 commit(s);`)",
                  note(wt(f"{VENV}; {PARAPHRASED}"),
                       [yes(VENV), yes("reflog-only commits: 1 commit, list id 1be30328ac28")]),
                  SHAPE + ", at: reflog-only commits: 1 commit, list id 1be30328ac28")

# The interdiff-cap closeout wrote Step 1's count and list id, then its three commits in
# parentheses. This is the same shape from the skills note
# feat%2Fvil-1201-fact-checks-without-running.20261128T203703Z.txt, its reflog-only loss word for
# word, beside build-output lines in today's form so that only the parentheses differ.
PARENTHESIZED = ("reflog-only commits: 3 commit(s); list id 70d51876bac1 (013aeb4 Merge "
                 "remote-tracking branch 'origin/main' into feat/vil-1201-fact-checks-without-"
                 "running; 50cebdd fix(ticket): make what a session runs the shared rules' "
                 "exception to format precedence; caabf2a feat(groom,ticket): check a fact stated "
                 "as a command without running it; dv 0.43.0)")
expect_cannot_run("real note: the reflog-only commits' list in parentheses after the list id",
                  note(wt(f"{VENV}; {PYC}; {PARENTHESIZED}"),
                       [yes(VENV), yes(PYC),
                        yes("reflog-only commits: 3 commit(s); list id 70d51876bac1")]),
                  SHAPE + ", after the reflog-only commits' list id:  (013aeb4 Merge")

# The effort-pick closeout, feat%2Fvil-1420-director-picks-manager-effort.20261204T120911Z.txt:
# its Worktree line word for word, and its two `Standing yes for` lines, which name each loss by
# its directory name alone. The Director's run on that note reported line 5, as here.
EFFORT_PICK = wt(
    ".venv/ (any depth): 842 entries in 1 directory: 0 same as the main checkout, 842 only here, "
    "0 different, 0 not examined; fingerprint 9e676b8e6838; kinds hash 011c40dedeb2; "
    "__pycache__/ (any depth): 1 entry in 1 directory: 0 same as the main checkout, 1 only here, "
    "0 different, 0 not examined; fingerprint 28e6fa94b405; kinds hash 1f88b355429d; "
    "reflog-only commits: none")
expect_cannot_run("real note: `Standing yes for` lines naming each loss by its directory name alone",
                  note(EFFORT_PICK, ['Standing yes for .venv/ (any depth): "…" (the rest cut)',
                                     'Standing yes for __pycache__/ (any depth): "…" (the rest cut)']),
                  NOT_ON + "5: Standing yes for .venv/ (any depth): ")

# --- notes built from closeout's Step 3 template ---------------------------------------------
# Read from closeout's Step 3 reference at run time, never copied: the note template (the first fenced
# block under "### Step 3"), its Worktree line's `safe once you accept losing: <losses>` and its
# `Standing yes for <...>: ...` line, the forms of <losses> (the first fenced block under "The
# losses on the Worktree line") and the forms of a `Standing yes for` line naming each loss (the
# second). The test fills the placeholders of both with the same Step 1-shaped values, takes each
# yes line's loss name from its filled form, and the script checks that it names the loss on the
# filled Worktree line word for word.


class TemplateError(Exception):
    pass


def step3_text(md: str) -> str:
    m = re.search(r"^### Step 3\b.*?$(.*?)(?=^### |\Z)", md, re.S | re.M)
    if not m:
        raise TemplateError("no '### Step 3' section")
    return m.group(1)


def fenced_after(text: str, start: int) -> tuple:
    """The lines of the first fenced block at or after `start`, and the offset after it."""
    m = re.compile(r"^```[^\n]*\n(.*?)^```[ \t]*$", re.S | re.M).search(text, start)
    if not m:
        raise TemplateError("no fenced block after offset %d" % start)
    return m.group(1).split("\n")[:-1], m.end()


def top_level_split(text: str, sep: str) -> list:
    parts, depth, cur, i = [], 0, "", 0
    while i < len(text):
        if depth == 0 and text.startswith(sep, i):
            parts.append(cur)
            cur, i = "", i + len(sep)
            continue
        depth += {"<": 1, ">": -1}.get(text[i], 0)
        cur += text[i]
        i += 1
    return parts + [cur]


def template_note(losses_form: str, fill: dict) -> tuple:
    """The note Step 3's template gives for one form of <losses>, and the losses the script
    should print for it, in order."""
    step3 = step3_text(parent_note)
    tpl, _ = fenced_after(step3, 0)
    wt_line = [x for x in tpl if x.startswith("Worktree: ")]
    yes_line = [x for x in tpl if x.startswith("Standing yes for ")]
    if len(wt_line) != 1 or len(yes_line) != 1:
        raise TemplateError("the note template has %d Worktree and %d Standing yes for lines"
                            % (len(wt_line), len(yes_line)))
    m = re.fullmatch(r"(Worktree: )<(.*)>(, by these checks)", wt_line[0])
    if not m:
        raise TemplateError("the template's Worktree line is not `Worktree: <...>, by these checks`")
    safe = [a for a in top_level_split(m.group(2), " | ")
            if a.startswith("safe once you accept losing: ")]
    if safe != ["safe once you accept losing: <losses>"]:
        raise TemplateError("the template's verdict is not `safe once you accept losing: <losses>`: %r"
                            % safe)
    y = re.fullmatch(r"(Standing yes for )<[^<>]*>(: .*)", yes_line[0])
    if not y:
        raise TemplateError("the template's yes line is not `Standing yes for <...>: ...`")
    heading = step3.find("**The losses on the Worktree line.**")
    if heading < 0:
        raise TemplateError("Step 3 has no 'The losses on the Worktree line' paragraph")
    losses_block, end = fenced_after(step3, heading)
    yes_block, _ = fenced_after(step3, end)
    forms = [x for x in losses_block if losses_form(x)]
    if len(forms) != 1:
        raise TemplateError("%d forms of <losses> fit this case, not 1" % len(forms))
    yes_forms = [x for x in yes_block if x.startswith("Standing yes for ")]
    if len(yes_forms) != len(yes_block) or not yes_forms:
        raise TemplateError("the block after the <losses> forms is not all `Standing yes for` forms")

    def filled(text: str, build: str | None = None) -> str:
        if build is not None:
            text = text.replace("<build-output line>", build)
        for k, v in fill.items():
            text = text.replace(k, v)
        left = re.findall(r"<[^<>]*>", text)
        if left:
            raise TemplateError("placeholders left unfilled: %r in %r" % (left, text[:80]))
        return text

    def yes_name(form: str, build: str | None = None) -> str:
        text = filled(form, build)
        if not (text.startswith("Standing yes for ") and text.endswith(": …")):
            raise TemplateError("a yes form is not `Standing yes for <loss>: …`: %r" % form)
        return text[len("Standing yes for "):-len(": …")]

    build_yes = [x for x in yes_forms if "<build-output line>" in x and "reflog-only" not in x]
    losses = forms[0]
    builds = list(fill.pop("<build-output line>"))
    expected, names = [], []  # the losses the script prints, and each as its yes line names it
    while "<build-output line>" in losses:
        if not builds:
            raise TemplateError("the form names more build-output lines than the test fills")
        if len(build_yes) != 1:
            raise TemplateError("%d yes forms name a build-output line, not 1" % len(build_yes))
        expected.append(builds.pop(0))
        names.append(yes_name(build_yes[0], expected[-1]))
        losses = losses.replace("<build-output line>", expected[-1], 1)
    losses = filled(losses)
    r = REFLOG_FILLED.search(losses)
    if r:
        reflog_yes = [x for x in yes_forms if "reflog-only" in x and losses_form(x)]
        if len(reflog_yes) != 1:
            raise TemplateError("%d yes forms fit this case's reflog-only commits, not 1"
                                % len(reflog_yes))
        names.append(yes_name(reflog_yes[0]))
        expected.append(r.group(0))
    body = []
    for x in tpl:
        if x == wt_line[0]:
            body.append(m.group(1) + "safe once you accept losing: " + losses + m.group(3))
        elif x == yes_line[0]:
            body += [y.group(1) + n + y.group(2) for n in names]
        else:
            body.append(x)
    return "\n".join(body) + "\n", expected


REFLOG_FILLED = re.compile(r"reflog-only commits: [1-9][0-9]* commit\(s\); list id [0-9a-f]{12}")
FIFTY = "; ".join(f"{i:07x} commit number {i}" for i in range(0x1000000, 0x1000000 + 50))
TEMPLATE_CASES = [
    ("build-output losses only",
     lambda x: "reflog-only" not in x,
     {"<build-output line>": [VENV, PYC]}),
    ("the reflog-only commits with their full list",
     lambda x: "<the commits as listed>" in x,
     {"<build-output line>": [VENV], "<n>": "2", "<12 hex>": "5f8cc1ecbd9a",
      "<the commits as listed>": REFLOG_LIST}),
    ("the reflog-only commits in the first-50 form",
     lambda x: "<the first 50 as listed>" in x,
     {"<build-output line>": [VENV], "<n>": "60", "<12 hex>": "5f8cc1ecbd9a",
      "<the first 50 as listed>": FIFTY}),
]
for what, form, fill in TEMPLATE_CASES:
    name = f"closeout's Step 3 template, {what}: RESULT: all covered"
    try:
        text, expected = template_note(form, dict(fill))
    except TemplateError as e:
        check(name, False, f"{CLOSEOUT}: {e}")
        continue
    expect_all_covered(name, text, expected)

# Every join between two losses in the <losses> forms is exactly `; `. A join is the text between
# a `<build-output line>` and the next loss (another `<build-output line>` or `reflog-only
# commits:`). The `; ` inside a reflog-only loss (before `list id` and before `the first 50:`)
# belongs to that loss and is not read here. The script accepts older joins too, so only this
# check holds the template to the one the Director compares word for word.
JOINS_NAME = "closeout's Step 3 <losses> forms join two losses with `; `"
try:
    step3 = step3_text(parent_note)
    heading = step3.find("**The losses on the Worktree line.**")
    if heading < 0:
        raise TemplateError("Step 3 has no 'The losses on the Worktree line' paragraph")
    forms_block, _ = fenced_after(step3, heading)
    joins = [j for x in forms_block
             for j in re.findall(r"<build-output line>(.*?)(?=<build-output line>|reflog-only commits:)", x)]
    check(JOINS_NAME, bool(joins) and all(j == "; " for j in joins),
          f"{CLOSEOUT}: joins found: {sorted(set(repr(j) for j in joins))}")
except TemplateError as e:
    check(JOINS_NAME, False, f"{CLOSEOUT}: {e}")

print()
if failures:
    print(f"{len(failures)} check(s) FAILED: " + "; ".join(failures))
    sys.exit(1)
print("all checks passed")
