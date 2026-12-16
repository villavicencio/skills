#!/usr/bin/env python3
"""dv:director-mode, "End a finished worktree session", check 1 ("The note"): pairs each loss on a
dv:closeout note's `Worktree:` line with that loss's `Standing yes for <loss>:` line. dv:closeout
runs it too, on its own saved note before it sends it (Step 3, "The pairing check"). It lives in
the dv plugin's shared `scripts/` folder, plugins/dv/scripts/standing_yes_pairs.py, and each skill
calls it as `<base directory>/../../scripts/standing_yes_pairs.py`.

    python3 -I standing_yes_pairs.py <note file>

It reads that one file and nothing else, and changes nothing. It only pairs lines: whether a
yes covers its loss (Where, What and its conditions, judged in the yes's own source) is check 1's
reading, which this script does not do.

The Worktree line it pairs is dv:closeout's `safe once you accept losing:` verdict (Step 2, and
Step 3's note format):

    Worktree: safe once you accept losing: <losses>, by these checks

<losses> is one or more build-output losses, optionally followed by the reflog-only commits, or
the reflog-only commits alone, each two joined by one of `; `, ` / `, ` | `, `, and `, ` and `
or `, ` (closeout's format joins them by `; ` since dv 0.85.0; notes written before it use each
of these). The script finds
each loss by its shape, never by splitting on a separator (a build-output line holds `;` itself):

  build output    Step 1's build-output line, whole and word for word as its awk printf writes
                  it, its leading spaces aside:
                    <name>/ (any depth): <n> entr(y|ies) in <n> director(y|ies): <n> same as the
                    main checkout, <n> only here, <n> different, <n> not examined; fingerprint
                    <12 hex>; kinds hash <12 hex>
                  with <name>/ one of Step 1's build-output directory names (BUILD_OUTPUT_NAMES),
                  or `<name> (any depth): …` with the same counts and hashes and <name> one of
                  Step 1's build-output file names (BUILD_OUTPUT_FILE_NAMES), `entry` and
                  `directory` only for a count of 1, and both hashes known (a fingerprint or kinds
                  hash of `unknown` can't be paired). The loss is the whole line.
  reflog-only     `reflog-only commits: <n> commit(s); list id <12 hex>`, whole, is the loss:
  commits         Step 1 prints `<n> commit(s); list id <12 hex>`, and the note names it after
                  `reflog-only commits: `. Written any other way it can't be paired. Only these
                  may follow it, up to `, by these checks`: nothing, `: <the commits as listed>`,
                  or `; the first 50: <the commits as listed>`. So it comes last. The commits'
                  list is not parsed (a commit's subject can hold anything); a list that holds
                  ` (any depth): ` or `reflog-only commits` (another loss written after it) can't
                  be paired.
  no reflog loss  `reflog-only commits: none` or `no reflog-only commits`, last; not a loss.

Anything else on the line can't be paired, and so can't a line that starts other than
`Worktree: safe once you accept losing: ` exactly. Lines end at `\n`, a `\r` just before it
dropped (CRLF). A `Standing yes for` line is any line of the note, wherever it is, that starts
with `Standing yes for` at its first character (an indented one is not one). It pairs with the loss
it names word for word: it starts with `Standing yes for <loss>: `, or, for the reflog-only
commits, `Standing yes for <loss><the text after it on the Worktree line>: ` (the loss as the
Worktree line names it in full, `; the first 50: ` and the list included). So a line that names
a count, fingerprint, kinds hash or list id other than the Worktree line's, or names the loss
short (by its directory or file name alone), names no loss on the Worktree line.

Output, to stdout: for each loss, in the Worktree line's order, `COVERED <loss>: <line>` (the
`Standing yes for` line whole) or `UNCOVERED <loss>`; then one last line:

  RESULT: all covered            exit 0: at least one loss, and each has exactly one line
  RESULT: uncovered: <losses>    exit 1: the losses no line names, joined by ` | `
  RESULT: cannot run (<reason>)  exit 2: a note it can't pair, and nothing else is printed. The
                                 reason names the case: no `Worktree:` line or more than one; a
                                 verdict other than `safe once you accept losing:`; a Worktree
                                 line that doesn't end `, by these checks`; text on it that is no
                                 loss of a shape above; the same build-output name twice; no loss;
                                 a `Standing yes for` line that names no loss on the Worktree line;
                                 two lines for one loss; a bad argument, a note it can't read as
                                 UTF-8, or an internal error.

A character of Unicode category Cc, Cf, Zl or Zp (a control or format character, or a line or
paragraph separator) is printed as `?`, so no printed line can look like two.
"""

from __future__ import annotations

import re
import sys
import unicodedata

# dv:closeout Step 1's build-output directory names (its BOL list) and file names (its BOF list),
# the only build output a `safe once you accept losing` verdict lists.
# tooling/evals/test_standing_yes_pairs.py checks these against closeout's text.
BUILD_OUTPUT_NAMES = (".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
                      ".mypy_cache", ".ruff_cache", ".next")
BUILD_OUTPUT_FILE_NAMES = ("tsconfig.tsbuildinfo",)

VERDICT = "safe once you accept losing: "
TAIL = ", by these checks"
# Notes written by dv:closeout join losses in each of these ways; ", and " comes before ", " so
# that it is tried first. Each sits between two losses of a fixed shape, so none can hide one.
SEPARATORS = ("; ", " / ", " | ", ", and ", " and ", ", ")
NO_REFLOG_LOSS = ("reflog-only commits: none", "no reflog-only commits")
YES_PREFIX = "Standing yes for"

_NAMES = "|".join(re.escape(n) for n in BUILD_OUTPUT_NAMES)
_FILE_NAMES = "|".join(re.escape(n) for n in BUILD_OUTPUT_FILE_NAMES)
BUILD_OUTPUT = re.compile(
    r"(?P<name>(?:" + _NAMES + r")/|(?:" + _FILE_NAMES + r")) \(any depth\): "
    r"(?P<e>[1-9][0-9]*) (?P<ew>entry|entries) in (?P<d>[1-9][0-9]*) (?P<dw>directory|directories): "
    r"(?:0|[1-9][0-9]*) same as the main checkout, (?:0|[1-9][0-9]*) only here, "
    r"(?:0|[1-9][0-9]*) different, (?:0|[1-9][0-9]*) not examined; "
    r"fingerprint [0-9a-f]{12}; kinds hash [0-9a-f]{12}")
REFLOG = re.compile(r"reflog-only commits: [1-9][0-9]* commit\(s\); list id [0-9a-f]{12}")
REFLOG_LIST_STARTS = (": ", "; the first 50: ")
ANOTHER_LOSS_IN_LIST = (" (any depth): ", "reflog-only commits")


class CannotRun(Exception):
    pass


def clean(text: str) -> str:
    return "".join("?" if unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") else c for c in text)


def excerpt(text: str, width: int = 80) -> str:
    text = clean(text)
    return text if len(text) <= width else text[:width] + "..."


def parse_losses(body: str) -> tuple:
    """The losses on the part of the Worktree line between the verdict and `, by these checks`,
    and the reflog-only commits' text after their list id there (empty when none)."""
    losses: list = []
    reflog_tail = ""
    names: list = []
    pos = 0
    if not body:
        return losses, reflog_tail
    while True:
        rest = body[pos:]
        if rest in NO_REFLOG_LOSS:
            break
        m = REFLOG.match(body, pos)
        if m:
            losses.append(m.group(0))
            after = body[m.end():]
            if after:
                start = next((s for s in REFLOG_LIST_STARTS if after.startswith(s)), None)
                if start is None:
                    raise CannotRun("the Worktree line holds text that is no loss of a known shape, "
                                    "after the reflog-only commits' list id: " + excerpt(after))
                listing = after[len(start):]
                if any(a in listing for a in ANOTHER_LOSS_IN_LIST):
                    raise CannotRun("the reflog-only commits' list on the Worktree line holds text "
                                    "shaped like another loss, so it can't be told apart from one")
                reflog_tail = after
            break
        m = BUILD_OUTPUT.match(body, pos)
        if not m:
            raise CannotRun("the Worktree line holds text that is no loss of a known shape, at: "
                            + excerpt(rest))
        if (m.group("e") == "1") != (m.group("ew") == "entry") or \
                (m.group("d") == "1") != (m.group("dw") == "directory"):
            raise CannotRun("the Worktree line holds text that is no loss of a known shape, at: "
                            + excerpt(rest))
        if m.group("name") in names:
            raise CannotRun("the Worktree line names %s more than once" % m.group("name"))
        names.append(m.group("name"))
        losses.append(m.group(0))
        pos = m.end()
        if pos == len(body):
            break
        sep = next((s for s in SEPARATORS if body.startswith(s, pos)), None)
        if sep is None:
            raise CannotRun("the Worktree line holds text that is no loss of a known shape, at: "
                            + excerpt(body[pos:]))
        pos += len(sep)
    return losses, reflog_tail


def pair(lines: list) -> tuple:
    worktree = [i for i, line in enumerate(lines) if line.startswith("Worktree:")]
    if not worktree:
        raise CannotRun("the note has no Worktree: line")
    if len(worktree) > 1:
        raise CannotRun("the note has more than one Worktree: line (lines %s)"
                        % ", ".join(str(i + 1) for i in worktree))
    line = lines[worktree[0]]
    if not line.startswith("Worktree: " + VERDICT):
        raise CannotRun("the Worktree verdict is not safe once you accept losing: the line reads "
                        + excerpt(line, 70))
    verdict = line[len("Worktree: "):]
    if not verdict.endswith(TAIL):
        raise CannotRun("the Worktree line does not end with \", by these checks\"")
    losses, reflog_tail = parse_losses(verdict[len(VERDICT):-len(TAIL)])
    if not losses:
        raise CannotRun("no loss on the Worktree line")

    # How a Standing yes line may name each loss: the loss itself, and for the reflog-only commits
    # also the loss with the rest of it as the Worktree line gives it, word for word.
    names: dict = {loss: [loss] for loss in losses}
    if reflog_tail and REFLOG.fullmatch(losses[-1]):
        names[losses[-1]].append(losses[-1] + reflog_tail)
    found: dict = {loss: [] for loss in losses}
    for i, text in enumerate(lines):
        if not text.startswith(YES_PREFIX):
            continue
        named = [loss for loss in losses
                 if any(text.startswith(YES_PREFIX + " " + n + ": ") for n in names[loss])]
        if not named:
            raise CannotRun("a Standing yes for line names no loss on the Worktree line word for "
                            "word (line %d: %s)" % (i + 1, excerpt(text)))
        if len(named) > 1:  # defensive: no loss's text followed by ": " starts another's
            raise CannotRun("a Standing yes for line names more than one loss (line %d)" % (i + 1))
        found[named[0]].append(i)
    for loss in losses:
        if len(found[loss]) > 1:
            raise CannotRun("two Standing yes for lines for one loss (lines %s): %s"
                            % (", ".join(str(i + 1) for i in found[loss]), excerpt(loss, 200)))
    return losses, {loss: lines[found[loss][0]] for loss in losses if found[loss]}


def main(argv: list) -> int:
    if len(argv) != 1 or argv[0].startswith("-"):
        raise CannotRun("usage: standing_yes_pairs.py <note file>")
    try:
        with open(argv[0], "rb") as f:
            data = f.read()
    except OSError as e:
        raise CannotRun("can't read the note: %s" % e.__class__.__name__)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise CannotRun("the note is not UTF-8")
    lines = [line[:-1] if line.endswith("\r") else line for line in text.split("\n")]
    losses, covered = pair(lines)
    uncovered = [loss for loss in losses if loss not in covered]
    # Defensive, checked before anything is printed: never all covered without a loss, or with a
    # loss that lacks its one line.
    if not losses or (not uncovered and len(covered) != len(losses)):
        raise CannotRun("internal error: the pairing is incomplete")
    out = []
    for loss in losses:
        if loss in covered:
            out.append("COVERED %s: %s" % (clean(loss), clean(covered[loss])))
        else:
            out.append("UNCOVERED %s" % clean(loss))
    if uncovered:
        out.append("RESULT: uncovered: " + " | ".join(clean(loss) for loss in uncovered))
    else:
        out.append("RESULT: all covered")
    print("\n".join(out))
    return 1 if uncovered else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except (AttributeError, ValueError):
        pass
    try:
        code = main(sys.argv[1:])
    except CannotRun as e:
        print("RESULT: cannot run (%s)" % e)
        code = 2
    except Exception as e:  # noqa: BLE001 - any failure is a pairing that can't be trusted
        print("RESULT: cannot run (internal error: %s)" % e.__class__.__name__)
        code = 2
    sys.stdout.flush()
    sys.exit(code)
