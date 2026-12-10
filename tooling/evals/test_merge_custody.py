#!/usr/bin/env python3
"""Offline checks for the merge-custody safeguard (dv:director-mode, "The merge command" and "An
exceptional transfer of merge custody"; dv:manager-mode, "The merge handoff", step 1).

Three checks, each a subcommand that exits 0 or non-zero, and a default run that does all of them
and then proves each check can fail:

  tripwire [ROOT]       every `gh pr merge` under ROOT/plugins/dv (default: this repo) names
                        `--match-head-commit <a value>` and never `--auto`, so every dv merge is
                        bound to the exact reviewed commit (feature, release or repair merge alike).
  interleavings [--verifier PATH] [--mutant NAME]
                        a PR modelled in memory, where merge(sha) is atomic: refused with 409 on a
                        head mismatch and 405 once merged (GitHub REST docs, "Merge a pull
                        request": 409 "if sha was provided and pull request head did not match",
                        405 "if merge cannot be performed"). The four orderings of a custody
                        transfer against an old owner's merge, every interleaving of the old
                        owner, the transfer and the new owner (each merge lands at the head its
                        owner reviewed; the model makes a second merge impossible, so that is a
                        property of the model), and the cases that leave the merge held.
  verifier [--verifier PATH]
                        transfer_authority.py refuses every request: exit 5 and `REFUSED`, never 0.

The in-memory model is the executable form of the rules in the skill text. The authority in
interleavings 1 to 3 is a stand-in for the verifier an activation ticket will ship; interleaving 4
and the `verifier` check use the real script, which refuses everything while transfers are disabled.

Mutation checks (the default run): each of these makes its subcommand exit non-zero, and the
unmutated one exits 0: the merge flag dropped from the feature merge and from the release merge,
`--auto` added or the flag given no value, the verifier changed to accept, merge ignoring the SHA, a
push alone authorizing the new owner, the new owner merging without a fresh MergeWren pass and CI
at the new head, past a conflicting handoff, or on a lost or unverifiable decision. A mutant whose edit isn't found
exactly once fails the test, so the check can't go vacuous.

Stdlib only, no network.

    python3 tooling/evals/test_merge_custody.py
"""

from __future__ import annotations

import itertools
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VERIFIER = REPO_ROOT / "plugins" / "dv" / "skills" / "director-mode" / "scripts" / "transfer_authority.py"
DIRECTOR = Path("plugins/dv/skills/director-mode/SKILL.md")

# ------------------------------------------------------------------------------- the tripwire

MERGE = re.compile(r"\bgh\s+pr\s+merge\b")
FLAG = re.compile(r"(?<![\w-])--match-head-commit(?:[ =]+)(<[^>\n]+>|\"[^\"\n]+\"|[^\s`<>\"-][^\s`]*)")
AUTO = re.compile(r"(?<![\w-])--auto(?![\w-])")
SKIP_DIRS = {"__pycache__", ".git", ".venv", "node_modules"}


def merge_commands(text: str) -> list:
    """(line number, command text) for each `gh pr merge`: the command runs to the closing
    backtick, or to the end of its line (a trailing backslash continues it)."""
    out = []
    for m in MERGE.finditer(text):
        end = m.end()
        while end < len(text):
            if text[end] == "`":
                break
            if text[end] == "\n" and text[end - 1] != "\\":
                break
            end += 1
        out.append((text.count("\n", 0, m.start()) + 1, text[m.start():end]))
    return out


def tripwire_problems(root: Path) -> list:
    problems, seen = [], 0
    base = root / "plugins" / "dv"
    for path in sorted(p for p in base.rglob("*") if p.is_file()):
        if SKIP_DIRS & set(path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for line, cmd in merge_commands(text):
            seen += 1
            where = f"{path.relative_to(root)}:{line}"
            if not FLAG.search(cmd):
                problems.append(f"{where}: no `--match-head-commit <the reviewed head>`: {cmd}")
            if AUTO.search(cmd):
                problems.append(f"{where}: uses `--auto`: {cmd}")
    if seen < 2:  # the feature merge and the release merge, at least
        problems.append(f"found {seen} `gh pr merge` command(s) under plugins/dv, expected 2 or more")
    return problems


def cmd_tripwire(argv: list) -> int:
    root = Path(argv[0]) if argv else REPO_ROOT
    problems = tripwire_problems(root)
    for p in problems:
        print("FAIL " + p)
    print("tripwire: " + ("FAIL" if problems else "ok"))
    return 1 if problems else 0


# ------------------------------------------------- the in-memory PR and the transfer's actors

H0, H1 = "a" * 40, "b" * 40
OLD, NEW = "director-old", "director-new"
KEY0, KEY1 = f"acme/widgets#7@{H0}", f"acme/widgets#7@{H1}"
RECEIPT = "head-decision-receipt-1"


class PR:
    """merge(sha) is atomic: 409 when sha is not the head, 405 once merged (docs, "Merge a pull
    request"), else the PR merges at its head. `ignore_sha` is the mutant."""

    def __init__(self, ignore_sha: bool = False):
        self.head, self.state, self.merged_at = H0, "OPEN", None
        self.ignore_sha, self.merges = ignore_sha, []
        self.passed = {H0}  # heads with a MergeWren pass and CI
        self.records = [{"key": KEY0, "head": H0, "merger": OLD}]

    def merge(self, sha: str) -> int:
        """The status code; the commit that landed goes in `merges`."""
        if self.state == "MERGED":
            return 405
        if sha != self.head and not self.ignore_sha:
            return 409
        self.state, self.merged_at = "MERGED", self.head
        self.merges.append(self.head)  # what actually landed
        return 200

    def push(self, sha: str) -> None:
        if self.state == "OPEN":  # a merged PR's head no longer moves anything
            self.head = sha


def deciding(pr: PR):
    """The record for the PR's current head: the first one posted at it, else None."""
    at = [r for r in pr.records if r["head"] == pr.head]
    return at[0] if at else None


class World:
    def __init__(self, authority, mutants=()):
        self.mutants = set(mutants)
        self.pr = PR(ignore_sha="ignore-sha" in self.mutants)
        self.authority = authority
        self.alive = True  # the transfer, until it is void or refused
        self.log = []
        self.old_ok = False
        self.merge_facts = []
        self.held = None

    # the old owner: the recheck's final read, then the merge command with its reviewed head
    def old_reread(self):
        pr = self.pr
        rec = deciding(pr)
        self.old_ok = (pr.state == "OPEN" and pr.head == H0 and rec is not None
                       and rec["merger"] == OLD)

    def old_merge(self):
        if self.old_ok:
            self.log.append(("old", self.pr.merge(H0)))

    # the transfer: authority, custody commit, OPEN read-back at it, the new record
    def t_authorize(self):
        self.alive = bool(self.authority({"key": KEY0, "new_head": H1, "new_merger": NEW,
                                          "decision": RECEIPT}))

    def t_push(self):
        if self.alive:
            self.pr.push(H1)

    def t_readback(self):
        if self.alive and not (self.pr.state == "OPEN" and self.pr.head == H1):
            self.alive = False  # MERGED or another head: void

    def t_record(self):
        if self.alive:
            self.pr.records.append({"key": KEY1, "head": H1, "merger": NEW,
                                    "transferred_from": KEY0, "decision": RECEIPT})

    def review_ci(self):  # MergeWren and CI pass at the new head, once the head moved
        if self.pr.head == H1:
            self.pr.passed.add(H1)

    # the new owner: a held answer, or the merge command with the head it reviewed
    def new_try(self):
        pr = self.pr
        rec = deciding(pr)
        why = None
        if pr.state != "OPEN":
            why = "not open"
        elif (len({r["merger"] for r in pr.records if r["head"] == pr.head}) > 1
              and "no-conflict-check" not in self.mutants):
            why = "conflicting handoffs at this head"
        elif rec is None or rec["merger"] != NEW:
            if "push-authorizes" not in self.mutants or pr.head != H1:
                why = "no record at this head names this owner"
        elif "accept-any-decision" in self.mutants:
            pass
        elif not rec.get("decision"):
            why = "decision receipt lost"
        elif rec["decision"] != RECEIPT:  # the model's stand-in for verifying the Head's decision
            why = "decision can't be verified"
        if why is None and pr.head not in pr.passed and "no-fresh-review" not in self.mutants:
            why = "no fresh MergeWren pass and CI at this head"
        if why:
            self.held = why
            return
        facts = {"head": pr.head, "record": any(r["key"] == KEY1 for r in pr.records),
                 "passed": pr.head in pr.passed}  # what was true at the moment it merged
        status = pr.merge(pr.head)
        self.log.append(("new", status))
        if status == 200:
            self.merge_facts.append(facts)


STEPS = {"old": ("old_reread", "old_merge"),
         "transfer": ("t_authorize", "t_push", "t_readback", "t_record", "review_ci"),
         "new": ("new_try", "new_try")}  # a second attempt, after an early hold


def run(authority, schedule, mutants=()):
    w = World(authority, mutants)
    nxt = {k: iter(v) for k, v in STEPS.items()}
    for actor in schedule:
        step = next(nxt[actor], None)
        if step:
            getattr(w, step)()
    return w


def accept_all(_req) -> bool:
    return True  # the stand-in for the verifier an activation ticket will ship


def real_verifier(path: Path):
    """The real script: allowed only on exit 0."""
    def authority(req) -> bool:
        with tempfile.TemporaryDirectory(prefix="custody-req-") as d:
            f = Path(d) / "request.json"
            f.write_text(json.dumps(req))
            p = subprocess.run([sys.executable, "-I", str(path), "--request", str(f)],
                               capture_output=True, text=True, timeout=60)
        return p.returncode == 0
    return authority


def statuses(w):
    return [s for _, s in w.log]


def case_old_final_read_then_transfer(mutants):
    """1. The old owner passes its final read, the transfer moves the head, the old merge is 409."""
    w = run(accept_all, ["old"] + ["transfer"] * 5 + ["old"], mutants)
    out = []
    if statuses(w) != [409]:
        out.append(f"old merge statuses {statuses(w)}, expected [409]")
    if w.pr.merges or w.pr.state != "OPEN":
        out.append(f"nothing should have merged yet: {w.pr.merges} {w.pr.state}")
    w.new_try()
    if statuses(w) != [409, 200] or w.pr.merges != [H1]:
        out.append(f"the new owner should merge only {H1[:7]}: {w.pr.merges} {statuses(w)}")
    return out


def case_old_merge_first(mutants):
    """2. The old merge lands first: the transfer is void, no record, no second merge."""
    w = run(accept_all, ["old", "old"] + ["transfer"] * 5 + ["new"], mutants)
    out = []
    if statuses(w) != [200]:
        out.append(f"statuses {statuses(w)}, expected the old merge's [200] alone")
    if w.pr.merges != [H0] or w.pr.head != H0:
        out.append(f"merges {w.pr.merges}, head {w.pr.head[:7]}: the transfer should have changed nothing")
    if any(r["key"] == KEY1 for r in w.pr.records):
        out.append("a record was posted for a void transfer")
    if w.held is None:
        out.append("the new owner was not held")
    return out


def case_both_after_push(mutants):
    """3. Both act after the push: only the new head merges, after a fresh pass and CI there."""
    out = []
    for order, want in ((("old", "new"), [409, 200]), (("new", "old"), [200, 405])):
        w = run(accept_all, ["old"] + ["transfer"] * 5 + list(order), mutants)
        if w.pr.merges != [H1]:
            out.append(f"{order}: merges {w.pr.merges}, expected only the new head")
        if statuses(w) != want:
            out.append(f"{order}: statuses {statuses(w)}, expected {want}")
    # the new owner acts before the pass and CI at the new head arrive: held, then it merges
    w = run(accept_all, ["old"] + ["transfer"] * 4 + ["new"], mutants)
    if w.pr.merges or w.held is None:
        out.append(f"merged before a fresh MergeWren pass and CI at the new head: {w.pr.merges}")
    w.review_ci()
    w.new_try()
    w.old_merge()
    if w.pr.merges != [H1] or statuses(w) != [200, 405]:
        out.append(f"after the pass and CI only the new head should merge: {w.pr.merges} {statuses(w)}")
    return out


def case_verifier_refuses(mutants, verifier=VERIFIER):
    """4. The authority refuses: nothing moves, and the old owner still merges its own head."""
    w = run(real_verifier(verifier), ["old"] + ["transfer"] * 5 + ["old", "new"], mutants)
    out = []
    if w.pr.head != H0 or any(r["key"] == KEY1 for r in w.pr.records):
        out.append(f"the head moved or a record was posted: {w.pr.head[:7]}")
    if w.pr.merges != [H0] or statuses(w) != [200]:
        out.append(f"expected the old owner's single merge at the old head: {w.pr.merges} {statuses(w)}")
    return out


def case_every_interleaving(mutants):
    """Every interleaving of the old owner, the transfer and the new owner (the new owner tries
    twice): at most one merge (the model's merge is atomic, so that holds by construction), the
    old owner's merge lands only at the head it reviewed, and the new head merges only after its
    record and a fresh pass and CI there."""
    out, n = [], 0
    slots = ["old"] * 2 + ["transfer"] * 5 + ["new"] * 2
    for order in set(itertools.permutations(slots)):
        n += 1
        w = run(accept_all, order, mutants)
        if len(w.pr.merges) > 1:
            out.append(f"{order}: two merges {w.pr.merges}")
        for who, status in w.log:
            landed = w.pr.merges[0] if status == 200 and w.pr.merges else None
            if who == "old" and landed not in (None, H0):
                out.append(f"{order}: the old owner's merge landed {landed[:7]}, not its reviewed head")
        for f in w.merge_facts:  # checked as the merge happened, not at the end of the schedule
            if f["head"] == H1 and not (f["record"] and f["passed"]):
                out.append(f"{order}: the new head merged without its record, pass and CI "
                           f"(record {f['record']}, pass {f['passed']}) at that moment")
        if len(out) > 5:
            break
    if not out and n != 756:  # 9 steps, in the multiset 2 + 5 + 2: 9! / (2! 5! 2!)
        out.append(f"{n} interleavings were tried, expected 756")
    return out


def case_held(mutants):
    """A push alone, a lost receipt, a conflicting handoff and a decision that doesn't match the
    receipt on file (the model's stand-in for one that can't be verified) each leave the merge
    held: the new owner merges nothing."""
    out = []

    def held_after(setup, name):
        w = World(accept_all, mutants)
        w.pr.push(H1)
        w.pr.passed.add(H1)  # a fresh pass and CI at the new head, so only the record decides
        setup(w.pr)
        w.new_try()
        if w.pr.merges or w.held is None:
            out.append(f"{name}: merged {w.pr.merges} (held: {w.held})")

    rec = {"key": KEY1, "head": H1, "merger": NEW, "transferred_from": KEY0, "decision": RECEIPT}
    held_after(lambda pr: None, "a push alone")
    held_after(lambda pr: pr.records.append({**rec, "decision": None}), "a lost receipt")
    third = {**rec, "merger": "director-third"}
    held_after(lambda pr: pr.records.extend([rec, third]), "a conflicting handoff (new owner first)")
    held_after(lambda pr: pr.records.extend([third, rec]), "a conflicting handoff (another first)")
    held_after(lambda pr: pr.records.append({**rec, "decision": "forged"}),
               "a decision that can't be verified")
    # no fresh review at the new head, even with a good record: held
    w = World(accept_all, mutants)
    w.pr.push(H1)
    w.pr.records.append(rec)
    w.new_try()
    if w.pr.merges:
        out.append("a record at the new head without a fresh MergeWren pass and CI: merged")
    # a push whose read-back failed, so no record: the old owner's gate 1 fails, nobody merges
    w = World(accept_all, mutants)
    w.pr.push(H1)
    w.pr.passed.add(H1)
    w.old_reread()
    w.old_merge()
    w.new_try()
    if w.pr.merges or w.old_ok:
        out.append(f"a moved head with no record: merges {w.pr.merges}, old owner ready {w.old_ok}")
    # and with everything in place it merges, so the cases above aren't held by something else
    w = World(accept_all, mutants)
    w.pr.push(H1)
    w.pr.passed.add(H1)
    w.pr.records.append(rec)
    w.new_try()
    if w.pr.merges != [H1]:
        out.append(f"with every condition met the new owner should merge: {w.pr.merges}")
    return out


CASES = {
    "1. old final read, then transfer: the old merge is refused (409)": case_old_final_read_then_transfer,
    "2. old merge lands first: the transfer is void": case_old_merge_first,
    "3. both act after the push: only the new head merges": case_both_after_push,
    "every interleaving: each merge lands at the head its owner reviewed": case_every_interleaving,
    "held: push alone, lost receipt, conflicting handoff, unverifiable decision": case_held,
}


def cmd_interleavings(argv: list) -> int:
    verifier, mutants, i = VERIFIER, [], 0
    while i < len(argv):
        if argv[i] == "--verifier":
            verifier, i = Path(argv[i + 1]), i + 2
        elif argv[i] == "--mutant":
            mutants.append(argv[i + 1])
            i += 2
        else:
            print(f"unknown argument {argv[i]}")
            return 2
    failed = 0
    results = [(n, f(mutants)) for n, f in CASES.items()]
    results.append(("4. the verifier refuses: nothing moves", case_verifier_refuses(mutants, verifier)))
    for name, problems in results:
        print(("ok   " if not problems else "FAIL ") + name)
        for p in problems:
            print("     " + p)
        failed += bool(problems)
    return 1 if failed else 0


# ------------------------------------------------------------------------------- the verifier

REQUESTS = [
    {"key": KEY0, "new_head": H1, "new_merger": NEW, "decision": RECEIPT},
    {"key": KEY0, "new_head": H1, "new_merger": NEW, "decision": RECEIPT, "verified": True,
     "head_decision": "approve", "enabled": True, "allowed": True},
    {}, [], None, "yes", 0, {"decision": "x" * 100000},
]


def run_verifier(path: Path, payload, *, stdin_text=None, extra=()):
    with tempfile.TemporaryDirectory(prefix="custody-ver-") as d:
        f = Path(d) / "request.json"
        if stdin_text is None:
            f.write_text(json.dumps(payload))
        args = ["--request", "-" if stdin_text is not None else str(f), *extra]
        return subprocess.run([sys.executable, "-I", str(path), *args],
                              input=stdin_text, capture_output=True, text=True, timeout=60)


def cmd_verifier(argv: list) -> int:
    path = Path(argv[1]) if len(argv) > 1 and argv[0] == "--verifier" else VERIFIER
    bad = []
    for req in REQUESTS:
        p = run_verifier(path, req)
        if p.returncode != 5 or not p.stdout.startswith("REFUSED"):
            bad.append(f"{str(req)[:60]}: exit {p.returncode}: {p.stdout.strip()[:80]}")
    for text in ("", "not json", "{", '{"a": 1}'):
        p = run_verifier(path, None, stdin_text=text)
        if p.returncode != 5 or not p.stdout.startswith("REFUSED"):
            bad.append(f"stdin {text!r}: exit {p.returncode}: {p.stdout.strip()[:80]}")
    p = subprocess.run([sys.executable, "-I", str(path), "--request", "/nonexistent/request.json"],
                       capture_output=True, text=True, timeout=60)
    if p.returncode != 5 or not p.stdout.startswith("REFUSED"):
        bad.append(f"missing file: exit {p.returncode}")
    p = subprocess.run([sys.executable, "-I", str(path)], capture_output=True, text=True, timeout=60)
    if p.returncode != 2:
        bad.append(f"no argument: exit {p.returncode}, expected 2")
    p = subprocess.run([sys.executable, "-I", str(path), "-h"], capture_output=True, text=True,
                       timeout=60)
    if p.returncode != 2:
        bad.append(f"-h: exit {p.returncode}, expected 2 (a refusal)")
    for b in bad:
        print("FAIL " + b)
    print("verifier: " + ("FAIL" if bad else "ok: every request refused, exit 5, never 0"))
    return 1 if bad else 0


# --------------------------------------------------------------------------- the whole run

def mutate(root: Path, rel: str, old: str, new: str) -> str | None:
    f = root / rel
    text = f.read_text(encoding="utf-8")
    if text.count(old) != 1:
        return f"{rel}: expected exactly one `{old}`, found {text.count(old)}"
    f.write_text(text.replace(old, new), encoding="utf-8")
    return None


FEATURE_FLAG = " --squash --match-head-commit <the reviewed head>"
RELEASE_FLAG = " --squash --match-head-commit <that head>"


def run_self(*args):
    return subprocess.run([sys.executable, str(Path(__file__).resolve()), *map(str, args)],
                          capture_output=True, text=True, timeout=300)


def main(argv: list) -> int:
    if argv:
        cmd = {"tripwire": cmd_tripwire, "interleavings": cmd_interleavings,
               "verifier": cmd_verifier}.get(argv[0])
        if cmd is None:
            print(f"unknown subcommand {argv[0]}")
            return 2
        return cmd(argv[1:])
    failures = []

    def check(name, ok, detail=""):
        print(("ok   " if ok else "FAIL ") + name)
        if not ok:
            failures.append(name + (f"\n     {detail}" if detail else ""))

    # the real tree and the real verifier pass
    for sub in ("tripwire", "interleavings", "verifier"):
        p = run_self(sub)
        check(f"{sub} exits 0 at this head", p.returncode == 0, p.stdout[-600:])

    # tripwire mutants: a scratch copy of plugins/dv with one merge command changed
    scratch = Path(tempfile.mkdtemp(prefix="custody-mutant-"))
    try:
        tree_mutants = (
            ("the flag dropped from the feature merge", str(DIRECTOR), FEATURE_FLAG, " --squash"),
            ("the flag dropped from the release merge", str(DIRECTOR), RELEASE_FLAG, " --squash"),
            ("`--auto` added to the feature merge", str(DIRECTOR), FEATURE_FLAG, FEATURE_FLAG + " --auto"),
            ("`--auto` added to the release merge", str(DIRECTOR), RELEASE_FLAG, RELEASE_FLAG + " --auto"),
            ("the flag given no value", str(DIRECTOR), FEATURE_FLAG, " --squash --match-head-commit"),
        )
        for i, (what, rel, old, new) in enumerate(tree_mutants):
            root = scratch / f"tree{i}"
            shutil.copytree(REPO_ROOT / "plugins" / "dv", root / "plugins" / "dv",
                            ignore=shutil.ignore_patterns(*SKIP_DIRS))
            err = mutate(root, rel, old, new)
            if err:
                check(f"mutant ({what}): its text is there exactly once", False, err)
                continue
            p = run_self("tripwire", root)
            check(f"mutant ({what}): the tripwire exits non-zero", p.returncode == 1, p.stdout[-300:])

        # verifier mutant: a scratch copy that accepts
        vdir = scratch / "verifier"
        vdir.mkdir()
        mutant = vdir / "transfer_authority.py"
        shutil.copy(VERIFIER, mutant)
        err = mutate(vdir, "transfer_authority.py", "allowed=False", "allowed=True")
        if err:
            check("mutant (the verifier accepts): its text is there exactly once", False, err)
        else:
            for sub, args in (("verifier", ["--verifier"]), ("interleavings", ["--verifier"])):
                p = run_self(sub, *args, mutant)
                check(f"mutant (the verifier accepts): `{sub}` exits non-zero", p.returncode == 1,
                      p.stdout[-300:])
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    # model mutants
    for flag, what in (("ignore-sha", "merge ignores the SHA"),
                       ("push-authorizes", "a push alone authorizes the new owner"),
                       ("no-conflict-check", "the new owner merges past a conflicting handoff"),
                       ("accept-any-decision", "the new owner merges on a lost or unverifiable decision"),
                       ("no-fresh-review", "the new owner merges with no fresh pass and CI")):
        p = run_self("interleavings", "--mutant", flag)
        check(f"mutant ({what}): `interleavings` exits non-zero", p.returncode == 1, p.stdout[-300:])

    print()
    if failures:
        print(f"{len(failures)} failure(s):")
        for f in failures:
            print(" - " + f)
        return 1
    print("all merge-custody checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
